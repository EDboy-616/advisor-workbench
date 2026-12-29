# -*- coding: utf-8 -*-
"""本地 SQLite 存储层：只使用 Python 标准库。"""
import json
import os
import sqlite3
from datetime import date, timedelta


def _d(offset=0):
    return (date.today() + timedelta(days=offset)).isoformat()


def _md(offset=0):
    d = date.today() + timedelta(days=offset)
    return d.strftime('%m-%d')


SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS clients (
  id TEXT PRIMARY KEY,
  code TEXT NOT NULL DEFAULT '',
  name TEXT NOT NULL,
  risk TEXT NOT NULL DEFAULT '',
  tags TEXT NOT NULL DEFAULT '[]',
  note TEXT NOT NULL DEFAULT '',
  next_date TEXT NOT NULL DEFAULT '',
  sort INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT NOT NULL DEFAULT '',
  deleted INTEGER NOT NULL DEFAULT 0,
  deleted_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS followups (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_id TEXT NOT NULL,
  date TEXT NOT NULL DEFAULT '',
  way TEXT NOT NULL DEFAULT '',
  text TEXT NOT NULL DEFAULT '',
  sort INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tasks (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  cat TEXT NOT NULL DEFAULT '',
  client TEXT NOT NULL DEFAULT '',
  due TEXT NOT NULL DEFAULT '',
  done INTEGER NOT NULL DEFAULT 0,
  sort INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS profiles (
  profile_id TEXT PRIMARY KEY,
  data TEXT NOT NULL DEFAULT '{}',
  sort INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS lookup_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  profile_id TEXT NOT NULL,
  sort INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS doc_categories (
  key TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  custom INTEGER NOT NULL DEFAULT 0,
  sort INTEGER NOT NULL DEFAULT 0,
  parent TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT '',
  cat TEXT NOT NULL DEFAULT '',
  sort INTEGER NOT NULL DEFAULT 0,
  data TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS templates (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  cat TEXT NOT NULL DEFAULT '',
  body TEXT NOT NULL DEFAULT '',
  sort INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS uploaded_files (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  path TEXT NOT NULL,
  mime TEXT NOT NULL DEFAULT 'application/octet-stream',
  size INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS extensions (
  id TEXT PRIMARY KEY,
  enabled INTEGER NOT NULL DEFAULT 1,
  custom_name TEXT NOT NULL DEFAULT '',
  custom_desc TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL DEFAULT ''
);
"""


def _seed():
    """首次运行写入的一组通用示例数据（不含任何个人私货）。"""
    clients = [
        {
            'id': 'c1', 'name': '陈女士', 'code': 'C-001', 'risk': '稳健型',
            'tags': ['基金定投', '稳健配置'],
            'note': '偏好稳健配置，接受定投节奏，沟通尽量简洁。', 'next': _d(0),
            'followups': [
                {'date': _d(-7), 'way': '微信', 'text': '确认了本周定投执行情况，提示按原计划继续，到期再回访。'},
                {'date': _d(-21), 'way': '电话', 'text': '聊了年末资金安排，客户倾向于保持稳健配置不变。'},
            ],
        },
        {
            'id': 'c2', 'name': '刘先生', 'code': 'C-002', 'risk': '保守型',
            'tags': ['现金管理', '国债逆回购'],
            'note': '风险偏好低，重点关注流动性安排。', 'next': _d(0),
            'followups': [
                {'date': _d(-7), 'way': '微信', 'text': '提醒了国债逆回购的节前操作时点，客户表示收到。'},
            ],
        },
        {
            'id': 'c3', 'name': '周先生', 'code': 'C-003', 'risk': '积极型',
            'tags': ['指数 ETF', '行业主题'],
            'note': '关注行业主题方向，能接受一定波动。', 'next': _d(0),
            'followups': [
                {'date': _d(-7), 'way': '面谈', 'text': '沟通过行业主题配置想法，已记录关注方向，待下次复核。'},
            ],
        },
        {
            'id': 'c4', 'name': '王女士', 'code': 'C-004', 'risk': '平衡型',
            'tags': ['债券基金'], 'note': '', 'next': _d(-10),
            'followups': [
                {'date': _d(-23), 'way': '电话', 'text': '回访了债券基金持有体验，客户暂无调整计划。'},
            ],
        },
        {
            'id': 'c5', 'name': '赵先生', 'code': 'C-005', 'risk': '稳健型',
            'tags': ['储蓄型产品'], 'note': '', 'next': _d(-12),
            'followups': [
                {'date': _d(-26), 'way': '微信', 'text': '发了产品资料，客户说有空再看。'},
            ],
        },
        {
            'id': 'c6', 'name': '孙女士', 'code': 'C-006', 'risk': '积极型',
            'tags': ['行业主题'], 'note': '', 'next': _d(-16),
            'followups': [
                {'date': _d(-30), 'way': '面谈', 'text': '聊了近期关注的行业方向，约定两周后再沟通。'},
            ],
        },
    ]
    tasks = [
        {'id': 't1', 'title': '给周先生回电，确认指数 ETF 配置想法', 'cat': '客户跟进', 'client': '周先生', 'due': '今天', 'done': False},
        {'id': 't2', 'title': '整理陈女士定投方案对比要点', 'cat': '材料准备', 'client': '陈女士', 'due': '今天', 'done': False},
        {'id': 't3', 'title': '给刘先生发送逆回购到期提醒', 'cat': '客户跟进', 'client': '刘先生', 'due': '明天', 'done': False},
        {'id': 't4', 'title': '补齐三位到期客户的回访记录', 'cat': '客户跟进', 'client': '', 'due': '明天', 'done': False},
        {'id': 't5', 'title': '更新本周客户跟进复盘', 'cat': '日常运营', 'client': '', 'due': '本周内', 'done': False},
        {'id': 't6', 'title': '归档本周产品资料与模板', 'cat': '材料准备', 'client': '', 'due': '本周内', 'done': False},
        {'id': 't7', 'title': '整理本周客户回访清单', 'cat': '客户跟进', 'client': '', 'due': _md(-2), 'done': True},
        {'id': 't8', 'title': '回复陈女士关于定投扣款日的疑问', 'cat': '客户跟进', 'client': '陈女士', 'due': '今天', 'done': True},
    ]
    profiles = {
        '贵州茅台': {
            'stage': 2, 'client': '周先生', 'clientId': 'c3', 'nextFollow': _d(2),
            'logs': [
                {'date': _d(-7), 'text': '和客户聊了白酒行业龙头的长期竞争力，客户希望先看懂基本资料，再决定是否纳入观察。'},
                {'date': _d(-18), 'text': '发了公司概况与收入构成资料，客户已收到并阅读。'},
            ],
        },
        '沪深300ETF': {
            'stage': 3, 'client': '陈女士', 'clientId': 'c1', 'nextFollow': _d(7),
            'logs': [
                {'date': _d(-7), 'text': '结合定投计划，确认继续按原节奏执行，下次回访再看持仓占比。'},
                {'date': _d(-21), 'text': '向客户说明了指数基金的分散特点与跟踪方式。'},
            ],
        },
        '易方达蓝筹': {
            'stage': 1, 'client': '王女士', 'clientId': 'c4', 'nextFollow': _d(3),
            'logs': [
                {'date': _d(-23), 'text': '客户问起基金持仓集中度，先整理了前五大持仓与基金概况。'},
                {'date': _d(-32), 'text': '初次沟通，记录客户对混合型基金的关注点。'},
            ],
        },
        '青禾科技': {'stage': 0, 'client': '未关联', 'clientId': '', 'nextFollow': '', 'logs': []},
    }
    categories = [
        {'key': 'all', 'name': '全部'},
        {'key': 'doc', 'name': '文档'},
        {'key': 'sheet', 'name': '表格'},
        {'key': 'image', 'name': '图片'},
        {'key': 'link', 'name': '链接'},
        {'key': 'product', 'name': '产品资料', 'custom': True},
    ]
    docs = [
        {'id': 'd1', 'name': '客户服务流程说明.pdf', 'kind': 'pdf', 'cat': 'doc', 'date': _d(-2), 'meta': 'PDF · 2 页',
         'pages': ['/samples/sample_guide_p1.png', '/samples/sample_guide_p2.png'], 'url': '/samples/sample_guide.pdf'},
        {'id': 'd2', 'name': '产品海报_稳健配置.png', 'kind': 'image', 'cat': 'image', 'date': _d(-3), 'meta': 'PNG 图片',
         'src': '/samples/sample_poster1.png'},
        {'id': 'd3', 'name': '客户沙龙海报.png', 'kind': 'image', 'cat': 'image', 'date': _d(-4), 'meta': 'PNG 图片',
         'src': '/samples/sample_poster2.png'},
        {'id': 'd4', 'name': '客户沟通要点.md', 'kind': 'doc', 'cat': 'doc', 'date': _d(-5), 'meta': '文档 · 3 段',
         'title': '客户沟通要点',
         'body': '沟通前先想清楚对方最关心的问题，尽量用大白话说明。\n\n介绍资料时只讲客观事实，不替客户做决定，也不承诺收益。\n\n每次沟通结束记一条跟进，约定好下一次联系时间。'},
        {'id': 'd5', 'name': '本周回访记录.csv', 'kind': 'csv', 'cat': 'sheet', 'date': _d(-6), 'meta': 'CSV · 5 行',
         'rows': [['客户', '方式', '次数'], ['陈女士', '微信', 2], ['刘先生', '电话', 1], ['周先生', '面谈', 1], ['王女士', '微信', 2], ['赵先生', '电话', 1]]},
        {'id': 'd6', 'name': '公开资料查询入口', 'kind': 'link', 'cat': 'link', 'date': _d(-7), 'meta': '网页链接',
         'url': 'https://www.sse.com.cn', 'note': '常用公开资料查询入口，收藏备用；打开前请确认网络环境。'},
        {'id': 'd7', 'name': '基金产品资料概要.pdf', 'kind': 'pdf', 'cat': 'product', 'date': _d(-8), 'meta': 'PDF · 1 页',
         'pages': ['/samples/sample_fund_p1.png'], 'url': '/samples/sample_fund.pdf'},
    ]
    templates = [
        {'id': 't1', 'name': '客户回访提醒', 'cat': '客户跟进',
         'body': '【客户称呼】您好，上次和您沟通的【沟通事项】已过去一周，想问问您这边是否有新的想法。方便的话我本周【具体时间】再给您打个电话，您看可以吗？'},
        {'id': 't2', 'name': '资料发送话术', 'cat': '资料管理',
         'body': '【客户称呼】您好，这是您关注的【资料名称】，我先发您方便查看。资料内容仅供了解，如有不清楚的地方随时问我，我再帮您说明。'},
        {'id': 't3', 'name': '周度工作复盘', 'cat': '日常运营',
         'body': '本周完成了【完成事项】；下周重点跟进【下周计划】；目前待确认【待确认事项】。'},
        {'id': 't4', 'name': '产品资料说明', 'cat': '合规文案',
         'body': '【产品名称】主要关注【投资方向】，适合【适合人群】。相关信息以正式法律文件为准，市场有风险，投资需谨慎。'},
    ]
    return clients, tasks, profiles, ['贵州茅台', '沪深300ETF', '易方达蓝筹'], categories, docs, templates


class Store:
    def __init__(self, data_dir):
        self.data_dir = os.path.abspath(data_dir)
        os.makedirs(self.data_dir, exist_ok=True)
        self.db_path = os.path.join(self.data_dir, 'workbench.db')
        self._init()

    def _conn(self):
        conn = sqlite3.connect(self.db_path, timeout=15)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self):
        with self._conn() as conn:
            conn.executescript(SCHEMA)
            # 老库补列：资料文件夹支持子文件夹（parent 存父文件夹 key，空=顶层）
            cols = [r['name'] for r in conn.execute('PRAGMA table_info(doc_categories)').fetchall()]
            if 'parent' not in cols:
                conn.execute("ALTER TABLE doc_categories ADD COLUMN parent TEXT NOT NULL DEFAULT ''")
            # 老库补列：客户支持软删除（删除后不再展示，记录仍留在库里）
            ccols = [r['name'] for r in conn.execute('PRAGMA table_info(clients)').fetchall()]
            if 'deleted' not in ccols:
                conn.execute("ALTER TABLE clients ADD COLUMN deleted INTEGER NOT NULL DEFAULT 0")
            if 'deleted_at' not in ccols:
                conn.execute("ALTER TABLE clients ADD COLUMN deleted_at TEXT NOT NULL DEFAULT ''")
        if self.get_setting('initialized') != '1':
            self._seed_initial()

    def _seed_initial(self):
        clients, tasks, profiles, recent, categories, docs, templates = _seed()
        self.save_clients(clients, commit=False)
        self.save_tasks(tasks, commit=False)
        self.save_profiles(profiles, recent, commit=False)
        self.save_library(categories, docs, commit=False)
        self.save_templates(templates, commit=False)
        self.set_setting('theme', 'paper', commit=False)
        self.set_setting('initialized', '1', commit=False)

    # ---------- settings ----------
    def get_setting(self, key, default=''):
        with self._conn() as conn:
            row = conn.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
            return row['value'] if row else default

    def set_setting(self, key, value, commit=True):
        with self._conn() as conn:
            conn.execute('INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (key, str(value)))
            if commit:
                conn.commit()

    # ---------- clients / followups ----------
    def save_clients(self, clients, commit=True):
        if not isinstance(clients, list):
            raise ValueError('客户数据格式不对')
        with self._conn() as conn:
            conn.execute('DELETE FROM followups')
            conn.execute('DELETE FROM clients')
            for i, c in enumerate(clients):
                if not isinstance(c, dict):
                    continue
                cid = str(c.get('id') or ('c_%d' % i))
                tags = c.get('tags') or []
                if not isinstance(tags, list):
                    tags = []
                conn.execute(
                    'INSERT INTO clients(id,code,name,risk,tags,note,next_date,sort,updated_at,deleted,deleted_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                    (cid, str(c.get('code') or ''), str(c.get('name') or '未命名'), str(c.get('risk') or ''),
                     json.dumps(tags, ensure_ascii=False), str(c.get('note') or ''), str(c.get('next') or ''), i, _now(),
                     1 if c.get('deleted') else 0, str(c.get('deletedAt') or ''))
                )
                for j, f in enumerate(c.get('followups') or []):
                    if not isinstance(f, dict):
                        continue
                    conn.execute('INSERT INTO followups(client_id,date,way,text,sort) VALUES(?,?,?,?,?)',
                                 (cid, str(f.get('date') or ''), str(f.get('way') or ''), str(f.get('text') or ''), j))
            if commit:
                conn.commit()

    def load_clients(self):
        with self._conn() as conn:
            rows = conn.execute('SELECT * FROM clients ORDER BY sort, id').fetchall()
            out = []
            for r in rows:
                try:
                    tags = json.loads(r['tags'] or '[]')
                except Exception:
                    tags = []
                frows = conn.execute('SELECT date,way,text FROM followups WHERE client_id=? ORDER BY sort, id', (r['id'],)).fetchall()
                item = {
                    'id': r['id'], 'name': r['name'], 'code': r['code'], 'risk': r['risk'], 'tags': tags,
                    'note': r['note'], 'next': r['next_date'],
                    'followups': [{'date': f['date'], 'way': f['way'], 'text': f['text']} for f in frows],
                }
                if r['deleted']:
                    item['deleted'] = True
                    item['deletedAt'] = r['deleted_at'] or ''
                out.append(item)
            return out

    # ---------- tasks ----------
    def save_tasks(self, tasks, commit=True):
        if not isinstance(tasks, list):
            raise ValueError('任务数据格式不对')
        with self._conn() as conn:
            conn.execute('DELETE FROM tasks')
            for i, t in enumerate(tasks):
                if not isinstance(t, dict):
                    continue
                conn.execute('INSERT INTO tasks(id,title,cat,client,due,done,sort) VALUES(?,?,?,?,?,?,?)',
                             (str(t.get('id') or ('t_%d' % i)), str(t.get('title') or ''), str(t.get('cat') or ''),
                              str(t.get('client') or ''), str(t.get('due') or ''), 1 if t.get('done') else 0, i))
            if commit:
                conn.commit()

    def load_tasks(self):
        with self._conn() as conn:
            rows = conn.execute('SELECT * FROM tasks ORDER BY sort, id').fetchall()
            return [{'id': r['id'], 'title': r['title'], 'cat': r['cat'], 'client': r['client'],
                     'due': r['due'], 'done': bool(r['done'])} for r in rows]

    # ---------- profiles ----------
    def save_profiles(self, profiles, recent=None, commit=True):
        if not isinstance(profiles, dict):
            raise ValueError('跟进进度数据格式不对')
        with self._conn() as conn:
            conn.execute('DELETE FROM profiles')
            for i, (pid, data) in enumerate(profiles.items()):
                conn.execute('INSERT INTO profiles(profile_id,data,sort) VALUES(?,?,?)',
                             (str(pid), json.dumps(data if isinstance(data, dict) else {}, ensure_ascii=False), i))
            if recent is not None:
                conn.execute('DELETE FROM lookup_history')
                if isinstance(recent, list):
                    for i, rid in enumerate(recent[:10]):
                        conn.execute('INSERT INTO lookup_history(profile_id,sort) VALUES(?,?)', (str(rid), i))
            if commit:
                conn.commit()

    def load_profiles(self):
        with self._conn() as conn:
            rows = conn.execute('SELECT profile_id,data FROM profiles ORDER BY sort, profile_id').fetchall()
            profiles = {}
            for r in rows:
                try:
                    profiles[r['profile_id']] = json.loads(r['data'] or '{}')
                except Exception:
                    profiles[r['profile_id']] = {}
            recent = [r['profile_id'] for r in conn.execute('SELECT profile_id FROM lookup_history ORDER BY sort, id').fetchall()]
            return profiles, recent

    # ---------- library ----------
    def save_library(self, categories, docs, commit=True):
        if not isinstance(categories, list) or not isinstance(docs, list):
            raise ValueError('资料库数据格式不对')
        with self._conn() as conn:
            conn.execute('DELETE FROM doc_categories')
            conn.execute('DELETE FROM documents')
            for i, c in enumerate(categories):
                if not isinstance(c, dict):
                    continue
                conn.execute('INSERT INTO doc_categories(key,name,custom,sort,parent) VALUES(?,?,?,?,?)',
                             (str(c.get('key') or ('cat_%d' % i)), str(c.get('name') or ''), 1 if c.get('custom') else 0, i,
                              str(c.get('parent') or '')))
            for i, d in enumerate(docs):
                if not isinstance(d, dict):
                    continue
                did = str(d.get('id') or ('doc_%d' % i))
                conn.execute('INSERT INTO documents(id,name,kind,cat,sort,data) VALUES(?,?,?,?,?,?)',
                             (did, str(d.get('name') or '未命名资料'), str(d.get('kind') or ''), str(d.get('cat') or 'doc'),
                              i, json.dumps(d, ensure_ascii=False)))
            if commit:
                conn.commit()

    def load_library(self):
        with self._conn() as conn:
            cats = []
            for r in conn.execute('SELECT * FROM doc_categories ORDER BY sort, key').fetchall():
                c = {'key': r['key'], 'name': r['name']}
                if r['custom']:
                    c['custom'] = True
                if r['parent']:
                    c['parent'] = r['parent']
                cats.append(c)
            docs = []
            for r in conn.execute('SELECT data FROM documents ORDER BY sort, id').fetchall():
                try:
                    docs.append(json.loads(r['data'] or '{}'))
                except Exception:
                    pass
            return cats, docs

    # ---------- templates ----------
    def save_templates(self, templates, commit=True):
        if not isinstance(templates, list):
            raise ValueError('模板数据格式不对')
        with self._conn() as conn:
            conn.execute('DELETE FROM templates')
            for i, t in enumerate(templates):
                if not isinstance(t, dict):
                    continue
                conn.execute('INSERT INTO templates(id,name,cat,body,sort) VALUES(?,?,?,?,?)',
                             (str(t.get('id') or ('tpl_%d' % i)), str(t.get('name') or ''), str(t.get('cat') or ''),
                              str(t.get('body') or ''), i))
            if commit:
                conn.commit()

    def load_templates(self):
        with self._conn() as conn:
            return [{'id': r['id'], 'name': r['name'], 'cat': r['cat'], 'body': r['body']}
                    for r in conn.execute('SELECT * FROM templates ORDER BY sort, id').fetchall()]

    def add_uploaded_file(self, file_id, name, path, mime, size):
        with self._conn() as conn:
            conn.execute('INSERT OR REPLACE INTO uploaded_files(id,name,path,mime,size,created_at) VALUES(?,?,?,?,?,?)',
                         (file_id, name, path, mime, int(size), _now()))
            conn.commit()

    def get_uploaded_file(self, file_id):
        with self._conn() as conn:
            row = conn.execute('SELECT * FROM uploaded_files WHERE id=?', (file_id,)).fetchone()
            return dict(row) if row else None

    def bootstrap(self, extensions):
        profiles, recent = self.load_profiles()
        cats, docs = self.load_library()
        return {
            'clients': self.load_clients(),
            'tasks': self.load_tasks(),
            'profiles': profiles,
            'recent': recent,
            'library': {'categories': cats, 'docs': docs},
            'templates': self.load_templates(),
            'extensions': extensions,
            'settings': {'theme': self.get_setting('theme', 'paper') or 'paper'},
            'today': date.today().isoformat(),
        }


def _now():
    from datetime import datetime
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')