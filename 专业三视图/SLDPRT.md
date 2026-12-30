# 从 SLDPRT 零件生成专业三视图 · Professional Three-View Drawings from SLDPRT Parts

专业版可在本机离线读取单一可核实配置的 SLDPRT，扩展名大小写均可。只能核对原件保存的实体边界，不能还原参数历史、草图约束、材料、公差或设计意图。装配、工程图、反向写入及多配置自动选择均不支持。报价版继续只接收 STEP/STP。

The Professional edition reads supported single-configuration `.SLDPRT` files locally offline (case-insensitive extension). It verifies only the saved solid geometry and does not reconstruct feature history, sketch constraints, materials, tolerances, or design intent. Assemblies (`SLDASM`), drawings (`SLDDRW`), writing back to `SLDPRT`, and automatic multi-configuration selection are not supported. The Quoting edition continues to accept STEP/STP only.

## 安装 · Setup

使用 64 位 Windows、PowerShell 7、Python 3.12 和本机 Node.js 18 以上版本（含 18，实测 24.22.1）。先按[使用指南](../docs/使用指南.md)准备专业版 Python 环境。也可用预先备好的完整 wheel 目录离线安装。以下命令在解压后的工具包根目录运行，示例用 `wheels` 存放 wheel。

Use 64-bit Windows, PowerShell 7, Python 3.12, and local Node.js 18 or later (tested on 24.22.1). Prepare the Professional Python environment per the [User guide](../docs/使用指南.md), or install offline from a prepared `wheels` directory at the extracted toolkit root:

```powershell
py -3.12 -m venv .venv-cad-three-view
$py = '.\.venv-cad-three-view\Scripts\python.exe'
& $py -m pip install --no-index --find-links .\wheels -r .\mcp\cad-three-view\requirements-cli.txt
& $py -B .\mcp\cad-three-view\check_requirements.py .\mcp\cad-three-view\requirements-cli.txt
node --version
```

使用 MCP 时改装同目录的 `requirements.txt`，按指南配置工作区。将可信 Node.js 加入 PATH，或将进程环境变量 `CAD_SLDPRT_NODE` 指向 `node.exe` 的绝对路径，启动 MCP 前设置。两套[开源转换库](../extras/sldprt/sldprt_vendor/README.md)已随专业版提供，无须 npm 安装、密钥或外部服务。普通 STEP/STP 无需 Node.js。

For MCP integration, install `requirements.txt` in the same directory and configure the workspace per the guide. Add a trusted `node.exe` to `PATH` or set the process environment variable `CAD_SLDPRT_NODE` to its absolute path before starting MCP. Both [open-source converter libraries](../extras/sldprt/sldprt_vendor/README.md) ship with the Professional edition and require no npm install, API keys, or external services. Standard STEP/STP runs do not require Node.js.

## 运行 · Running

将原件放入工作区的 `input` 目录。完整源码树兼有两种用途，需明确指定 `professional`。专业版独立包默认使用专业模式。

Place a copy of the source part inside the workspace `input` directory. In the full repository (which supports both editions), explicitly pass `professional`; standalone Professional packages default to `professional`.

```powershell
.\三视图.ps1 .\input\part.SLDPRT professional
.\三视图.ps1 .\input\part.SLDPRT professional -Assist
& $py -B -X utf8 .\mcp\cad-three-view\project.py input/part.SLDPRT --workspace . --auto professional --assist
```

MCP 使用 `cad_auto_three_view(source="input/part.SLDPRT", mode="professional", assist=true)`。去掉辅助选项可生成常规稿。输入只在自动入口启用，投影底图及后续需要 STEP 的工具请使用本次返回的 `conversion.step`。

For MCP, call `cad_auto_three_view(source="input/part.SLDPRT", mode="professional", assist=true)` (omit `assist=true` for standard mode). SLDPRT input is enabled only on the automatic entry point; for manual projection or downstream STEP tools, pass the `conversion.step` returned by the current run.

## 核查和拒收 · Verification and Rejection

- **双路解析与源件清点 · Dual conversion & source inventory**：先检查源件容器、配置版本戳、分区及实体拓扑，再由两套解析器分别生成实体 STEP。保留原始 XT 米制证据，STEP 按毫米回读，体积按 mm³ 记录。原始体积积分、面数、圆柱半径、回读实体数量和有效性逐项核对。周期面拆分前后面数分别核查。通过双路核对且坐标系相同后，若第一路拆开了周期面，优先使用保留原始面数的第二路 STEP，减少投影缝线。报告的 `selected_stage` 标明实际采用的文件来源。<br>Inspects container layout, configuration stamps, partitions, and topology before both converters generate STEP solids. Raw XT metric evidence is kept, STEP is read back in mm, and volume is recorded in mm³. Source volume integrals, face counts (before/after periodic splitting), cylinder radii, body counts, and validity are cross-checked. When both agree in the same coordinate frame and the first converter split periodic faces, the second STEP preserving original face counts is selected (`selected_stage` in the report).
- **刚体对齐与双向差集 · Rigid alignment & two-sided comparison**：对两路 STEP 按整体刚体变换对齐，核对各实体体积、表面积、范围、孔槽和双向差集。保留实际数值、变换和原始警告。第一路 STEP 文件头含本次导出时间，同一原件重复运行时文件哈希可能变化。几何核对不能证明标注齐全或源件设计正确。<br>Aligns both STEP outputs by a global rigid transform and compares per-solid volume, surface area, extents, holes, slots, and two-sided Boolean differences, preserving exact numbers, transforms, and raw warnings. Because the first converter writes an export timestamp in the STEP header, its file hash may vary across reruns. Geometry agreement does not guarantee complete dimensioning or design correctness.
- **拒收条件与资源上限 · Rejection rules & limits**：缺依赖、源件不明、单路证据、曲面或曲线拟合、近似警告、未解释的差异、超时或无效实体均停止出图。请索取所需配置的原生导出 STEP，不用 STL、显示网格或截图补作实体。每个转换子进程最多 2 GiB，源件上限 128 MiB，每路 STEP 验收上限 256 MiB。源件检查限 45 秒，每路转换限 120 秒，交叉核对限 180 秒。转换和出图共用 600 秒总时限。已有 MCP 配置的 `tool_timeout_sec` 至少设为 650。<br>Drafting stops on missing dependencies, unclear source state, single-converter-only output, curve/surface fitting, approximation warnings, unexplained discrepancies, timeouts, or invalid solids—request a native STEP export of the target configuration instead (never substitute STL, display meshes, or screenshots). Limits: 2 GiB memory per worker, 128 MiB max source, 256 MiB max STEP per path, 45 s source check, 120 s per converter, 180 s geometry cross-check, 600 s shared end-to-end deadline (set MCP `tool_timeout_sec` to at least 650).
- **独立目录与取消清理 · Isolated output & cancellation**：每次运行独立建目录。通过后查看 `output/import-*/conversion/report.json` 和同目录的 `part.step`。导入拒收只留报告。文件目录、配置、分区或实体记录不完整时禁止跳过检查。若在排布冲突后停止出图，查看本次返回的 `output/layout-auto-*.json`。运行中收到 MCP 取消指令会清理本次临时稿，保留已有任务。按返回路径查找结果，禁止挑旧稿代替。报告内 `source_sha256` 对应原件，`step_sha256` 对应实际投影输入。`stages` 中 `source` 是配置和拓扑清点，`native` 与 `independent` 分别为两套转换结果，`geometry` 为交叉检查。<br>Each run writes to a fresh directory (`output/import-*/conversion/report.json` and `part.step`; rejected imports keep only the report; layout-blocked runs write `output/layout-auto-*.json`). MCP cancellation cleans up temporary drafts while preserving earlier outputs. Always inspect the returned paths and never reuse older drafts. `source_sha256` identifies the original file, `step_sha256` the projected STEP, and `stages` records `source`, `native`, `independent`, and `geometry`.
- **审图放行要求 · Engineering sign-off**：在本次 `output/auto-*/review.json` 里核对 `conversion` 和 `coverage_gaps`。保留原件、转换 STEP 和报告才能再次核查。对照 `sheet_count` 逐页检查 DXF、PDF、PNG，尤其留意拆面产生的投影边、未剖孔、缺项及尺寸舍入。`review_required`、`manual_review_required=true` 和 `warnings` 必须交给审图人员，原生动态关联与制造放行仍须人工核实。<br>Inspect `conversion` and `coverage_gaps` in `output/auto-*/review.json`, keep the source, STEP, and report together for traceability, and check every DXF/PDF/PNG sheet per `sheet_count` (especially seam edges, unsectioned holes, gaps, and rounding). Always pass `review_required`, `manual_review_required=true`, and `warnings` to the reviewing engineer.

## 尺寸与来源核对 · Dimension Layout and Source Integrity

导入模式会对可移开的直径、半径和槽尺寸尝试同源附图。检查主图与全部附图，并核对 `moved_to_focus` 和对应图页中的尺寸、数量、轮廓及特征引用。无法消除检测到的交叉或遮挡时，程序阻止这次出图。未识别或未标全的结构仍须按 `coverage_gaps` 人工复核。

For imported parts, eligible colliding diameter, radius, and slot dimensions can be moved to a same-view supplementary sheet. Review both the main and supplementary sheets, verifying `moved_to_focus`, quantities, profiles, and feature references. If detected crossings or overlaps remain unresolved, drawing delivery is withheld. Unrecognized or unplaced structures still require manual review via `coverage_gaps`.

保留本次原件、转换 STEP、转换报告、`result.json` 和 `review.json`。源文件被替换、转换记录不全或摘要与详情不符时，应恢复整组原文件或从原件重跑。请勿手改哈希或使用旧报告替代。

Keep the original part, converted STEP, conversion report, `result.json`, and `review.json` intact. If any source file is replaced or records disagree, restore the full set or rerun from the original file—never hand-edit hashes or reuse stale reports.

## 本地复测 · Local Regression Tests

在专业包根目录运行以下命令。基础回归不需要业务模型。真实原件测试默认跳过，另备公开样件时可按下文启用。

Run the following commands from the Professional package root. Core unit/regression tests require no proprietary models; real-part tests are skipped by default unless public fixtures are provided as described below.

```powershell
& $py -B -X utf8 .\mcp\cad-three-view\sldprt_import_test.py -v
& $py -B -X utf8 .\mcp\cad-three-view\sldprt_source_test.py -v
& $py -B -X utf8 .\mcp\cad-three-view\sldprt_geometry_test.py -v
& $py -B -X utf8 .\mcp\cad-three-view\sldprt_entry_test.py -v
& $py -B -X utf8 .\mcp\cad-three-view\sldprt_cancel_test.py -v
& $py -B -X utf8 .\mcp\cad-three-view\sldprt_layout_test.py -v
& $py -B -X utf8 .\mcp\cad-three-view\sldprt_review_test.py -v
```

完整复测使用 [NIST](https://www.nist.gov/ctl/smart-connected-systems-division/smart-connected-manufacturing-systems-group/mbe-pmi-0) 的 CTC01 至 CTC05、FTC06 至 FTC11 原件（以编号为文件名），[OpenSW](https://github.com/cehaho/OpenSW/tree/b4233344866fc9cab82d278259d089770d57ff24/tests/files) 和 [solidworks-converters](https://github.com/blussyya/solidworks-converters/tree/8dabea05ec22a614c14e3f9930206e3d8ef44bc3/samples) 的 C00_cube_10mm、C04_cube_hole_5mm、C10_cube_shell_1mm、C15_torus、cube、extrude_up_to_vertex_high、revolve_90_default、sketch_ellipse、solidworks-2026_P01a、two_configurations。按 SHA-256 去重，保留 SLDPRT 后缀，放在同一个目录。将 `$env:SLDPRT_CASES` 设为该目录的绝对路径，设置 `$env:SLDPRT_FULL_TEST='1'` 后重新运行上述命令。超时反例会增加运行时间。样件未随包分发。

Full public-sample verification uses NIST parts CTC01–CTC05 and FTC06–FTC11 plus the 10 parts listed above from OpenSW and solidworks-converters (deduplicated by SHA-256 with `.SLDPRT` extensions in one folder; samples are not bundled). Set `$env:SLDPRT_CASES` to that folder's absolute path and `$env:SLDPRT_FULL_TEST='1'`, then rerun the commands above (timeout negative tests add runtime).

公开参考 STEP 可能有额外线框、不同坐标系或不同实体尺寸。例如同编号 FTC06 的参考文件存在独立线框，全部几何的跨度为 106.68 mm，单独核对实体为 97.79 mm。CTC03 和 FTC08 的实体体积相对参考 STEP 仍有差异。遇到独立参考件时须另行核实配置、版本和真实边界，两路解析一致不能替代这一步。

External reference STEP files may contain stray wireframe geometry, different coordinate frames, or different configurations (for example, FTC06 reference STEP spans 106.68 mm with standalone wires vs. 97.79 mm solid-only, and CTC03/FTC08 still show volume deltas against external STEP files). Always verify revision, configuration, and actual part boundaries independently.
