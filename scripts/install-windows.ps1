#requires -Version 5.1
<#
.SYNOPSIS
  一键安装 agent-kit 通用规则、Skill 与安全护栏到本机 Antigravity 与 Codex。
.PARAMETER DryRun
  演练模式：仅打印将要执行的操作与校验哈希，不修改任何本机文件。
#>
param(
  [switch]$DryRun,
  [string]$AntigravityRulePath = (Join-Path $HOME '.gemini\config\plugins\migrated-settings\rules\codex.md'),
  [string]$CodexRulePath = (Join-Path $HOME '.codex\AGENTS.md')
)
$ErrorActionPreference = 'Stop'

$kitRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
$corePath = Join-Path $kitRoot 'rules\global-core.md'
$localPath = Join-Path $kitRoot 'rules\local-anchors.md'
if (-not (Test-Path -LiteralPath $corePath -PathType Leaf)) {
  throw "缺少 rules/global-core.md: $corePath"
}

$body = (Get-Content -Raw -Encoding UTF8 $corePath).Trim()
if (Test-Path -LiteralPath $localPath -PathType Leaf) {
  $localBody = (Get-Content -Raw -Encoding UTF8 $localPath).Trim()
  if ($localBody) {
    $body = "$body`n`n$localBody"
  }
  Write-Output "[INFO] 已检测到本机覆盖层 rules/local-anchors.md，将一并合并"
}

$sha = [System.Security.Cryptography.SHA256]::Create()
$bodyHash = ([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($body))) -replace '-', '')
$agContent = "---`ntrigger: always_on`n---`n`n$body`n"
$codexContent = "$body`n"

function Write-TargetFile([string]$Path, [string]$Content) {
  if ($DryRun) {
    Write-Output "[DRY-RUN] WRITE $Path (bytes=$([Text.Encoding]::UTF8.GetByteCount($Content)))"
    return
  }
  $dir = Split-Path -Parent $Path
  if (-not (Test-Path -LiteralPath $dir -PathType Container)) {
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
  }
  [System.IO.File]::WriteAllText($Path, $Content, [System.Text.UTF8Encoding]::new($false))
  Write-Output "[WRITE] $Path"
}

Write-Output "agent-kit root: $kitRoot"
Write-Output "Merged rule body SHA-256: $bodyHash"
Write-TargetFile -Path $AntigravityRulePath -Content $agContent
Write-TargetFile -Path $CodexRulePath -Content $codexContent

$skillsSrc = Join-Path $kitRoot 'skills'
$skillTargets = @(
  (Join-Path $HOME '.gemini\config\skills'),
  (Join-Path $HOME '.codex\skills')
)
foreach ($skillDir in Get-ChildItem -LiteralPath $skillsSrc -Directory) {
  foreach ($targetRoot in $skillTargets) {
    $dst = Join-Path $targetRoot $skillDir.Name
    if ($DryRun) {
      Write-Output "[DRY-RUN] COPY SKILL $($skillDir.FullName) -> $dst"
    } else {
      New-Item -ItemType Directory -Path $dst -Force | Out-Null
      Copy-Item -Path (Join-Path $skillDir.FullName '*') -Destination $dst -Recurse -Force
      Write-Output "[COPY] SKILL $($skillDir.Name) -> $dst"
    }
  }
}

$hookSrc = Join-Path $kitRoot 'templates\safety-guard.py'
$hookDst = Join-Path $HOME '.gemini\config\hooks\safety-guard.py'
if ($DryRun) {
  Write-Output "[DRY-RUN] COPY HOOK $hookSrc -> $hookDst"
} else {
  New-Item -ItemType Directory -Path (Split-Path -Parent $hookDst) -Force | Out-Null
  Copy-Item -LiteralPath $hookSrc -Destination $hookDst -Force
  Write-Output "[COPY] HOOK $hookDst"
}

Write-Output $(if ($DryRun) { 'DRY-RUN COMPLETE (no files modified)' } else { 'INSTALL COMPLETE' })
Write-Output "提示：如需启用运行时安全护栏，请在 ~/.gemini/config/hooks.json 的 PreToolUse 中挂载 safety-guard.py。"
