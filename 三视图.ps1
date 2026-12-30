#requires -Version 5.1
param(
    [Parameter(Mandatory, Position=0)][string]$Source,
    [Parameter(Position=1)][ValidateSet('quote','professional')][string]$Mode,
    [string]$Gear,
    [switch]$Assist
)
$ErrorActionPreference = 'Stop'
$cad = Join-Path $PSScriptRoot 'mcp/cad-three-view'
$req = Join-Path $cad 'requirements-cli.txt'
$inputPath = [IO.Path]::GetFullPath([IO.Path]::Combine($PSScriptRoot, $Source))
$root = $PSScriptRoot.TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar
$extension = [IO.Path]::GetExtension($inputPath)
if ($extension -eq '.sldprt') {
    $hasPro = Test-Path -LiteralPath (Join-Path $PSScriptRoot '.agents/skills/gbt-precision-drawing/SKILL.md') -PathType Leaf
    $hasQuote = Test-Path -LiteralPath (Join-Path $PSScriptRoot '.agents/skills/mechanical-quote-essentials/SKILL.md') -PathType Leaf
    if (!$hasPro -or $Mode -eq 'quote' -or (!$Mode -and $hasQuote)) {
        throw 'SLDPRT 仅限专业版 professional 自动出图。报价版请提供 STEP/STP。'
    }
}
if (!$inputPath.StartsWith($root, [StringComparison]::OrdinalIgnoreCase) -or
    $extension -notin '.step','.stp','.sldprt' -or !(Test-Path -LiteralPath $inputPath -PathType Leaf)) {
    throw '请提供工具包内已有的 STEP/STP 文件或专业版 SLDPRT 零件。'
}

# Reuse an installed environment. Only bootstrap the dedicated local one.
$venv = Join-Path $PSScriptRoot '.venv-cad-three-view'
$python = Join-Path $venv 'Scripts/python.exe'
$existing = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $python) -and (Test-Path -LiteralPath $existing)) { $python = $existing }
if (!(Test-Path -LiteralPath $python)) {
    if ($extension -eq '.sldprt') { throw 'SLDPRT 需要预装本地环境。请按 专业三视图/SLDPRT.md 离线安装。' }
    if (!(Get-Command py -ErrorAction SilentlyContinue)) { throw '需要 64 位 Python 3.12 及 py 启动器。' }
    & py -3.12 -m venv $venv
    if ($LASTEXITCODE) { throw '需要 64 位 Python 3.12 及 py 启动器。' }
}
& $python -B (Join-Path $cad 'check_requirements.py') $req
if ($LASTEXITCODE -eq 2) { throw '检测到不兼容的 OCP 环境，请使用独立环境，避免混装两个内核。' }
if ($LASTEXITCODE) {
    if ($extension -eq '.sldprt') { throw 'SLDPRT 依赖不完整。请按 专业三视图/SLDPRT.md 离线安装匹配版本。' }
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
if ($Gear) { $arguments += @("--gear", $Gear) }
if ($Assist) { $arguments += "--assist" }
$savedEncoding = [Console]::OutputEncoding
try {
    [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
    $output = & $python -X utf8 -B (Join-Path $cad 'project.py') @arguments
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
} finally {
    [Console]::OutputEncoding = $savedEncoding
}
$result = ConvertFrom-Json -InputObject ($output -join "`n")
if ($result.conversion) {
    "原件 $($result.conversion.source)  SHA-256 $($result.conversion.source_sha256)"
    "转换件 SHA-256 $($result.conversion.step_sha256)"
    Join-Path $PSScriptRoot $result.conversion.step
    Join-Path $PSScriptRoot $result.conversion.report
}
"$($result.draft_state)  $($result.mode)  主图尺寸 $($result.dimension_count) 项  已复算 $($result.derived_count) 项  排布缺项 $($result.unplaced_count) 项  主图剖视或断面 $($result.section_count) 个  局部剖视 $($result.local_section_count) 个  待核 $($result.gap_count) 项"
$missing = if ($Assist) { $result.unsectioned_count } else { $result.unsectioned_holes.Count }
if ($result.sectioned_hole_count -or $missing) {
    "已过轴核查 $($result.sectioned_hole_count) 孔  待补剖视 $missing 孔"
}
if ($result.leader_crossing_count) {
    "引线交叉待核 $($result.leader_crossing_count) 对，见 review.json 的 leader_crossings"
}
if ($result.linear_crossing_count) {
    "线性尺寸线交叉待核 $($result.linear_crossing_count) 对，见 review.json 的 linear_crossings"
}
if ($result.outline_obstruction_count) {
    "轮廓穿入箭头待核 $($result.outline_obstruction_count) 对，见 review.json 的 outline_obstructions"
}
if ($result.arrow_obstruction_count) {
    "箭头遮挡待核 $($result.arrow_obstruction_count) 对，见 review.json 的 arrow_obstructions"
}
if ($Assist) {
    foreach ($entry in $result.checks.PSObject.Properties) {
        "$($entry.Name)  $($entry.Value.count) 项  $($entry.Value.action)"
    }
    if ($result.recovered_dimensions) { "补排成功 $($result.recovered_dimensions -join '、')" }
    if ($result.first_unsectioned) { "首个待核孔 $($result.first_unsectioned)" }
}
$result.next_action
Join-Path $PSScriptRoot $result.files.'sheet.pdf'
Join-Path $PSScriptRoot $result.files.'sheet.dxf'
"合计 $($result.sheet_count) 页，实绘尺寸 $($result.total_dimension_count) 项"
if ($result.supplement_section_count) {
    "补页尺寸 $($result.supplement_dimension_count) 项  剖视或断面 $($result.supplement_section_count) 个"
    Join-Path $PSScriptRoot $result.files.'supplement.pdf'
    Join-Path $PSScriptRoot $result.files.'supplement.dxf'
}
if ($result.focus_dimension_count) {
    "定形核查附图尺寸 $($result.focus_dimension_count) 项"
    Join-Path $PSScriptRoot $result.files.'focus.pdf'
    Join-Path $PSScriptRoot $result.files.'focus.dxf'
}
if ($result.detail_section_count) {
    "过轴核查附图尺寸 $($result.detail_dimension_count) 项  剖视 $($result.detail_section_count) 个  待补标 $($result.detail_unplaced_count) 项"
    Join-Path $PSScriptRoot $result.files.'detail.pdf'
    Join-Path $PSScriptRoot $result.files.'detail.dxf'
}
Join-Path $PSScriptRoot $result.files.'review.json'
"$($result.status)  manual_review_required=$($result.manual_review_required.ToString().ToLowerInvariant())"
$result.warnings
