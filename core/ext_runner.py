# -*- coding: utf-8 -*-
"""扩展后台入口：由底座在独立子进程中调用，超时和异常由底座兜底。"""
import importlib.util
import json
import os
import sys


def main():
    if len(sys.argv) < 4:
        print(json.dumps({'ok': False, 'error': '调用参数不完整'}, ensure_ascii=False))
        return
    module_dir = os.path.abspath(sys.argv[1])
    action = sys.argv[2]
    data_dir = os.path.abspath(sys.argv[3])
    os.makedirs(data_dir, exist_ok=True)
    backend_path = os.path.join(module_dir, 'backend.py')
    if not os.path.isfile(backend_path):
        print(json.dumps({'ok': False, 'error': '这个模块没有后台脚本'}, ensure_ascii=False))
        return
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
        sys.path.insert(0, module_dir)
        spec = importlib.util.spec_from_file_location('wb_ext_backend', backend_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        if not hasattr(mod, 'handle') or not callable(mod.handle):
            raise RuntimeError('缺少入口函数')
        result = mod.handle(action, payload, data_dir)
        if not isinstance(result, dict) or 'ok' not in result:
            raise RuntimeError('返回格式不正确')
        print(json.dumps(result, ensure_ascii=False))
    except Exception as exc:
        message = '这个模块暂时没有响应，请稍后再试' if isinstance(exc, TimeoutError) else '这个模块运行出了点小问题'
        print(json.dumps({'ok': False, 'error': message}, ensure_ascii=False))


if __name__ == '__main__':
    main()