param([string]$Message = "")

$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$gitCmd = Get-Command git -ErrorAction SilentlyContinue
if ($gitCmd) {
  $git = $gitCmd.Source
} elseif (Test-Path "D:\GIT\cmd\git.exe") {
  $git = "D:\GIT\cmd\git.exe"
} else {
  Write-Host "找不到 git，请先安装 Git for Windows。"
  exit 1
}

$files = @(
  "deadline-board.html",
  "index.html",
  "README.md",
  "LICENSE",
  ".gitignore",
  "save-update.ps1",
  "保存更新.bat",
  "deadline-board-preview.png"
)

& $git add -- $files 2>$null
$changed = & $git status --porcelain -- $files
if (-not $changed) {
  $ahead = 0
  try { $ahead = [int](& $git rev-list --count origin/main..HEAD 2>$null) } catch { $ahead = 0 }
  if ($ahead -gt 0) {
    Write-Host ("本地有 " + $ahead + " 条存档尚未推送，尝试推送……")
    $env:GIT_TERMINAL_PROMPT = "0"
    $null = & $git push origin main 2>&1
    if ($LASTEXITCODE -eq 0) {
      Write-Host "已推送到 GitHub。"
    } else {
      Write-Host "推送失败（一般是网络或 VPN）。联网后再运行一次本脚本即可推送。"
    }
  } else {
    Write-Host "没有需要存档的改动。"
  }
  exit 0
}

if (-not $Message) {
  $Message = "update: " + (Get-Date -Format "yyyy-MM-dd HH:mm")
}

& $git commit -m $Message -- $files
if ($LASTEXITCODE -ne 0) {
  Write-Host "提交失败。"
  exit 1
}
Write-Host ("已本地存档：" + $Message)

$env:GIT_TERMINAL_PROMPT = "0"
$pushOut = & $git push origin main 2>&1 | Out-String
if ($LASTEXITCODE -eq 0) {
  Write-Host "已推送到 GitHub。"
} else {
  Write-Host "推送失败（一般是网络或 VPN）。存档已保存在本地，联网后再运行一次本脚本即可推送。"
}
