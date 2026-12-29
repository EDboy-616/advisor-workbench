# -*- coding: utf-8 -*-
"""把正式系统打成可拖给同事的安装包（zip）：dist/理财顾问工作台-安装包.zip"""
import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, 'dist')
STAGE = os.path.join(DIST, '理财顾问工作台-安装包')
ZIP_PATH = os.path.join(DIST, '理财顾问工作台-安装包.zip')

INCLUDE_FILES = ['安装引导.md', '模块开发规范.md', 'README.md', '启动工作台.bat', '停止工作台.bat']
INCLUDE_DIRS = ['core', 'install']
IGNORE = shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo', 'personal_data', 'my_config', '.DS_Store', 'Thumbs.db')


def main():
    if os.path.exists(STAGE):
        shutil.rmtree(STAGE)
    os.makedirs(STAGE, exist_ok=True)
    for name in INCLUDE_FILES:
        src = os.path.join(ROOT, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(STAGE, name))
    for name in INCLUDE_DIRS:
        src = os.path.join(ROOT, name)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(STAGE, name), ignore=IGNORE)
    # 安装脚本与停止脚本加 BOM，保证 Windows PowerShell 5.1 也能正确读中文
    for rel in ('install/install.ps1', 'core/stop.ps1'):
        p = os.path.join(STAGE, rel)
        if os.path.isfile(p):
            raw = open(p, 'r', encoding='utf-8-sig').read()
            with open(p, 'w', encoding='utf-8-sig', newline='\r\n') as f:
                f.write(raw)
    if os.path.exists(ZIP_PATH):
        os.remove(ZIP_PATH)
    with zipfile.ZipFile(ZIP_PATH, 'w', zipfile.ZIP_DEFLATED) as zf:
        for base, dirs, files in os.walk(STAGE):
            for fn in sorted(files):
                full = os.path.join(base, fn)
                arc = '理财顾问工作台-安装包/' + os.path.relpath(full, STAGE).replace(os.sep, '/')
                zf.write(full, arc)
    size = os.path.getsize(ZIP_PATH)
    print('已生成安装包：', os.path.relpath(ZIP_PATH, ROOT), '(%.1f KB)' % (size / 1024))
    with zipfile.ZipFile(ZIP_PATH) as zf:
        names = zf.namelist()
    print('共', len(names), '个文件；包含 安装引导.md：', any(n.endswith('安装引导.md') for n in names),
          '；不含 personal_data：', not any('personal_data' in n for n in names))


if __name__ == '__main__':
    main()