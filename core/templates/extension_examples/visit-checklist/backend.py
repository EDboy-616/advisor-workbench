# -*- coding: utf-8 -*-
"""示例扩展后台：只使用标准库，数据保存在底座分配的模块数据目录里。"""
import json
import os
import time


def _path(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    return os.path.join(data_dir, 'items.json')


def _load(data_dir):
    p = _path(data_dir)
    if not os.path.isfile(p):
        return []
    try:
        with open(p, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save(data_dir, items):
    with open(_path(data_dir), 'w', encoding='utf-8') as f:
        json.dump(items, f, ensure_ascii=False)


def handle(action, payload, data_dir):
    items = _load(data_dir)
    if action == 'ping':
        return {'ok': True, 'data': {'ready': True}}
    if action == 'get':
        return {'ok': True, 'data': items}
    if action == 'add':
        text = str(payload.get('text') or '').strip()
        if not text:
            return {'ok': False, 'error': '先写一句回访内容'}
        items.append({'id': str(int(time.time() * 1000)), 'text': text[:80], 'done': False})
        _save(data_dir, items)
        return {'ok': True, 'data': items}
    if action == 'toggle':
        target = str(payload.get('id') or '')
        for it in items:
            if str(it.get('id')) == target:
                it['done'] = not bool(it.get('done'))
        _save(data_dir, items)
        return {'ok': True, 'data': items}
    if action == 'remove':
        target = str(payload.get('id') or '')
        items = [it for it in items if str(it.get('id')) != target]
        _save(data_dir, items)
        return {'ok': True, 'data': items}
    return {'ok': False, 'error': '这个操作暂时不支持'}