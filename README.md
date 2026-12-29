# advisor-workbench · 理财顾问工作台

给券商理财顾问 / 投资顾问团队交付的**个人专属工作台基础骨架**：每位同事在各自电脑安装，**5 个基础模块**开箱即用，个性化功能走低调的「模块扩展」入口，业务变化时只换模块、底座不动。

> 当前状态（2026-12-29）：**三主题原型已定稿，本地正式系统已落地**。Python 标准库服务 + SQLite 已跑通，5 个基础模块、三主题切换、扩展底座、启动/停止脚本、安装引导与分发 zip 均已完成；当前运行实例已在本机 `personal_data/` 启动。
> 范围红线：**工作台定位是个人 CRM 与工作进度跟踪，不包含任何行情信息与新闻资讯**（无指数、报价、涨跌、K 线、自选池与波动提醒，也无早报、市场简报、新闻公告）。

## 快速开始（本机使用）

推荐在 Agent 里用（豆包工作 / WorkBuddy 都一样）：装好后直接说一句 **「打开工作台」** —— Agent 会按 `SKILL.md` 里的标准做法，先检查或复用本机服务，再在右侧预览窗口打开页面；之后要改什么直接用对话说，数据都在本机。

也可以手动：

1. 双击项目根目录的 **`启动工作台.bat`**（无黑框后台启动；已经有实例时会直接复用）。
2. 在浏览器打开 **`http://127.0.0.1:8770/`**（也可以在你用的 Agent 自带的内置浏览器里打开；端口被占用时会自动顺延，实际地址见 `personal_data/runtime.json`）。
3. 关闭：双击 **`停止工作台.bat`**。数据全部保存在 `personal_data/`，关掉重开不丢。

也可以手动启动：

```powershell
py -3 -X utf8 core\app.py --open
# 指定测试端口 / 数据目录（不影响正式数据）
py -3 -X utf8 core\app.py --port 8790 --data-dir C:\Temp\wb_test --no-browser
```

### 打包给同事

```powershell
py -3 -X utf8 scripts\package.py
```

生成 `dist/理财顾问工作台-安装包.zip`（`dist/` 已在 `.gitignore` 中）。这是给 Windows 电脑本地安装用的压缩包：把 zip 交给你的 Agent（WorkBuddy / 豆包工作 / 其它 Agent 都行），说一句“读包里的《安装引导.md》，帮我装好并启动”即可；也可以自己运行包里的 `install\install.ps1`——默认装到 `%USERPROFILE%\AdvisorWorkbench`，检测到 WorkBuddy / 豆包工作的技能目录时会顺手登记 `advisor-workbench` 技能（没装也不影响，`SKILL.md` 始终会在安装目录里留一份）。**升级只覆盖程序文件，绝不覆盖 `personal_data/` 和 `my_config/`。**

### 重建正式前端（开发用）

正式前端由原型机械改造生成，**不要直接手改 `core/static/theme-*.html`**，改 `scripts/build_frontend.py` 后运行：

```powershell
py -3 -X utf8 scripts\build_frontend.py
```

## 5 个基础模块

| 模块 | 一句话 | 已落地能力 |
|---|---|---|
| 客户与跟进 | 管客户、记沟通、到点提醒 | 客户档案新建/编辑、标签与备注、跟进时间线、下次跟进日期与快捷顺延、今日到期提醒与首页/侧栏计数联动、本地持久化 |
| 任务与进度 | 跟踪个人任务与工作进度 | 今日到期 / 进行中 / 本周完成 / 完成率总览，任务筛选/新增/勾选/移除，本周进度环与分类进度，联动首页「我的工作进度」卡 |
| 标的资料卡 | 客户问票问基快速出客观卡 | 股票/ETF 与基金两类基本资料、行业/持仓占比、我的跟进进度（阶段推进）、关联客户、下次跟进、跟进记录、数据来源时间与风险提示；**不含行情报价与公告新闻**；公开资料真实接口尚未接入，页面明确标注资料样例/暂缺 |
| 文案与表格 | 改话术、读研报、算表格 | 大白话 / 3 个要点 / 简短群发三种改写、禁限词初筛与高亮；CSV/TSV 真实分组统计（条数/合计/平均数）与表头排序，可验算 |
| 资料管理 | 资料分类收纳与在线预览 | 文件夹（支持子文件夹、改名、删除，自建）、搜索、文件列表与内置预览：PDF 翻页/缩略图/缩放（最高 300%，带「适应宽度」「全屏阅读」；上传的 PDF 同样可放大与全屏）、图片缩放全屏、文档字号、CSV 排序、网页链接卡片、本机导入文件即时预览；模板库标签页支持【占位符】套用与新建模板；资料库 v2/v3：勾选多选（支持 Shift 连选、拖选）、移动到其他文件夹、重命名、删除移入回收站并可还原、多文件上传与拖拽上传（进当前文件夹） |

## 模块扩展

- 添加扩展的唯一入口：左下角「模块扩展 → 添加新模块」（支持 AI 帮我做引导、模板、导入分享压缩包、检查并刷新）。
- 扩展放在本机 `personal_data/modules_personal/<小写字母id>/`，最小只需要 `module.json` + `panel.html`，需要存数据或联网时加可选 `backend.py`；示例见 `core/templates/extension_examples/visit-checklist/`。
- 校验通过的扩展自动按用途分组显示在左侧「我的扩展」，点开即可在沙箱页面运行。
- 启用/停用、编辑名称与分组、分享导出 zip、删除（仅移入 `personal_data/_backup_extensions/`）、导入分享包统一在「模块扩展」页管理。
- 扩展数据存 `personal_data/modules_data/<id>/`，与模块代码分离；删除或重新导入模块不丢数据。

## 三套主题

| 主题 | 原型基线 | 正式页面 | 一句话特征 |
|---|---|---|---|
| 纸墨编辑 | `design/themes/theme-paper.html` | `core/static/theme-paper.html` | 暖纸底 + 墨黑宋体大标题 + 墨块工作进度卡 + 细墨线 |
| 玻璃清透 | `design/themes/theme-glass.html` | `core/static/theme-glass.html` | 弥散渐变底 + 磨砂玻璃卡 + 浮岛侧栏 + 渐变 Hero |
| 墨蓝终端 | `design/themes/theme-terminal.html` | `core/static/theme-terminal.html` | 深海军蓝 + 等宽大数字 + 顶部提醒条 + 发光描边 |

首页右上角可切换主题，选择会写入本机设置；三套主题均支持宽度和高度自适应（右侧内置预览窄窗口无横向溢出）。

## 目录结构

```text
advisor-workbench/
├── AGENTS.md                 # 接手规则（先读）
├── README.md                 # 本文件
├── 开发交接说明.md            # 交接清单、现状、已知坑与未决事项
├── 工作台档案.md              # 项目档案与变更记录
├── 模块开发规范.md            # 扩展模块规范（v3.0 小白版）
├── 安装引导.md                # 给同事本机智能体读的安装/升级说明
├── 启动工作台.bat / 停止工作台.bat
├── install/install.ps1       # 安装与技能登记（WorkBuddy / 豆包工作存在时自动登记，否则只在安装目录留 SKILL.md）
├── core/                     # 本地服务与 SQLite 存储
│   ├── app.py                # 标准库 HTTP 服务，仅监听 127.0.0.1
│   ├── store.py              # SQLite 存取与首次初始化示例数据
│   ├── extensions.py         # 扩展校验、装/卸/启停/导出/导入与调用
│   ├── ext_runner.py         # 扩展 backend.py 隔离子进程入口
│   ├── bridge.js             # 扩展面板桥
│   ├── stop.ps1              # 停止脚本实际执行逻辑
│   ├── static/               # 构建生成的三主题正式前端与样例资源
│   └── templates/extension_examples/visit-checklist/  # 示例扩展
├── scripts/
│   ├── build_frontend.py     # 由原型生成正式三主题前端
│   └── package.py            # 生成分发 zip
├── design/                   # 三主题原型基线、视觉规范与示例资源（不改动）
├── personal_data/            # 正式运行数据（.gitignore 已排除，不入库）
└── dist/                     # 打包产物（.gitignore 已排除，不入库）
```

## 数据与隐私

- 正式数据目录默认是项目根目录下的 `personal_data/`：`workbench.db`、`files/`（上传落盘）、`modules_personal/`（个人扩展代码）、`modules_data/`（扩展数据）、`_backup_extensions/`（删除扩展备份）、`runtime.json`。
- 后台只监听 `127.0.0.1`，不需要 pip，不联网拉取任何行情/资讯。
- 界面不显示端口、数据库、英文模块 ID、文件路径等技术信息；所有清理动作只移入备份目录。
- `.gitignore` 已排除 `personal_data/`、`my_config/`、`*.db`、`*.zip`、密钥与 `.workbuddy/`，请勿提交真实客户或私密数据。

## 文档索引

- [`AGENTS.md`](AGENTS.md) — 接手必读：五条铁律、范围红线、模块验收要点、当前系统现状与命令
- [`开发交接说明.md`](开发交接说明.md) — 当前进度、已知坑、未决事项
- [`工作台档案.md`](工作台档案.md) — 项目档案与完整变更记录
- [`模块开发规范.md`](模块开发规范.md) — 扩展模块规则与使用指南
- [`安装引导.md`](安装引导.md) — 给同事本机智能体的安装/升级步骤
- [`design/内容架构设计.md`](design/内容架构设计.md) / [`design/UI视觉规范v3.md`](design/UI视觉规范v3.md) — 原型阶段设计基线

## Git

- 开发分支 `dev`，交付基线 `main`；按约定只做本地提交，未经明确授权不推送远端。
- Windows TLS 保留完整证书校验（`http.sslBackend=openssl` + `http.sslCAInfo`），不要改成 `sslVerify=false`。