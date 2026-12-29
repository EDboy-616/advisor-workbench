$root = Split-Path -Parent $PSScriptRoot
if ($env:ADVISOR_WORKBENCH_DATA) { $dataDir = $env:ADVISOR_WORKBENCH_DATA } else { $dataDir = Join-Path $root 'personal_data' }
$runtime = Join-Path $dataDir 'runtime.json'
if (-not (Test-Path -LiteralPath $runtime)) {
  Write-Host '工作台没有在运行，或者找不到运行记录。'
  exit 0
}
try {
  $j = Get-Content -LiteralPath $runtime -Raw -Encoding UTF8 | ConvertFrom-Json
  if ($j.pid) {
    $proc = Get-Process -Id ([int]$j.pid) -ErrorAction SilentlyContinue
    if ($proc) {
      Stop-Process -Id ([int]$j.pid) -Force
      Write-Host '工作台已停止，数据已经保存在本机。'
    } else {
      Write-Host '工作台已经停止。'
    }
  }
  Remove-Item -LiteralPath $runtime -Force -ErrorAction SilentlyContinue
} catch {
  Write-Host '停止时遇到一点问题，可以在任务管理器里结束 pythonw 进程。'
}
