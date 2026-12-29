#requires -Version 7.0
param(
    [Parameter(Mandatory, Position=0)][string]$Source,
    [Parameter(Position=1)][ValidateSet('quote','professional')][string]$Mode
)
$ErrorActionPreference = 'Stop'
$cad = Join-Path $PSScriptRoot 'mcp/cad-three-view'
$req = Join-Path $cad 'requirements.txt'
$inputPath = [IO.Path]::GetFullPath($Source, $PSScriptRoot)
$relative = [IO.Path]::GetRelativePath($PSScriptRoot, $inputPath)
if ($relative.StartsWith('..\') -or
    [IO.Path]::IsPathRooted($relative) -or
    [IO.Path]::GetExtension($inputPath) -notin '.step','.stp' -or !(Test-Path -LiteralPath $inputPath -PathType Leaf)) {
    throw '请提供工具包内已有的 STEP/STP 文件，例如 .\input\part.stp。'
}

# Reuse an installed environment. Only bootstrap the dedicated local one.
$venv = Join-Path $PSScriptRoot '.venv-cad-three-view'
$python = Join-Path $venv 'Scripts/python.exe'
$existing = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $python) -and (Test-Path -LiteralPath $existing)) { $python = $existing }
if (!(Test-Path -LiteralPath $python)) {
    if (!(Get-Command py -ErrorAction SilentlyContinue)) { throw '需要 64 位 Python 3.12 及 py 启动器。' }
    & py -3.12 -m venv $venv
    if ($LASTEXITCODE) { throw '需要 64 位 Python 3.12 及 py 启动器。' }
}
$check = @"
import sys
from importlib.metadata import distributions
installed = {p.name.lower().replace("_","-"): p.version for p in distributions()}
with open(sys.argv[1], encoding="utf-8") as f:
    sys.exit(any(installed.get(k.lower().replace("_","-")) != v for k,v in (line.strip().split("==") for line in f if line.strip())))
"@
& $python -c $check $req
if ($LASTEXITCODE) {
    if ($python -eq $existing) { throw '现有 .venv 依赖与本版本不符。请按 docs/使用指南.md 安装。' }
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        & uv pip install --python $python -r $req
    } else {
        & $python -m pip install -r $req
    }
    if ($LASTEXITCODE) { throw '依赖安装失败。检查网络后重新运行同一条命令。' }
}

$arguments = @($inputPath, '--workspace', $PSScriptRoot, '--auto')
if ($Mode) { $arguments += $Mode.ToLowerInvariant() }
$output = & $python -X utf8 -B (Join-Path $cad 'project.py') @arguments
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$result = $output | ConvertFrom-Json
"$($result.draft_state)  $($result.mode)  主图尺寸 $($result.dimension_count) 项  已复算 $($result.derived_count) 项  排布缺项 $($result.unplaced_count) 项  主图剖视或断面 $($result.section_count) 个  局部剖视 $($result.local_section_count) 个  待核 $($result.gap_count) 项"
if ($result.sectioned_hole_count -or $result.unsectioned_holes.Count) {
    "已过轴核查 $($result.sectioned_hole_count) 孔  待补剖视 $($result.unsectioned_holes.Count) 孔"
}
$result.next_action
Join-Path $PSScriptRoot $result.files.'sheet.pdf'
Join-Path $PSScriptRoot $result.files.'sheet.dxf'
if ($result.supplement_section_count) {
    "补页尺寸 $($result.supplement_dimension_count) 项  剖视或断面 $($result.supplement_section_count) 个"
    Join-Path $PSScriptRoot $result.files.'supplement.pdf'
    Join-Path $PSScriptRoot $result.files.'supplement.dxf'
}
Join-Path $PSScriptRoot $result.files.'review.json'
"$($result.status)  manual_review_required=$($result.manual_review_required.ToString().ToLowerInvariant())"
$result.warnings
