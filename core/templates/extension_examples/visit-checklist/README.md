# 客户回访清单（示例扩展模块）

这是一个最小可用的个人扩展示例，可以复制到本机扩展目录，或作为让 AI 帮你改一改的底稿：

- `module.json`：模块名称、用途、版本和权限（只用了「保存模块自己的数据」）。
- `panel.html`：模块界面，只使用内联样式和脚本；通过 `window.Workbench.call(...)` 与后台通信。
- `backend.py`：后台脚本，提供 `handle(action, payload, data_dir)`，只使用 Python 标准库。

安装方式：把整个 `visit-checklist` 文件夹复制到本机 `personal_data/modules_personal/` 下，然后在左下角「模块扩展 → 添加新模块」里点「检查并刷新」。
