# -*- coding: utf-8 -*-
"""个人扩展模块底座：扫描校验、启停、编辑、导出、导入、后台调用。"""
import ast
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile
from datetime import datetime

ALLOWED_PERMS = ['storage', 'internet', 'read:clients']
PERM_LABEL = {
    'storage': '保存这个模块自己的数据',
    'internet': '联网获取公开信息',
    'read:clients': '只读你的客户档案和跟进',
}
ID_RE = re.compile(r'^[a-z][a-z0-9-]{2,31}$')
VERSION_RE = re.compile(r'^\d+\.\d+\.\d+([+-][0-9A-Za-z.-]+)?$')
ALLOWED_FILES = {'module.json', 'panel.html', 'backend.py', 'README.md'}

BLOCK_PANEL_PATTERNS = [
    (re.compile(r'<script[^>]+\bsrc\s*=', re.I), '面板里不能引用外部脚本文件，请把脚本直接写在面板里'),
    (re.compile(r'<link[^>]+\bhref\s*=\s*["\']https?://', re.I), '面板里不能引用外部样式或字体，请使用工作台自带样式'),
    (re.compile(r'<img[^>]+\bsrc\s*=\s*["\']https?://', re.I), '面板里不能引用外部图片，请把图片随模块一起放进分享包'),
    (re.compile(r'@import\s+(url\()?["\']?https?://', re.I), '面板里不能引用外部样式或字体'),
    (re.compile(r'\beval\s*\(', re.I), '面板里不能使用不安全的动态执行写法'),
    (re.compile(r'new\s+Function\s*\(', re.I), '面板里不能使用不安全的动态执行写法'),
    (re.compile(r'\bdocument\.cookie\b', re.I), '面板不能读取工作台的登录信息'),
    (re.compile(r'\b(localStorage|sessionStorage|indexedDB)\b', re.I), '面板不能直接使用浏览器存储，请通过工作台保存数据'),
    (re.compile(r'\b(fetch|XMLHttpRequest|WebSocket|EventSource)\b', re.I), '面板不能直接联网，需要联网请让后台脚本去做'),
    (re.compile(r'\b(parent|top)\.document\b', re.I), '面板不能直接改工作台主界面'),
]

BLOCK_BACKEND_CALLS = {
    ('os', 'remove'), ('os', 'unlink'), ('os', 'rmdir'), ('os', 'removedirs'), ('os', 'system'), ('os', 'popen'),
    ('shutil', 'rmtree'), ('shutil', 'move'), ('subprocess', 'run'), ('subprocess', 'Popen'), ('subprocess', 'call'),
    ('subprocess', 'check_output'), ('subprocess', 'check_call'), ('eval', None), ('exec', None),
}


def _now_ts():
    return datetime.now().strftime('%Y%m%d-%H%M%S')


def _create_no_window():
    return getattr(subprocess, 'CREATE_NO_WINDOW', 0)


class ExtensionError(Exception):
    pass


class ExtensionManager:
    def __init__(self, store, data_dir, runner_path):
        self.store = store
        self.data_dir = os.path.abspath(data_dir)
        self.runner_path = os.path.abspath(runner_path)
        self._pending_imports = {}
        self.modules_dir = os.path.join(self.data_dir, 'modules_personal')
        self.backup_dir = os.path.join(self.data_dir, '_backup_extensions')
        self.module_data_root = os.path.join(self.data_dir, 'modules_data')
        self.tmp_dir = os.path.join(self.data_dir, '_tmp_ext_import')
        for p in (self.modules_dir, self.backup_dir, self.module_data_root):
            os.makedirs(p, exist_ok=True)

    # ---------- DB helpers ----------
    def _get_row(self, ext_id):
        with self.store._conn() as conn:
            return conn.execute('SELECT * FROM extensions WHERE id=?', (ext_id,)).fetchone()

    def _all_rows(self):
        with self.store._conn() as conn:
            return {r['id']: r for r in conn.execute('SELECT * FROM extensions').fetchall()}

    def _upsert(self, ext_id, enabled=None, custom_name=None, custom_desc=None, category=None):
        with self.store._conn() as conn:
            row = conn.execute('SELECT * FROM extensions WHERE id=?', (ext_id,)).fetchone()
            if row is None:
                conn.execute(
                    'INSERT INTO extensions(id,enabled,custom_name,custom_desc,category,updated_at) VALUES(?,?,?,?,?,?)',
                    (ext_id, 1 if enabled is None else (1 if enabled else 0), custom_name or '', custom_desc or '',
                     category or '', datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            else:
                conn.execute(
                    'UPDATE extensions SET enabled=?, custom_name=?, custom_desc=?, category=?, updated_at=? WHERE id=?',
                    (row['enabled'] if enabled is None else (1 if enabled else 0),
                     row['custom_name'] if custom_name is None else custom_name,
                     row['custom_desc'] if custom_desc is None else custom_desc,
                     row['category'] if category is None else category,
                     datetime.now().strftime('%Y-%m-%d %H:%M:%S'), ext_id))
            conn.commit()

    # ---------- validation ----------
    def _validate_folder(self, folder, check_id=None):
        """返回 (meta, errors)。errors 为中文短句列表。"""
        errors = []
        name = ''
        meta = None
        if not os.path.isdir(folder):
            return None, ['找不到模块文件夹']
        folder_id = os.path.basename(os.path.normpath(folder))
        ext_id = check_id or folder_id
        if not ID_RE.match(folder_id):
            errors.append('模块文件夹名字要用 3–32 位小写字母、数字或短横线，并以字母开头')
        mj = os.path.join(folder, 'module.json')
        if not os.path.isfile(mj):
            errors.append('缺少 module.json，无法识别这个模块的名字和用途')
            return None, errors
        try:
            with open(mj, 'r', encoding='utf-8-sig') as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError()
        except Exception:
            errors.append('module.json 格式不对，请检查括号、引号和逗号')
            return None, errors
        name = str(data.get('name') or '').strip()
        desc = str(data.get('description') or '').strip()
        version = str(data.get('version') or '').strip()
        perms = data.get('permissions')
        if not name:
            errors.append('module.json 里缺少模块名称')
        elif len(name) > 20:
            errors.append('模块名称太长了，请控制在 20 个字以内')
        if not desc:
            errors.append('module.json 里缺少一句话用途')
        elif len(desc) > 80:
            errors.append('一句话用途太长了，请控制在 80 个字以内')
        if not VERSION_RE.match(version):
            errors.append('版本号请写成 1.0.0 这样的三段数字')
        if not isinstance(perms, list) or any(not isinstance(p, str) for p in perms):
            errors.append('权限声明格式不对，应该是一个列表')
            perms = []
        else:
            bad = [p for p in perms if p not in ALLOWED_PERMS]
            if bad:
                errors.append('出现了不允许的权限：' + '、'.join(bad) + '。只能用保存数据、联网获取公开信息、只读客户档案三种')
            perms = list(dict.fromkeys(perms))
        panel = os.path.join(folder, 'panel.html')
        if not os.path.isfile(panel):
            errors.append('缺少 panel.html，模块没有可以显示的界面')
        else:
            try:
                size = os.path.getsize(panel)
                if size > 1024 * 1024:
                    errors.append('panel.html 太大了，请把内容精简到 1MB 以内')
                text = open(panel, 'r', encoding='utf-8', errors='replace').read()
                stripped = re.sub(r'<!--.*?-->', '', text, flags=re.S)
                for pattern, msg in BLOCK_PANEL_PATTERNS:
                    if pattern.search(stripped):
                        errors.append(msg)
                        break
            except Exception:
                errors.append('panel.html 读不出来，请检查文件是否完整')
        backend = os.path.join(folder, 'backend.py')
        if os.path.isfile(backend):
            try:
                if os.path.getsize(backend) > 512 * 1024:
                    errors.append('后台脚本太大了，请控制在 512KB 以内')
                src = open(backend, 'r', encoding='utf-8', errors='replace').read()
                self._check_backend_source(src)
            except SyntaxError:
                errors.append('后台脚本有语法错误，请检查括号和缩进')
            except ExtensionError as exc:
                errors.append(str(exc))
        if errors:
            return None, errors
        meta = {
            'id': ext_id,
            'name': name,
            'desc': desc,
            'version': version,
            'permissions': perms,
            'hasBackend': os.path.isfile(backend),
            'icon': self._guess_icon(name + ' ' + desc, data.get('icon')),
        }
        if meta['hasBackend']:
            probe = self._run_backend_file(folder, 'ping', {}, timeout=8)
            if not probe.get('ok') and '没有后台脚本' not in str(probe.get('error')):
                # 只要进程能正常返回带 ok 的结果，就算通过；明确报错才拦下
                err = str(probe.get('error') or '')
                if err and err not in ('未知操作', '不认识的操作'):
                    errors.append('后台脚本试运行没有通过：' + err)
                    return None, errors
        return meta, errors

    @staticmethod
    def _check_backend_source(src):
        try:
            tree = ast.parse(src)
        except SyntaxError:
            raise
        stdlib = getattr(sys, 'stdlib_module_names', None)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split('.')[0]
                    if stdlib is not None and root not in stdlib and root not in ('backend',):
                        raise ExtensionError('后台脚本只能使用 Python 自带功能，不能引入额外组件：' + root)
            elif isinstance(node, ast.ImportFrom):
                root = (node.module or '').split('.')[0]
                if node.level == 0 and stdlib is not None and root and root not in stdlib and root not in ('backend',):
                    raise ExtensionError('后台脚本只能使用 Python 自带功能，不能引入额外组件：' + root)
            elif isinstance(node, ast.Call):
                attr = None
                base = None
                if isinstance(node.func, ast.Attribute):
                    attr = node.func.attr
                    if isinstance(node.func.value, ast.Name):
                        base = node.func.value.id
                elif isinstance(node.func, ast.Name):
                    base = node.func.id
                for b, a in BLOCK_BACKEND_CALLS:
                    if b == base and (a is None or a == attr):
                        if b in ('eval', 'exec'):
                            raise ExtensionError('后台脚本不能使用不安全的动态执行写法')
                        raise ExtensionError('后台脚本不能删除文件或启动其他程序')
        if re.search(r'\.unlink\s*\(', src):
            raise ExtensionError('后台脚本不能删除文件')

    @staticmethod
    def _guess_icon(text, wanted):
        if wanted in ('list', 'chart', 'note'):
            return wanted
        if any(k in text for k in ('统计', '数据', '汇总', '图表', '报表')):
            return 'chart'
        if any(k in text for k in ('回访', '跟进', '笔记', '档案', '话术', '客户')):
            return 'note'
        return 'list'

    def _run_backend_file(self, folder, action, payload, timeout=15):
        data_dir = os.path.join(self.module_data_root, os.path.basename(os.path.normpath(folder)))
        os.makedirs(data_dir, exist_ok=True)
        env = dict(os.environ)
        env['PYTHONIOENCODING'] = 'utf-8'
        try:
            proc = subprocess.run(
                [sys.executable, '-X', 'utf8', self.runner_path, folder, action, data_dir],
                input=json.dumps(payload if isinstance(payload, dict) else {}, ensure_ascii=False),
                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout,
                cwd=folder, env=env, creationflags=_create_no_window())
        except subprocess.TimeoutExpired:
            return {'ok': False, 'error': '这个模块想事情太久了，请稍后再试'}
        except Exception:
            return {'ok': False, 'error': '这个模块暂时没有响应，请稍后再试'}
        out = (proc.stdout or '').strip().splitlines()
        if not out:
            return {'ok': False, 'error': '这个模块运行出了点小问题'}
        try:
            res = json.loads(out[-1])
            if not isinstance(res, dict):
                raise ValueError()
            return res
        except Exception:
            return {'ok': False, 'error': '这个模块运行出了点小问题'}

    # ---------- public listing / sync ----------
    def _effective(self, meta, row):
        name = (row['custom_name'] if row is not None and row['custom_name'] else meta['name'])
        desc = (row['custom_desc'] if row is not None and row['custom_desc'] else meta['desc'])
        category = (row['category'] if row is not None and row['category'] else '')
        return {
            'id': meta['id'], 'name': name, 'desc': desc, 'icon': meta['icon'], 'version': meta['version'],
            'perms': meta['permissions'], 'enabled': bool(row['enabled']) if row is not None else True,
            'category': category, 'hasBackend': meta['hasBackend'],
        }

    def scan(self, include_invalid=False):
        rows = self._all_rows()
        folder_ids = []
        valid = []
        errors = []
        try:
            names = sorted(os.listdir(self.modules_dir))
        except FileNotFoundError:
            names = []
        for name in names:
            folder = os.path.join(self.modules_dir, name)
            if not os.path.isdir(folder) or name.startswith('.') or name.startswith('_'):
                continue
            folder_ids.append(name)
            meta, errs = self._validate_folder(folder)
            if errs:
                if include_invalid:
                    errors.append({'id': name, 'name': name, 'errors': errs})
                continue
            if rows.get(name) is None:
                self._upsert(name, enabled=True)
            valid.append(meta)
        # 清理已经在磁盘上消失的记录
        with self.store._conn() as conn:
            for rid in list(rows.keys()):
                if rid not in folder_ids:
                    conn.execute('DELETE FROM extensions WHERE id=?', (rid,))
            conn.commit()
        rows = self._all_rows()
        result = [self._effective(m, rows.get(m['id'])) for m in valid]
        if include_invalid:
            return result, errors
        return result

    def list(self):
        return self.scan(include_invalid=False)

    def refresh(self):
        before = {r['id'] for r in self._all_rows()}
        valid, errors = self.scan(include_invalid=True)
        added = [x for x in valid if x['id'] not in before]
        return {'extensions': valid, 'added': added, 'errors': errors}

    def set_enabled(self, ext_id, enabled):
        if not ID_RE.match(ext_id) or not os.path.isdir(os.path.join(self.modules_dir, ext_id)):
            raise ExtensionError('没有找到这个模块')
        self._upsert(ext_id, enabled=bool(enabled))
        return self.list()

    def update_meta(self, ext_id, payload):
        folder = os.path.join(self.modules_dir, ext_id)
        if not ID_RE.match(ext_id) or not os.path.isdir(folder):
            raise ExtensionError('没有找到这个模块')
        meta, errors = self._validate_folder(folder)
        if errors or not meta:
            raise ExtensionError(errors[0] if errors else '这个模块暂时不可用')
        if payload.get('reset_name'):
            new_name = ''
        else:
            new_name = str(payload.get('name') or '').strip()
            if not new_name:
                raise ExtensionError('模块名称不能为空')
            if len(new_name) > 20:
                raise ExtensionError('模块名称请控制在 20 个字以内')
        if payload.get('reset_desc'):
            new_desc = ''
        else:
            new_desc = str(payload.get('desc') or '').strip()
            if len(new_desc) > 80:
                raise ExtensionError('一句话用途请控制在 80 个字以内')
        category = str(payload.get('category') or '').strip()[:20]
        self._upsert(ext_id, custom_name=new_name, custom_desc=new_desc, category=category)
        return self.list()

    def remove(self, ext_id):
        folder = os.path.join(self.modules_dir, ext_id)
        if not ID_RE.match(ext_id) or not os.path.isdir(folder):
            raise ExtensionError('没有找到这个模块')
        stamp = _now_ts()
        dest = os.path.join(self.backup_dir, '%s-%s' % (ext_id, stamp))
        n = 1
        while os.path.exists(dest):
            dest = os.path.join(self.backup_dir, '%s-%s-%d' % (ext_id, stamp, n))
            n += 1
        shutil.move(folder, dest)
        with self.store._conn() as conn:
            conn.execute('DELETE FROM extensions WHERE id=?', (ext_id,))
            conn.commit()
        return self.list()

    def export_zip(self, ext_id):
        folder = os.path.join(self.modules_dir, ext_id)
        if not ID_RE.match(ext_id) or not os.path.isdir(folder):
            raise ExtensionError('没有找到这个模块')
        meta, errors = self._validate_folder(folder)
        if errors or not meta:
            raise ExtensionError(errors[0] if errors else '这个模块暂时不能分享')
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            for fn in sorted(os.listdir(folder)):
                full = os.path.join(folder, fn)
                if fn in ALLOWED_FILES and os.path.isfile(full):
                    zf.write(full, fn)
        return ext_id + '.zip', buf.getvalue()

    def import_precheck(self, filename, raw_bytes):
        if not raw_bytes:
            raise ExtensionError('没有收到文件，请重新选择分享包')
        if len(raw_bytes) > 5 * 1024 * 1024:
            raise ExtensionError('分享包太大了，请控制在 5MB 以内')
        tmp_root = os.path.join(self.tmp_dir, uuid.uuid4().hex)
        os.makedirs(tmp_root, exist_ok=True)
        try:
            try:
                zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
            except zipfile.BadZipFile:
                raise ExtensionError('这个文件不是有效的分享包')
            with zf:
                infos = [i for i in zf.infolist() if not i.is_dir() and not i.filename.startswith('__MACOSX/') and not i.filename.endswith('.DS_Store')]
                if not infos or len(infos) > 40:
                    raise ExtensionError('分享包里的文件数量不对')
                total = sum(i.file_size for i in infos)
                if total > 10 * 1024 * 1024:
                    raise ExtensionError('分享包解压后太大了')
                files = {}
                for info in infos:
                    norm = info.filename.replace('\\', '/').lstrip('./')
                    if norm.startswith('/') or '..' in norm.split('/'):
                        raise ExtensionError('分享包里的文件路径不安全')
                    files[norm] = info
                roots = set(n.split('/')[0] for n in files)
                single_wrapped = len(roots) == 1 and all('/' in n for n in files) and ('module.json' not in files)
                rels = {}
                for n, info in files.items():
                    if single_wrapped:
                        rel = n.split('/', 1)[1]
                        if '/' in rel:
                            raise ExtensionError('分享包只能放模块本身的几个文件')
                    else:
                        rel = n
                        if '/' in rel:
                            raise ExtensionError('分享包只能放模块本身的几个文件')
                    if rel not in ALLOWED_FILES:
                        raise ExtensionError('分享包里出现了多余的文件夹或文件：' + rel)
                    rels[rel] = info
                if 'module.json' not in rels or 'panel.html' not in rels:
                    raise ExtensionError('分享包里缺少 module.json 或 panel.html')
                data = zf.read(rels['module.json'])
                try:
                    meta_json = json.loads(data.decode('utf-8-sig'))
                except Exception:
                    raise ExtensionError('module.json 格式不对，请检查括号、引号和逗号')
                ext_id = str(meta_json.get('id') or '').strip() if isinstance(meta_json, dict) else ''
                if not ext_id:
                    ext_id = (list(roots)[0] if single_wrapped else 'share-module')
                    if not ID_RE.match(ext_id):
                        ext_id = 'share-module'
                if not ID_RE.match(ext_id):
                    raise ExtensionError('模块 ID 只能用小写字母、数字和短横线')
                target = os.path.join(tmp_root, ext_id)
                os.makedirs(target, exist_ok=True)
                for rel, info in rels.items():
                    with open(os.path.join(target, rel), 'wb') as f:
                        f.write(zf.read(info))
            meta, errors = self._validate_folder(target, check_id=ext_id)
            if errors or not meta:
                raise ExtensionError(errors[0] if errors else '这个分享包没有通过检查')
            token = uuid.uuid4().hex
            self._pending_imports[token] = {'id': ext_id, 'tmp': target, 'created': time.time(),
                                             'name': meta['name'], 'desc': meta['desc'], 'version': meta['version'],
                                             'permissions': meta['permissions'], 'hasBackend': meta['hasBackend']}
            return {'token': token, 'id': ext_id, 'name': meta['name'], 'desc': meta['desc'], 'version': meta['version'],
                    'permissions': meta['permissions'], 'hasBackend': meta['hasBackend']}
        except Exception:
            shutil.rmtree(tmp_root, ignore_errors=True)
            raise

    def import_install(self, token, confirm=False):
        if not confirm:
            raise ExtensionError('需要先确认权限才能安装')
        pre = self._pending_imports.pop(str(token or ''), None)
        if not pre or time.time() - pre.get('created', 0) > 900:
            raise ExtensionError('分享包已经过期，请重新选择')
        target_tmp = pre['tmp']
        ext_id = pre['id']
        try:
            if not os.path.isdir(target_tmp) or not ID_RE.match(ext_id or ''):
                raise ExtensionError('分享包已经过期，请重新选择')
            final = os.path.join(self.modules_dir, ext_id)
            if os.path.exists(final):
                dest = os.path.join(self.backup_dir, '%s-%s' % (ext_id, _now_ts()))
                n = 1
                while os.path.exists(dest):
                    dest = os.path.join(self.backup_dir, '%s-%s-%d' % (ext_id, _now_ts(), n))
                    n += 1
                shutil.move(final, dest)
            shutil.copytree(target_tmp, final)
            self._upsert(ext_id, enabled=True)
            return self.list()
        finally:
            shutil.rmtree(os.path.dirname(target_tmp), ignore_errors=True)

    def request_panel(self, ext_id):
        if not ID_RE.match(ext_id):
            raise ExtensionError('没有找到这个模块')
        folder = os.path.join(self.modules_dir, ext_id)
        panel = os.path.join(folder, 'panel.html')
        if not os.path.isfile(panel):
            raise ExtensionError('这个模块的界面文件不见了')
        html = open(panel, 'r', encoding='utf-8', errors='replace').read()
        return self._inject_bridge(html)

    def _inject_bridge(self, html):
        bridge = open(os.path.join(os.path.dirname(self.runner_path), 'bridge.js'), 'r', encoding='utf-8').read()
        snippet = '<script>\n' + bridge + '\n</script>'
        if re.search(r'<head[^>]*>', html, re.I):
            return re.sub(r'(<head[^>]*>)', lambda m: m.group(1) + '\n' + snippet, html, count=1, flags=re.I)
        return snippet + '\n' + html

    def call(self, ext_id, action, payload):
        if not ID_RE.match(ext_id):
            raise ExtensionError('没有找到这个模块')
        row = self._get_row(ext_id)
        folder = os.path.join(self.modules_dir, ext_id)
        if row is None or not os.path.isdir(folder):
            raise ExtensionError('这个模块还没有准备好，请先点「检查并刷新」')
        if not row['enabled']:
            raise ExtensionError('这个模块已停用，请先在模块扩展里启用')
        if not isinstance(action, str) or not action.strip() or len(action) > 60:
            raise ExtensionError('操作名称不正确')
        if not isinstance(payload, dict):
            payload = {}
        backend = os.path.join(folder, 'backend.py')
        if not os.path.isfile(backend):
            # 没有后台脚本的面板只自带存储时，由底座代为保存一份简单的键值数据
            if 'storage' in self._declared_perms(folder):
                return self._kv_call(ext_id, action, payload)
            return {'ok': False, 'error': '这个模块没有后台脚本'}
        return self._run_backend_file(folder, action, payload, timeout=15)

    @staticmethod
    def _declared_perms(folder):
        try:
            with open(os.path.join(folder, 'module.json'), 'r', encoding='utf-8-sig') as f:
                data = json.load(f)
            return data.get('permissions') or []
        except Exception:
            return []

    def _kv_call(self, ext_id, action, payload):
        """给没有后台脚本、只声明保存数据的面板提供最小本机存储能力。"""
        if action == 'ping':
            return {'ok': True, 'data': {'ready': True}}
        path = os.path.join(self.module_data_root, ext_id, 'kv.json')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            kv = json.load(open(path, 'r', encoding='utf-8')) if os.path.isfile(path) else {}
            if not isinstance(kv, dict):
                kv = {}
        except Exception:
            kv = {}
        if action == 'get':
            return {'ok': True, 'data': kv.get(str(payload.get('key') or 'default'))}
        if action == 'set':
            kv[str(payload.get('key') or 'default')] = payload.get('value')
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(kv, f, ensure_ascii=False)
            return {'ok': True, 'data': True}
        return {'ok': False, 'error': '这个模块不支持这个操作'}