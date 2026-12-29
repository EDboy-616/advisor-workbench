# -*- coding: utf-8 -*-
"""理财顾问工作台 · 本地服务入口（只监听 127.0.0.1，标准库实现）。"""
import argparse
import json
import mimetypes
import os
import re
import shutil
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(CORE_DIR)
if CORE_DIR not in sys.path:
    sys.path.insert(0, CORE_DIR)

from store import Store  # noqa: E402
from extensions import ExtensionManager, ExtensionError, ID_RE  # noqa: E402

STATIC_DIR = os.path.join(CORE_DIR, 'static')
SAMPLES_DIR = os.path.join(STATIC_DIR, 'samples')
THEMES = ('paper', 'glass', 'terminal')
APP_MARK = 'advisor-workbench'
MAX_JSON = 20 * 1024 * 1024
MAX_UPLOAD = 50 * 1024 * 1024

STORE = None
EXTS = None
DATA_DIR = None
FILE_LOCK = threading.Lock()


def _json_bytes(obj):
    return json.dumps(obj, ensure_ascii=False).encode('utf-8')


def _safe_name(name):
    name = os.path.basename(str(name or 'file'))
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '_', name).strip(' .')
    return name[:120] or 'file'


class Handler(BaseHTTPRequestHandler):
    server_version = 'AdvisorWorkbench/1.0'
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        try:
            sys.stderr.write('[%s] %s\n' % (time.strftime('%H:%M:%S'), fmt % args))
        except Exception:
            pass

    # ---------- low-level helpers ----------
    def _send(self, status, body=b'', ctype='application/octet-stream', headers=None):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'no-store')
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD' and body:
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    def _json(self, obj, status=200):
        self._send(status, _json_bytes(obj), 'application/json; charset=utf-8')

    def _ok(self, data=None):
        self._json({'ok': True, 'data': data})

    def _err(self, msg, status=400, code=None):
        out = {'ok': False, 'error': msg}
        if code:
            out['code'] = code
        self._json(out, status)

    def _read_body(self, limit=MAX_JSON):
        raw = getattr(self, '_raw_body', None)
        if raw is not None:
            if len(raw) > limit:
                raise ValueError('文件太大了，请控制在 50MB 以内' if limit >= MAX_UPLOAD else '提交的数据太多了')
            return raw
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            raise ValueError('请求内容长度不正确')
        if length > limit:
            raise ValueError('文件太大了，请控制在 50MB 以内' if limit >= MAX_UPLOAD else '提交的数据太多了')
        if length <= 0:
            return b''
        remaining = length
        chunks = []
        while remaining > 0:
            chunk = self.rfile.read(min(remaining, 1024 * 1024))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        return b''.join(chunks)

    def _preload_body(self):
        """POST 进来先把请求体完整读掉，避免 keep-alive 下一条请求错位。"""
        self._raw_body = None
        try:
            length = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            self.close_connection = True
            raise ValueError('请求内容长度不正确')
        if length < 0:
            self.close_connection = True
            raise ValueError('请求内容长度不正确')
        if length > MAX_UPLOAD:
            self.close_connection = True
            raise ValueError('文件太大了，请控制在 50MB 以内')
        if length == 0:
            self._raw_body = b''
            return
        remaining = length
        chunks = []
        while remaining > 0:
            chunk = self.rfile.read(min(remaining, 1024 * 1024))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        self._raw_body = b''.join(chunks)

    def _read_json(self):
        raw = self._read_body()
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode('utf-8'))
        except Exception:
            raise ValueError('提交的数据格式不对')
        return data

    def _header_text(self, name, default=''):
        val = self.headers.get(name) or ''
        try:
            return urllib.parse.unquote(val)
        except Exception:
            return default

    # ---------- routing ----------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if path == '/api/health':
                return self._json({'ok': True, 'app': APP_MARK})
            if path == '/':
                theme = STORE.get_setting('theme', 'paper') or 'paper'
                if theme not in THEMES:
                    theme = 'paper'
                return self._send(302, b'', 'text/plain', {'Location': '/theme/' + theme})
            if path == '/favicon.ico':
                return self._send(204, b'', 'image/x-icon')
            if path.startswith('/theme/'):
                name = path[len('/theme/'):].strip('/')
                if name not in THEMES:
                    return self._err('没有这个主题', 404)
                return self._serve_file(os.path.join(STATIC_DIR, 'theme-%s.html' % name), 'text/html; charset=utf-8')
            if path.startswith('/samples/'):
                rel = urllib.parse.unquote(path[len('/samples/'):])
                full = os.path.abspath(os.path.join(SAMPLES_DIR, rel))
                if not full.startswith(os.path.abspath(SAMPLES_DIR) + os.sep) or not os.path.isfile(full):
                    return self._err('没有找到这个示例资料', 404)
                ctype = mimetypes.guess_type(full)[0] or 'application/octet-stream'
                return self._serve_file(full, ctype)
            if path.startswith('/api/files/'):
                return self._serve_uploaded(path[len('/api/files/'):])
            if path.startswith('/api/extensions/') and path.endswith('/export'):
                ext_id = path[len('/api/extensions/'):-len('/export')].strip('/')
                return self._ext_export(ext_id)
            if path == '/api/extensions':
                return self._ok(EXTS.list())
            if path.startswith('/extensions/') and path.endswith('/panel.html'):
                ext_id = path[len('/extensions/'):-len('/panel.html')].strip('/')
                return self._ext_panel(ext_id)
            if path == '/api/bootstrap':
                return self._ok(self._bootstrap())
            if path.startswith('/extensions/') and path.endswith('/run'):
                # 独立运行宿主页（与主界面同款的沙箱桥）
                ext_id = path[len('/extensions/'):-len('/run')].strip('/')
                return self._ext_host(ext_id)
            return self._err('没有找到这个页面', 404)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except Exception as exc:
            self.log_message('GET error: %s', exc)
            try:
                self._err('页面暂时打不开，请稍后再试', 500)
            except Exception:
                pass

    def do_POST(self):
        try:
            try:
                self._preload_body()
            except ValueError as exc:
                return self._err(str(exc), 413 if '太大' in str(exc) else 400)
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if path == '/api/upload':
                return self._upload()
            if path == '/api/extensions/refresh':
                res = EXTS.refresh()
                return self._ok(res)
            if path == '/api/extensions/import':
                return self._ext_import()
            if path.startswith('/api/extensions/'):
                parts = [p for p in path[len('/api/extensions/'):].split('/') if p]
                if len(parts) == 2:
                    ext_id, action = parts
                    if action == 'enable':
                        return self._ok(EXTS.set_enabled(ext_id, True))
                    if action == 'disable':
                        return self._ok(EXTS.set_enabled(ext_id, False))
                    if action == 'update':
                        body = self._read_json()
                        return self._ok(EXTS.update_meta(ext_id, body if isinstance(body, dict) else {}))
                    if action == 'remove':
                        return self._ok(EXTS.remove(ext_id))
                    if action == 'call':
                        return self._ext_call(ext_id)
            if path == '/api/clients':
                body = self._read_json()
                clients = body.get('clients') if isinstance(body, dict) else body
                STORE.save_clients(clients)
                return self._ok({'saved': True})
            if path == '/api/tasks':
                body = self._read_json()
                tasks = body.get('tasks') if isinstance(body, dict) else body
                STORE.save_tasks(tasks)
                return self._ok({'saved': True})
            if path == '/api/profiles':
                body = self._read_json()
                if not isinstance(body, dict):
                    raise ValueError('数据格式不对')
                STORE.save_profiles(body.get('profiles') or {}, body.get('recent'))
                return self._ok({'saved': True})
            if path == '/api/library':
                body = self._read_json()
                if not isinstance(body, dict):
                    raise ValueError('数据格式不对')
                STORE.save_library(body.get('categories') or [], body.get('docs') or [])
                return self._ok({'saved': True})
            if path == '/api/templates':
                body = self._read_json()
                templates = body.get('templates') if isinstance(body, dict) else body
                STORE.save_templates(templates)
                return self._ok({'saved': True})
            if path == '/api/settings':
                body = self._read_json()
                if not isinstance(body, dict):
                    raise ValueError('数据格式不对')
                if 'theme' in body:
                    theme = str(body.get('theme') or '')
                    if theme not in THEMES:
                        raise ValueError('没有这个主题')
                    STORE.set_setting('theme', theme)
                return self._ok({'saved': True})
            return self._err('没有找到这个操作', 404)
        except ExtensionError as exc:
            return self._err(str(exc), 400)
        except ValueError as exc:
            return self._err(str(exc), 400)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except Exception as exc:
            self.log_message('POST error: %s', exc)
            try:
                self._err('保存没有成功，请稍后再试', 500)
            except Exception:
                pass

    def do_PUT(self):
        self.do_POST()

    # ---------- static ----------
    def _serve_file(self, full, ctype):
        if not os.path.isfile(full):
            return self._err('没有找到这个文件', 404)
        try:
            size = os.path.getsize(full)
            with open(full, 'rb') as f:
                data = f.read()
        except OSError:
            return self._err('文件读不出来', 404)
        self._send(200, data, ctype)

    def _serve_uploaded(self, file_id):
        file_id = urllib.parse.unquote(file_id).strip('/')
        if not re.match(r'^[a-zA-Z0-9_-]{6,64}$', file_id):
            return self._err('没有找到这个文件', 404)
        row = STORE.get_uploaded_file(file_id)
        if not row or not os.path.isfile(row['path']):
            return self._err('没有找到这个文件', 404)
        full = row['path']
        size = os.path.getsize(full)
        ctype = row.get('mime') or 'application/octet-stream'
        name = row.get('name') or 'file'
        encoded = urllib.parse.quote(name)
        range_header = self.headers.get('Range')
        start, end = 0, size - 1
        partial = False
        if range_header:
            m = re.match(r'^bytes=(\d*)-(\d*)$', range_header.strip())
            if m:
                s, e = m.group(1), m.group(2)
                if s == '' and e:
                    start = max(0, size - int(e))
                elif s:
                    start = int(s)
                    end = int(e) if e else size - 1
                if start > end or start >= size:
                    return self._send(416, b'', ctype, {'Content-Range': 'bytes */%d' % size})
                end = min(end, size - 1)
                partial = True
        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(length))
        self.send_header('Accept-Ranges', 'bytes')
        if partial:
            self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, size))
        self.send_header('Content-Disposition', "inline; filename*=UTF-8''" + encoded)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        if self.command == 'HEAD':
            return
        try:
            with open(full, 'rb') as f:
                f.seek(start)
                left = length
                while left > 0:
                    chunk = f.read(min(256 * 1024, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    # ---------- uploads ----------
    def _upload(self):
        raw = self._read_body(limit=MAX_UPLOAD)
        name = _safe_name(self._header_text('X-File-Name') or '未命名文件')
        up_dir = os.path.join(DATA_DIR, 'files')
        os.makedirs(up_dir, exist_ok=True)
        fid = uuid.uuid4().hex[:16]
        dest = os.path.join(up_dir, fid + '__' + name)
        with open(dest, 'wb') as f:
            f.write(raw)
        mime = mimetypes.guess_type(name)[0] or 'application/octet-stream'
        if name.lower().endswith('.pdf'):
            mime = 'application/pdf'
        STORE.add_uploaded_file(fid, name, dest, mime, len(raw))
        return self._ok({'id': fid, 'name': name, 'url': '/api/files/' + fid, 'size': len(raw), 'mime': mime})

    # ---------- extensions ----------
    def _bootstrap(self):
        data = STORE.bootstrap(EXTS.list())
        return data

    def _ext_export(self, ext_id):
        try:
            filename, blob = EXTS.export_zip(ext_id)
        except ExtensionError as exc:
            return self._err(str(exc), 404)
        headers = {
            'Content-Disposition': 'attachment; filename="%s"; filename*=UTF-8\'\'%s' % (
                filename, urllib.parse.quote(filename)),
            'Cache-Control': 'no-store',
        }
        return self._send(200, blob, 'application/zip', headers)

    def _ext_panel(self, ext_id):
        try:
            html = EXTS.request_panel(ext_id)
        except ExtensionError as exc:
            html = '<!doctype html><meta charset="utf-8"><p style="font:14px sans-serif;padding:24px;color:#555">' + str(exc) + '</p>'
            return self._send(200, html, 'text/html; charset=utf-8')
        csp = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
               "img-src data: blob:; font-src data:; media-src 'none'; connect-src 'none'; frame-src 'none';")
        return self._send(200, html, 'text/html; charset=utf-8', {'Content-Security-Policy': csp})

    def _ext_call(self, ext_id):
        try:
            body = self._read_json()
        except ValueError as exc:
            return self._json({'ok': False, 'error': str(exc)}, 200)
        action = body.get('action') if isinstance(body, dict) else ''
        payload = body.get('payload') if isinstance(body, dict) else {}
        try:
            res = EXTS.call(ext_id, action, payload if isinstance(payload, dict) else {})
        except ExtensionError as exc:
            res = {'ok': False, 'error': str(exc)}
        if not isinstance(res, dict):
            res = {'ok': False, 'error': '这个模块返回的内容看不懂'}
        return self._json(res, 200)

    def _ext_import(self):
        try:
            confirm = (self.headers.get('X-Confirm') or '') == '1'
            token = self.headers.get('X-Token') or ''
            if confirm:
                # 第二次请求只需带确认标记和临时凭证
                try:
                    self._read_body(limit=1024 * 1024)
                except ValueError:
                    pass
                result = EXTS.import_install(token, confirm=True)
                return self._ok({'extensions': result})
            raw = self._read_body(limit=1024 * 1024 * 6)
            pre = EXTS.import_precheck(self._header_text('X-File-Name') or 'extension.zip', raw)
            safe_pre = {k: v for k, v in pre.items() if k != 'tmp'}
            return self._ok({'need_confirm': True, 'preview': safe_pre})
        except ExtensionError as exc:
            return self._err(str(exc), 400)
        except ValueError as exc:
            return self._err(str(exc), 400)

    def _ext_host(self, ext_id):
        if not ID_RE.match(ext_id or ''):
            return self._err('没有找到这个模块', 404)
        html = EXT_HOST_HTML.replace('__EXT_ID__', ext_id)
        return self._send(200, html, 'text/html; charset=utf-8')


EXT_HOST_HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>扩展模块</title>
<style>html,body{margin:0;height:100%;font-family:system-ui,-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;background:#f4f1eb}iframe{width:100%;height:100%;border:0;background:transparent}</style></head>
<body><iframe id="f" sandbox="allow-scripts" src="/extensions/__EXT_ID__/panel.html"></iframe>
<script>
(function(){
  var id='__EXT_ID__'; var f=document.getElementById('f');
  window.addEventListener('message', function(e){
    var d=e.data||{}; if(e.source!==f.contentWindow) return;
    if(d.type==='wb-call'){
      fetch('/api/extensions/'+encodeURIComponent(id)+'/call',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:d.action,payload:d.payload||{}})})
      .then(function(r){return r.json();}).then(function(res){ f.contentWindow.postMessage({type:'wb-result',reqId:d.reqId,res:res},'*'); })
      .catch(function(){ f.contentWindow.postMessage({type:'wb-result',reqId:d.reqId,res:{ok:false,error:'暂时连不上工作台'}},'*'); });
    }
  });
})();
</script></body></html>"""


def _resolve_data_dir(cli_value=None):
    if cli_value:
        return os.path.abspath(cli_value)
    env = os.environ.get('ADVISOR_WORKBENCH_DATA')
    if env:
        return os.path.abspath(env)
    return os.path.join(ROOT_DIR, 'personal_data')


def _health_check(port):
    try:
        with urllib.request.urlopen('http://127.0.0.1:%d/api/health' % port, timeout=0.8) as r:
            data = json.loads(r.read().decode('utf-8'))
            return isinstance(data, dict) and data.get('app') == APP_MARK
    except Exception:
        return False


def main():
    global STORE, EXTS, DATA_DIR
    parser = argparse.ArgumentParser(description='理财顾问工作台本地服务')
    parser.add_argument('--port', type=int, default=int(os.environ.get('ADVISOR_WORKBENCH_PORT', '8770')))
    parser.add_argument('--data-dir', default=None)
    parser.add_argument('--open', action='store_true', help='启动后自动打开浏览器')
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()

    DATA_DIR = _resolve_data_dir(args.data_dir)
    os.makedirs(DATA_DIR, exist_ok=True)
    STORE = Store(DATA_DIR)
    EXTS = ExtensionManager(STORE, DATA_DIR, os.path.join(CORE_DIR, 'ext_runner.py'))

    server = None
    port = None
    for candidate in range(args.port, args.port + 25):
        if _health_check(candidate):
            # 已经有一个工作台在运行，直接复用
            url = 'http://127.0.0.1:%d/' % candidate
            print('工作台已在运行：' + url)
            if args.open and not args.no_browser:
                try:
                    webbrowser.open(url)
                except Exception:
                    pass
            return
        try:
            server = ThreadingHTTPServer(('127.0.0.1', candidate), Handler)
            server.daemon_threads = True
            port = candidate
            break
        except OSError:
            continue
    if server is None:
        print('端口被占用，工作台没能启动。请关掉占用程序后再试。')
        sys.exit(1)

    runtime = {'port': port, 'pid': os.getpid(), 'started': time.strftime('%Y-%m-%d %H:%M:%S'), 'data_dir': DATA_DIR}
    try:
        with open(os.path.join(DATA_DIR, 'runtime.json'), 'w', encoding='utf-8') as f:
            json.dump(runtime, f, ensure_ascii=False)
    except Exception:
        pass
    url = 'http://127.0.0.1:%d/' % port
    print('理财顾问工作台已启动：' + url)
    print('数据保存在本机，关闭这个窗口不会丢数据。')
    if args.open and not args.no_browser:
        try:
            threading.Timer(0.6, lambda: webbrowser.open(url)).start()
        except Exception:
            pass
    try:
        server.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            server.server_close()
        except Exception:
            pass


if __name__ == '__main__':
    main()