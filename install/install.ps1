param(
  [string]$InstallDir = (Join-Path $env:USERPROFILE 'AdvisorWorkbench')
)

$ErrorActionPreference = 'Stop'
$srcRoot = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path -LiteralPath (Join-Path $srcRoot 'core\app.py'))) {
  Write-Host '没有找到 core\app.py，请在完整的安装包目录里运行本脚本。'
  exit 1
}

$hadData = Test-Path -LiteralPath (Join-Path $InstallDir 'personal_data')
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null

# 只复制程序文件；personal_data 和 my_config 永不覆盖、不清空
$dstCore = Join-Path $InstallDir 'core'
New-Item -ItemType Directory -Force -Path $dstCore | Out-Null
Copy-Item -Path (Join-Path $srcRoot 'core\*') -Destination $dstCore -Recurse -Force

foreach ($name in @('启动工作台.bat', '停止工作台.bat', '安装引导.md', '模块开发规范.md', 'README.md')) {
  $src = Join-Path $srcRoot $name
  if (Test-Path -LiteralPath $src) {
    Copy-Item -LiteralPath $src -Destination (Join-Path $InstallDir $name) -Force
  }
}

$skillText = @'
---
name: advisor-workbench
description: 打开、启动或使用本机「理财顾问工作台」（个人 CRM 与工作进度工具）时使用。
---

# 理财顾问工作台

- 安装目录：__INSTALL_DIR__
- 数据目录：__INSTALL_DIR__\personal_data（客户、跟进、任务、资料、扩展和扩展数据都在这里，升级时严禁覆盖）
- 工作台定位：个人 CRM 与工作进度跟踪；**不包含任何行情信息与新闻资讯**，所有数据只存本机

## 用户说「打开工作台」时的标准做法
1. **先看服务在不在**：读 `__INSTALL_DIR__\personal_data\runtime.json` 里的 `port`，访问 `http://127.0.0.1:<port>/api/health`，返回里有 `advisor-workbench` 就说明已经在运行，直接复用，不要重复启动。
2. **没在运行就启动**：在安装目录后台运行 `py -3 -X utf8 core\app.py --no-browser`（也可以运行「启动工作台.bat」，它会弹出系统浏览器）；等 1～2 秒后重新读 `runtime.json` 拿实际端口（默认 8770，端口被占会自动顺延，以 runtime.json 为准）。
3. **优先在右侧预览打开**：当前环境有右侧预览 / 内置浏览器工具（例如豆包工作的侧栏标签页工具）时，在右侧新建一个标签页打开 `http://127.0.0.1:<端口>/theme/<主题>`；不确定主题就直接打开 `http://127.0.0.1:<端口>/`，它会自动跳到已保存的主题（paper / glass / terminal）。
4. **没有右侧预览工具时**：用系统默认浏览器打开同一地址（`Start-Process "http://127.0.0.1:<端口>/"` 或 `cmd /c start "" "http://127.0.0.1:<端口>/"`），并告诉用户窗口已打开。
5. 打开后告诉用户「工作台已经打开，数据都在本机」，不要关闭服务。

- 停止：双击安装目录里的「停止工作台.bat」。
- 添加扩展：把扩展文件夹放到 `personal_data\modules_personal\<小写字母模块id>\`（至少包含 `module.json` 和 `panel.html`，需要存数据或联网时加 `backend.py`），然后在工作台左下角「模块扩展 → 添加新模块」点「检查并刷新」，通过检查的模块会自动归入左侧「我的扩展」
- 管理扩展：打开、编辑、分享、停用、删除、导入分享包，都在左下角「模块扩展」里统一完成；删除只会移入 `personal_data\_backup_extensions\`
- 升级母版：只替换 `core\`、启动/停止脚本和说明文档，**不删除、不覆盖** `personal_data\` 与 `my_config\`
'@
$skillText = $skillText.Replace('__INSTALL_DIR__', $InstallDir)
# SKILL.md 先放进安装目录：不管什么 Agent，都能靠这份说明接管工作台
Set-Content -LiteralPath (Join-Path $InstallDir 'SKILL.md') -Value $skillText -Encoding UTF8

# 本机装了 WorkBuddy / 豆包工作的话，顺手登记到它们的用户级技能目录（只写 advisor-workbench 这一个子目录；都没装就跳过）
$registered = @()
foreach ($skillsRoot in @((Join-Path $env:USERPROFILE '.workbuddy\skills'), (Join-Path $env:USERPROFILE 'DoubaoWork\skills'))) {
  if (Test-Path -LiteralPath $skillsRoot) {
    $skillRoot = Join-Path $skillsRoot 'advisor-workbench'
    New-Item -ItemType Directory -Force -Path $skillRoot | Out-Null
    Set-Content -LiteralPath (Join-Path $skillRoot 'SKILL.md') -Value $skillText -Encoding UTF8
    $registered += $skillRoot
  }
}

Write-Host '安装完成。'
Write-Host ('安装目录：' + $InstallDir)
if ($hadData) { Write-Host '检测到已有数据，已保留 personal_data 和 my_config，没有覆盖。' }
if ($registered.Count -gt 0) {
  Write-Host ('已登记本机智能体技能：' + ($registered -join '；'))
} else {
  Write-Host '没检测到 WorkBuddy / 豆包工作的技能目录，已把 SKILL.md 放在安装目录里；让任意 Agent 读它即可。'
}
Write-Host '下一步：对本机 Agent 说「打开工作台」，它会自动启动并在右侧预览打开；也可以双击安装目录里的「启动工作台.bat」用浏览器打开。'
