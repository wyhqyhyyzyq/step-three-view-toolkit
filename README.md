# 三视图工具包 · Three-View Drawing Toolkit

> **V4 零件加工图专业预览版（1.5.15）已另行提供。** 模型主导、28张按需Skill、固定A3/A2底图、真实源与原生图复核；三件九次实测数据及后两件原图详见 [V4 中英双语介绍及对照](docs/v4-preview/README.md)。预发行而非制造批准，原v3.0.2、报价版及原下载路径保留。
> **V4 Professional Part-drawing Preview (1.5.15)** is available separately. See the [bilingual V4 introduction and matched comparison](docs/v4-preview/README.md). This is a preview, not manufacturing approval. Original v3.0.2, quotation workflow and download links remain unchanged.


**中英对照** · [English only](README.en.md)

**v3.0.2 · Windows · Python 3.12**

从 STEP/STP 实体生成第一角主视图、俯视图和左视图，按结构补充剖视或详图。输出可编辑 DXF、A3 PDF、PNG 和核查记录。专业版还可直接从支持的 SLDPRT 零件开始。安装依赖后可在本机离线运行，无需 AI、API 密钥或桌面 CAD。

Generate first-angle front, top and left-side views from STEP/STP solids, with sections or details where needed. Outputs include editable DXF, A3 PDF, PNG previews and review reports. The Professional edition also accepts supported SLDPRT parts. After setup, the toolkit runs offline without AI, an API key or desktop CAD software.

## v3.0.2 相比 v3.0.1 改了什么 · Changes since v3.0.1

### 本版核心更新（`v3.0.2`）

1. **离线导入 SLDPRT**：专业版支持直接读取单配置 `.SLDPRT` 零件，无需安装 SolidWorks
2. **标注冲突自动分流**：SLDPRT 标注冲突可移至同向附页并重读 DXF，未消除则阻断交付
3. **补全剖视可见轮廓**：型腔补页与齿轮剖视恢复保留实体的孔口边与真实相贯线
4. **收严单实体外形测量**：单实体无附加面 `STEP` 自动排除外部独立点线，防止总尺寸测偏
5. **补齐中英双语文档**：`SLDPRT.md`、`使用指南`、Release 与两版说明同步跟进中英对照

`v3.0.2` 在 `v3.0.1` 基础上的核心改进：

- **双路转换交叉核验**：两套本地转换器核对实体、体积、面积与孔槽，21 件公开样件 `12` 件通过、`9` 件安全拦截
- **排布冲突清零验证**：`CTC03` / `FTC08` / `FTC09` 共保留 `259` 项尺寸、消除 `24` 处标注冲突
- **公开样件实测提升**：18 件 `STEP` 常规模式尺寸 `455 → 461`，过轴孔 `97 → 99`，引线交叉 `28 → 23` 对
- **取消与哈希防呆**：`MCP` 取消/超时自动清理临时稿，审图强制校验原件、转换报告与 `STEP` 哈希
- **单实体外形纠偏**：`CTC01` `1170.00×650.00 → 800.00×450.00`，`CTC03` `550.21×419.10 → 485.44×302.96`，`FTC06` `106.68 → 97.79` mm

### Highlights (`v3.0.2`)

1. **Offline SLDPRT import**: Professional reads supported single-configuration `.SLDPRT` parts directly without SolidWorks
2. **Conflict split to same-view sheet**: Colliding SLDPRT dimensions move to a same-view extra sheet with DXF readback; unresolved conflicts block delivery
3. **Complete section rim edges**: Pocket and gear sections now project visible opening edges and true intersection curves of the remaining solid
4. **Solid-only overall measurements**: Single-solid `STEP` files without extra faces exclude stray points and wires before measuring
5. **Complete bilingual docs**: `SLDPRT.md`, User Guide, Release notes, and both edition guides now match in Chinese and English

Core improvements in `v3.0.2` over `v3.0.1`:

- **Dual-converter cross-check**: Two local converters verify solids, volume, area, and holes/slots (`12` of `21` public parts passed, `9` safely stopped)
- **Zero-conflict SLDPRT layout**: `CTC03` / `FTC08` / `FTC09` retained `259` dimensions and resolved `24` layout conflicts
- **Public STEP gains**: Across 18 `STEP` fixtures, dimensions rose `455 → 461`, axial bores `97 → 99`, and leader crossings fell `28 → 23` pairs
- **Cancellation & hash guards**: `MCP` cancellation/timeouts clean temporary drafts; review checks enforce source, report, and `STEP` SHA-256 hashes
- **Solid-only span fixes**: `CTC01` `1170.00×650.00 → 800.00×450.00`, `CTC03` `550.21×419.10 → 485.44×302.96`, `FTC06` `106.68 → 97.79` mm

---

**拿到一个 `.SLDPRT` 零件时**，v3.0.1 需要供图方先导出 STEP。现在可以把原件交给专业版。它用两套转换器分别读取同一份零件，检查配置、实体数量、体积、孔槽和几何差异。通过检查后，程序保留中间 STEP，再运行原有的三视图流程。全程无需安装 SolidWorks。

**With v3.0.1, you needed a STEP export before drafting from a `.SLDPRT` part.** The Professional edition now reads the original part with two converters and checks its configuration, solid count, volume, holes, slots and geometry. After the checks pass, it saves the intermediate STEP and runs the existing drawing workflow. No SolidWorks installation is required.

| 输入 · Input | v3.0.1 | v3.0.2 |
| --- | --- | --- |
| STEP / STP | 报价版与专业版<br>Both editions | 两版沿用原流程，无需 Node.js<br>Both editions keep the existing workflow. Node.js is not required. |
| SLDPRT | 先另存 STEP<br>Export STEP first | 仅专业版自动出图，另需 Node.js<br>Professional automatic drawings only. Node.js is required. |
| 多配置或存疑的 SLDPRT<br>Ambiguous or multi-configuration SLDPRT | 需提供 STEP<br>STEP required | 停止出图并说明原因，请提供指定配置的 STEP<br>Stops with a reason. Supply a STEP export of the intended configuration. |

通过转换检查仍须核实版本、关键尺寸和图面。程序不读取装配体或工程图格式，不回写 SLDPRT，也不重建草图约束或特征树。

After conversion, verify the revision, critical measurements and drawing layout. The importer does not accept SLDASM or SLDDRW files, write SLDPRT files or reconstruct sketch constraints and feature history.

### 标注挤在一起时 · When dimensions compete for space

导入 SLDPRT 后，如果引线或箭头挡住其他标注，程序会尝试把可分开的直径、半径或槽尺寸移到同一投影视图的附页。它会核对原引用、测量值和新落点，再逐页检查 DXF。仍有检出的冲突时，会保存冲突记录并停止交付这次图纸。

When an imported SLDPRT drawing has a leader or arrow conflict, the toolkit can move eligible diameter, radius or slot dimensions to a supplementary sheet of the same view. It rechecks the source edges, measurements and attachment points, then reads back each DXF. If a detected conflict remains, it saves a conflict report and withholds that drawing.

例如 FTC09 的槽宽 9.53 mm、4×R3.18 和 2×Ø8.00 移到同向附图后，原有 4 处冲突消失。常规稿仍保留 60 项尺寸，辅助稿保留 61 项。常规稿还有 45 项待核，仍标记为 `partial`。

For FTC09, moving the 9.53 mm slot width, 4×R3.18 and 2×Ø8.00 to a separate sheet of the same view resolved all four detected conflicts. The standard and assisted drawings retained 60 and 61 dimensions respectively. The standard drawing remains `partial` with 45 review items.

### 孔口为什么要连线 · What closes a hole in section

[孔槽板](docs/v3.0.2/plate.png)的 A–A 和 B–B 分别切过一排通孔。每个孔上下两端都有可见轮廓线，孔内留白。v3.0.1 已经能画对这块板，但部分型腔补页和齿轮剖视仍只画出了切到的材料。v3.0.2 把剖切后保留实体的可见边一起投影，直孔按真实边缘连线，相贯孔按实际交线绘制。投影或 DXF 回读失败时，不能把缺线的断面当作完整剖视交付。

On the [slotted plate](docs/v3.0.2/plate.png), sections A–A and B–B each pass through a row of holes. Both ends have visible edges and each opening stays clear. Version 3.0.1 already handled this plate, but some pocket and gear sections showed only the cut material. Version 3.0.2 also projects visible edges of the remaining solid. Intersecting bores retain their true intersection curves. A failed projection or DXF check cannot pass as a complete section view.

[D906 主图](docs/v3.0.1/D906.png)的 A–A 在左上小孔外侧约 0.45 mm，切到的是材料，所以这里有剖面线。[补页 C–C](docs/v3.0.1/D906-extra.png)通过孔轴，孔内留白。两张图在本版复测中与 v3.0.1 一致，主图仍有两处箭头遮挡待核。

In the [D906 main view](docs/v3.0.1/D906.png), A–A misses the upper-left bore wall by about 0.45 mm and cuts solid material. [C–C on the second sheet](docs/v3.0.1/D906-extra.png) goes through the bore axis and shows the opening without hatching. Both images matched v3.0.1 in this test. Two arrowhead overlaps on the main sheet still require review.

### 单实体零件的外形与定位 · Overall sizes and datums

有些 STEP 在实体之外还存了辅助线或孤立点。对只有一个实体且没有附加面的零件，两版现在都按实体测量、投影和定位，并报告排除的点线。**如果旧稿使用了这类文件，请重核外形与孔槽位置。** 下表只列受影响的外形尺寸，单位为 mm。

Some STEP files include wire geometry or isolated points outside the part. For a single solid without extra faces, both editions now use the solid for measurements, projections and datums and report the excluded geometry. **Recheck overall sizes and hole and slot locations on older drawings made from such files.** The table shows only the affected dimensions in mm.

| 样件 · Part | v3.0.1 含辅助几何 · Including extra geometry | v3.0.2 实体 · Solid |
| --- | ---: | ---: |
| CTC01 | 1170.00 × 650.00 | 800.00 × 450.00 |
| CTC03 | 550.21 × 419.10 | 485.44 × 302.96 |
| FTC06 | 106.68 | 97.79 |

在同一批 18 件公开 STEP 上，专业版常规模式保留了原有标注，新增 6 项尺寸（455 → 461）。剖视中确认通过孔轴的孔从 97 个增至 99 个，引线交叉从 28 对减至 23 对。仍有 2 项尺寸未排入，相关图纸需要复核。

On the same 18 public STEP files, Professional in standard mode retained the existing annotations and added six dimensions (455 → 461). Sections passed through the axes of 99 bores, up from 97. Leader crossings fell from 28 pairs to 23. Two dimensions still could not be placed. The affected drawings need review.

## 同一零件，两种输入 · One part, two inputs

下图来自 [NIST 公开样件](https://www.nist.gov/ctl/smart-connected-systems-division/smart-connected-manufacturing-systems-group/mbe-pmi-0) FTC11。左图由 v3.0.1 读取参考 STEP，右图由 v3.0.2 专业版直接读取 SLDPRT。两张图都标出了外径 Ø63.00、内径 Ø32.00 和厚度 3.00 mm。净体积按两位小数显示，均为 5129.39 mm³。

The drawings use [NIST sample FTC11](https://www.nist.gov/ctl/smart-connected-systems-division/smart-connected-manufacturing-systems-group/mbe-pmi-0). On the left, v3.0.1 reads the reference STEP. On the right, v3.0.2 Professional reads the SLDPRT part directly. Both drawings show an outside diameter of 63.00 mm, a 32.00 mm bore and a thickness of 3.00 mm. Both volumes round to 5129.39 mm³.

| v3.0.1 · STEP | v3.0.2 · SLDPRT |
| --- | --- |
| [![FTC11 参考件 · STEP reference](docs/v3.0.2/FTC11-step.png)](docs/v3.0.2/FTC11-step.png) | [![FTC11 原始零件 · SLDPRT part](docs/v3.0.2/FTC11-sldprt.png)](docs/v3.0.2/FTC11-sldprt.png) |

另用 v3.0.2 重跑左图的同一个 STEP 文件，输出的 PNG 与 v3.0.1 逐字节一致。

We also ran v3.0.2 on the exact STEP file shown on the left. Its PNG was byte-for-byte identical to the v3.0.1 output.

这两张图仍是 `partial` 审图稿。尺寸 1.93 mm 处于舍入边界，仍需核实凸台轮廓和两个直径的轴截面。

Both drawings remain `partial` drafts. The 1.93 mm measurement is at a rounding boundary. Review the boss profile and the axial sections for both diameters.

**转换检查与审图分开统计。** 在 21 个不同的公开 SLDPRT 文件中，12 个通过导入检查，9 个被拦截。常规模式下，4 件可送审，7 件有缺项，1 件为双实体仅投影。例如 FTC07 的两套转换结果长宽高相近，净体积却相差 955.48 mm³。专业版停止出图并保留报告。样本结果仅代表这批文件，不能推算其他零件的成功率。

**Conversion and drawing review are separate checks.** Of 21 distinct public SLDPRT files, 12 passed the import checks and 9 were rejected. In standard mode, 4 drafts were ready for review, 7 had gaps and one two-solid part received projections only. For FTC07, the two conversions produced similar overall dimensions but differed in volume by 955.48 mm³. The toolkit stopped before drafting and kept the diagnostic report. These results describe this sample set only.

[逐件记录 · Per-part results](docs/v3.0.2/results.md) · [更新记录 · Release history](docs/更新记录.md) · [专业版导入说明 · Import guide](专业三视图/SLDPRT.md)

## 选择下载包 · Choose a download

| 用途<br>Edition and use case | 常规压缩<br>ZIP | 同内容高压缩<br>tar.xz (higher compression) |
| --- | --- | --- |
| [报价版](报价三视图/README.md) · 净体积、孔槽和工序判断<br>[Quoting](报价三视图/README.md) · Check net volume, holes, and slots to plan machining operations and estimate costs. | [报价版 ZIP · Quoting ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-quote.zip) | [报价版 tar.xz · Quoting tar.xz](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-quote.tar.xz) |
| [专业版](专业三视图/README.md) · SLDPRT 导入、图样和关联检查<br>[Professional](专业三视图/README.md) · Import supported SLDPRT parts and review drawings and associativity. | [专业版 ZIP · Professional ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-professional.zip) | [专业版 tar.xz · Professional tar.xz](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-professional.tar.xz) |

两版共用几何引擎，均含双语快速入门。任选一个压缩包，按 [SHA-256 清单](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-SHA256SUMS.txt)核对后解压。推荐用 PowerShell 7，首次运行需 64 位 Python 3.12 和 `py` 启动器。可联网安装依赖，也可预先准备离线环境。命令行默认使用无 VTK 内核，接入助手时再安装 MCP 依赖。

Both editions use the same geometry engine. Each edition includes a bilingual quick start. For each edition, the ZIP and tar.xz archives contain the same files. Choose one archive and verify it against the [SHA-256 checksums](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-SHA256SUMS.txt) before extracting it.

Use PowerShell 7, 64-bit Python 3.12 and the `py` launcher. Install dependencies online on the first run or prepare an offline environment in advance. The command-line tool uses a geometry kernel without VTK by default. Install the Model Context Protocol (MCP) dependencies only if you plan to connect an assistant.

## 在本地出图 · Generate drawings locally

把模型副本放到工具包的 `input` 目录，在工具包根目录打开 PowerShell 7，替换下方文件名。完整仓库默认报价模式，独立包默认使用对应模式。

Open PowerShell 7 in the toolkit root. Create the `input` folder if needed and place a copy of your model there. Replace `零件.stp` with your file name and keep the script name `三视图.ps1` as shown.

The full repository defaults to `quote`. Each standalone package defaults to its own edition.

```powershell
.\三视图.ps1 ".\input\零件.stp"
```

如需按专业版要求审图并尝试补排、补剖，运行下面的命令。`-Assist` 也在本地执行。它能减少助手首次读取的信息，额外图页和图面检查可能增加总耗时。

To review the drawing in professional mode and try to add missing dimensions and sections, run the following command.

`-Assist` runs locally and gives the assistant a shorter initial summary. Generating and checking extra sheets can take longer.

```powershell
.\三视图.ps1 ".\input\零件.stp" professional -Assist
```

打开本次返回的 `sheet.pdf` 和 `review.json`，查看 `draft_state`、`gap_count` 和 `next_action`。按 `sheet_count` 核对全部图页，连同列出的 `supplement.pdf`、`detail.pdf`、`focus.pdf` 一起审查。`projection_only` 表示只有投影，尚须补标。

Open `sheet.pdf` and `review.json` from the current run. Check `draft_state`, `gap_count`, and `next_action`. Use `sheet_count` to make sure you review every sheet, including any listed `supplement.pdf`, `detail.pdf`, and `focus.pdf` files. If `draft_state` is `projection_only`, you still need to add dimensions to the projected views.

### 专业版 SLDPRT 导入 · Professional SLDPRT import

仅此入口需要本机 Node.js 18 或更高版本。将可信的 `node.exe` 放入 PATH，或将 `CAD_SLDPRT_NODE` 设为它的绝对路径。两套转换库已随专业版提供。将模型副本放入 `input`，在工具包根目录打开 PowerShell 7。

Only this import path requires Node.js 18 or later. Put a trusted `node.exe` on PATH or set `CAD_SLDPRT_NODE` to its absolute path. Both converters ship with the Professional edition. Place a copy of the part in `input` and open PowerShell 7 at the toolkit root.

```powershell
.\三视图.ps1 ".\input\part.SLDPRT" professional
```

查看本次 `output/import-*/conversion/report.json`。通过后保留 `part.step`，并在本次 `review.json` 中查阅出图结果。核验失败时请按报告处理，保留原件，勿复用上次的图纸。

Read the current run’s `output/import-*/conversion/report.json`. On success, keep `part.step` and check the drawing results in the current `review.json`. If verification fails, follow the report, keep the original file and discard any earlier drawing as evidence for this run.

## 从底图到审图 · From model geometry to engineering review

[Quiddity](https://github.com/pzfreo/quiddity) 提供特征，[Draftwright](https://github.com/pzfreo/draftwright) 提供候选尺寸。[Open CASCADE](https://github.com/CadQuery/OCP) 处理投影与真实剖切，[ezdxf](https://github.com/mozman/ezdxf) 写入可编辑尺寸。每次按本次 STEP 的哈希、真实投影边、剖切面和回读值检查标注。没有可靠依据的尺寸留待补核。

[Quiddity](https://github.com/pzfreo/quiddity) identifies features, and [Draftwright](https://github.com/pzfreo/draftwright) proposes dimensions. [Open CASCADE](https://github.com/CadQuery/OCP) computes projections and cuts sections through the solid. [ezdxf](https://github.com/mozman/ezdxf) writes editable dimensions to DXF.

For each run, the toolkit uses the STEP file’s hash to identify the source model. It checks annotations against the projected edges, section planes, and values read back from the drawing. Dimensions without reliable geometric references remain open for review.

两版均生成审图稿。复杂内腔、斜孔、非圆截面管路、局部详图、工艺展开及模型动态关联需另核。公差、材料、粗糙度及工艺要求只采用已确认的设计依据。正式放行须由负责工程师复核。

**Both editions produce drafts for engineering review.** Check complex cavities, angled holes, tubing with noncircular cross sections, detail views, flat patterns, and links to the 3D model separately. Use only confirmed design specifications for tolerances, materials, surface roughness, and process requirements. The responsible engineer must review the drawings before release.

[更新记录及历版对照](docs/更新记录.md) · [回测与代码审查](docs/回测与代码审查.md) · [齿轮与特征](docs/圆柱齿轮与特征标注.md) · [使用指南](docs/使用指南.md)

**Further reading in Chinese**

[Release history](docs/更新记录.md) · [Regression tests and code review](docs/回测与代码审查.md) · [Cylindrical gears and feature dimensions](docs/圆柱齿轮与特征标注.md) · [User guide](docs/使用指南.md)

<details>
<summary>历史对照 · v3.0.1 vs v3.0.0</summary>

## v3.0.1 相比 v3.0.0 改了什么<br>Changes from v3.0.0 to v3.0.1

v3.0.0 遇到小数尺寸、投影重合或交叉孔时，有些特征会漏标或重复标注。v3.0.1 回到实体面核对尺寸，逐页重读 DXF 检查交叉和遮挡。**自动稿仍需工程师核对孔壁、定位基准、尺寸链与模型动态关联。**

Version 3.0.0 could omit or duplicate dimensions when measurements included decimals, features overlapped in projection, or holes intersected. Version 3.0.1 checks dimensions against the solid’s faces and reopens each DXF sheet to find crossings and overlaps.

**An engineer still needs to verify hole walls, locating datums, dimension chains, and whether dimensions update when the model changes.**

| 核对项<br>Area | v3.0.0 | v3.0.1 |
| --- | --- | --- |
| 凸台、槽和矩形腔<br>Bosses, slots, and rectangular pockets | 特征数据截断后可能匹配不到真实边<br>Truncated feature data could prevent a match with the actual edge. | 用特征数据找候选，再量取实体上的边和面。重合凸台须分别核实端圆、位置和直段高度，满足条件才合标数量<br>The toolkit uses feature data to find candidates, then measures the solid’s edges and faces. Before grouping overlapping bosses in one callout, it checks each boss’s circular end, position, and the height of its straight section. |
| 交叉孔<br>Intersecting holes | 剖面画出了孔，核查记录仍可能写成未剖<br>The report could list a hole as unsectioned even when a section showed it. | 逐孔记录剖切证据，核对孔壁后才省略重复虚线。相贯出口跨度存疑时保留原线和告警<br>The toolkit records each cut and verifies the hole walls before removing redundant hidden lines. If the opening width is uncertain, it keeps the lines and the warning. |
| 齿轮<br>Gears | 疑似齿轮投影或标注失败时可能中断出图<br>Projection or dimensioning errors could halt drawing generation for a suspected gear. | 自动识别失败可退回普通三视图并说明原因。指定齿轮参数时仍严格报错<br>If automatic gear recognition fails, the toolkit can revert to standard views and report why. Failures still raise an error when you specify gear parameters. |
| 尺寸排布<br>Dimension layout | 报告中的 `passed` 无法说明实际是否有交叉<br>A `passed` result could still hide line crossings. | 回读引线交叉、线性尺寸线交叉、箭头遮挡和轮廓穿箭头，列出图页及对象。密集同心圆可外置直径尺寸，必要时转到放大附页<br>The DXF checks identify the sheets and objects involved in leader crossings, linear dimension line crossings, and arrowhead overlaps with dimensions or outlines. Crowded diameter dimensions can move outside concentric circles or onto an enlarged detail sheet. |
| 助手协作<br>Assistant integration | 从完整结果中逐项查找<br>Finding one item required searching the full output. | 可选 `-Assist` 试排、补剖并返回摘要，按特征号查尺寸或单独补剖。MCP 工具从 5 个增至 7 个<br>With `-Assist`, the toolkit tries to place missing dimensions and add sections, then returns a summary. Look up dimensions by feature ID or request a section for one hole. The MCP server now offers seven tools, up from five. |

## 同一件 D906 散热板，为什么主图少了一项<br>Why the D906 main sheet has one fewer dimension

看主图右上方的左视图。原来 6.35 mm 的尺寸界线穿过 4.27 mm 纵向定位的箭头。新版把这项定位移到补页左下角，直接从底边标到孔心。两页仍有 26 项尺寸，主图打印的虚线从 99 条减到 87 条。A—A、B—B 各有一处箭头遮挡，报告已标出。

On the D906 heat sink plate drawing, look at the left-side view in the upper right of the main sheet. In v3.0.0, the extension line for the 6.35 mm dimension crossed the arrowhead of the 4.27 mm vertical dimension. In v3.0.1, the 4.27 mm dimension appears at the lower left of the supplementary sheet, measured directly from the bottom edge to the hole center.

Both versions show 26 dimensions across the two sheets. The number of hidden lines printed on the main sheet fell from 99 to 87. The report flags one remaining arrowhead overlap in each of sections A–A and B–B.

| v3.0.0 | v3.0.1 默认模式<br>v3.0.1 default mode |
| --- | --- |
| [![v3.0.0 D906 主图 · D906 main sheet in v3.0.0](docs/v3.0.0/D906.png)](docs/v3.0.0/D906.png) | [![v3.0.1 D906 主图 · D906 main sheet in v3.0.1](docs/v3.0.1/D906.png)](docs/v3.0.1/D906.png) |
| [![v3.0.0 D906 补页 · D906 supplementary sheet in v3.0.0](docs/v3.0.0/D906-extra.png)](docs/v3.0.0/D906-extra.png) | [![v3.0.1 D906 补页 · D906 supplementary sheet in v3.0.1](docs/v3.0.1/D906-extra.png)](docs/v3.0.1/D906-extra.png) |

## v3.0.0 与 v3.0.1 的 18 件历史实测 · Historical STEP results for v3.0.0 and v3.0.1

沿用同一批 STEP，按全部图页计数。旧版也用新版检查器重新读了 DXF。

All runs used the same 18 STEP files. The totals cover every sheet. The v3.0.1 checker evaluated the DXF files from both versions.

| 核对项<br>Metric | v3.0.0 | v3.0.1 默认<br>v3.0.1 default | v3.0.1 辅助<br>v3.0.1 with `-Assist` |
| --- | ---: | ---: | ---: |
| 可编辑尺寸<br>Editable dimensions | 444 | 455 | 463 |
| 已识别但没排入的尺寸<br>Dimensions identified but not placed | 3 | 2 | 0 |
| 剖视已过轴核实的孔<br>Holes verified in sections through their axes | 96 | 97 | 135 |
| 引线交叉对数，含尺寸界线<br>Leader crossings, including crossings with extension lines (pairs) | 76 | 28 | 28 |
| 尺寸间箭头遮挡对数<br>Arrowhead overlaps between dimensions (pairs) | 48 | 24 | 24 |
| 轮廓与箭头冲突对数<br>Outline and arrowhead conflicts (pairs) | 71 | 37 | 37 |

辅助模式仍有 189 个孔需要核查。两种模式均为 16 件部分标注、2 件仅投影。新增附页和图面检查需要时间，整套出图未必更快。

With `-Assist`, 189 holes still needed review. Both v3.0.1 modes produced partially dimensioned drawings for 16 models and views without dimensions for the other two. Extra sheets and checks can increase total processing time.

</details>
