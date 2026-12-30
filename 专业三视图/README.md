# 专业三视图 · Professional drawings

**v3.0.2 · Windows · Python 3.12**

## 从 v3.0.1 升级 · Changes since v3.0.1

1. **离线导入 SLDPRT**：支持单配置 `.SLDPRT` 双路离线核验并自动生成第一角三视图（需 `Node.js 18+`，无需 SolidWorks）
2. **补全剖视可见轮廓**：型腔补页与齿轮剖视投影保留实体的孔口边与相贯线，孔内留白并重读 `DXF`
3. **收严测量与冲突分流**：单实体 `STEP` 排除独立点线测外形；SLDPRT 冲突尺寸可移至同向附页，未消冲突则停交

`v3.0.2` 在 `v3.0.1` 基础上的核心改进：

- **双路转换防呆**：配置不明、单路成功或体积/几何不符即拒收，绝不以网格替代实体
- **冲突自动分流**：`CTC03` / `FTC08` / `FTC09` 消除 `24` 处排布冲突，保留全部 `259` 项尺寸
- **双语文档同步**：`SLDPRT.md` 与专业版说明均提供中英对照

---

1. **Offline SLDPRT import**: Dual-converter local verification and first-angle drafting for single-configuration `.SLDPRT` parts (`Node.js 18+`, no SolidWorks)
2. **Complete section edges**: Pocket and gear sections project visible opening rims and intersection curves of the remaining solid with `DXF` readback
3. **Solid-only sizing & conflict split**: Single-solid `STEP` excludes stray points/wires; colliding SLDPRT dimensions move to a same-view sheet or withhold output

Core improvements in `v3.0.2` over `v3.0.1`:

- **Dual-converter guards**: Stops on ambiguous configurations, single-path outputs, or geometry mismatches—never substitutes display meshes
- **Conflict resolution**: `CTC03` / `FTC08` / `FTC09` resolved `24` layout conflicts while retaining all `259` dimensions
- **Bilingual guides**: Both `SLDPRT.md` and the Professional guide provide Chinese and English text

原来需要 STEP/STP 才能出图。现在也可以传入单一配置、能核实实体范围的 `.SLDPRT` 零件。两套转换器在本机分别生成 STEP，程序核对配置、实体数、体积、孔槽与几何边界。核对通过后保留选用的 STEP，再生成第一角三视图、必要的剖面和核查记录。

Previously you needed STEP/STP. You can now submit a supported `.SLDPRT` part with a single configuration and identifiable solids. Two local converters each produce a STEP file. The toolkit checks the configuration, bodies, volumes, holes, slots and solid boundaries. After these checks pass, it keeps the selected STEP and generates first-angle views, sections where needed and review reports.

**无需安装 SolidWorks。** 只在导入 SLDPRT 时需要本地 Node.js 18 或以上版本。缺依赖、配置不明确、几何不一致或只有单路转换成功时，程序停止出图。可向供图方索取指定配置的原生导出 STEP。转换无法重建设计历史，也不能证明公差或材料要求。

**No SolidWorks installation is required.** Only SLDPRT import needs Node.js 18 or later. If a dependency is missing, the configuration is ambiguous, the geometries disagree or only one conversion succeeds, drafting stops. Ask the designer for a STEP export of the intended configuration. Conversion cannot reconstruct the feature history or establish tolerances or material specifications.

v3.0.1 在部分型腔补页和齿轮剖视中漏画了孔口的可见轮廓。本版按剖切后保留的实体补全轮廓，孔内不画剖面线。单实体 STEP 如果另带独立点线且没有附加面，程序会排除这些点线再测外形，报告中会列出数量。请重核旧图的外形和孔槽定位。

Version 3.0.1 omitted visible edges at some openings in pocket and gear sections. This release projects the remaining solid and keeps cut voids free of hatching. If a STEP file contains one solid, extra points or wires and no additional faces, the toolkit excludes those points and wires from the measurements and reports their counts. Recheck overall sizes and feature locations on previous drawings.

[更新记录 · Release notes](../docs/更新记录.md) · [安装和自测 · Setup and tests](../docs/使用指南.md) · [SLDPRT 导入 · Import guide](../专业三视图/SLDPRT.md)

## 在本地出图 · Local workflow

在工具包根目录打开 PowerShell 7，将模型副本放入 `input`。首次运行会检查并安装所需的 Python 依赖。已备好环境后可离线运行。SLDPRT 还需将可信的 `node.exe` 加入 PATH 或将 `CAD_SLDPRT_NODE` 设为它的绝对路径。下面两行按输入格式选一行。

Open PowerShell 7 at the toolkit root and put a copy of the model in `input`. The first run checks and installs Python dependencies. After setup, drafting works offline. For SLDPRT, also put a trusted `node.exe` on PATH or set `CAD_SLDPRT_NODE` to its absolute path. Run the command that matches your file.

```powershell
.\三视图.ps1 ".\input\part.stp" professional
.\三视图.ps1 ".\input\part.SLDPRT" professional
```

末尾添加 `-Assist` 可尝试补排尺寸、增加过孔轴的剖视并返回摘要。按特征号追查尺寸、引用边与待核原因。明确指定齿轮参数后，验证失败将报错。

Append `-Assist` to try additional dimension placements and sections through hole axes and return a summary. Use feature IDs to trace dimensions, referenced edges and review items. Explicit gear parameters must pass validation.

### 标注挤在一起时 · When dimensions compete for space

导入 SLDPRT 后，如果引线或箭头挡住其他标注，程序会尝试把可分开的直径、半径或槽尺寸移到同一投影视图的附页。它会核对原引用、测量值和新落点，再逐页检查 DXF。仍有检出的冲突时，会保存冲突记录并停止交付这次图纸。

When an imported SLDPRT drawing has a leader or arrow conflict, the toolkit can move eligible diameter, radius or slot dimensions to a supplementary sheet of the same view. It rechecks the source edges, measurements and attachment points, then reads back each DXF. If a detected conflict remains, it saves a conflict report and withholds that drawing.

## 审图顺序 · Drawing review

| 检查项 · Check | 需要核实的内容 · What to verify |
| --- | --- |
| 原件 · Input | 核对原图、修订号、配置、单位、实体范围和设计基准。导入零件时用 `conversion/report.json` 核实原件、转换件的哈希和警告。<br>Verify the original drawing, revision, configuration, units, bodies and design datums. For imported parts, check source and STEP hashes and warnings in `conversion/report.json`. |
| 视图 · Views | 检查三视对正、观察方向和实际比例。斜面需要真形时另选辅助视图。<br>Verify alignment, viewing direction and print scale. Use an auxiliary view to show an inclined face in true shape. |
| 内部结构 · Internal geometry | 剖切通过真实孔轴或型腔，标明位置、方向和代号。只在切到材料处填充。<br>Cut through the actual hole axes or pockets. Check cutting planes, arrows and labels. Hatch only the material cut. |
| 尺寸 · Dimensions | 区分内外缘、槽中心、槽端圆心和理论交点。核对数量、定位、孔深、角度、倒角及引用边。<br>Distinguish inner and outer edges, slot centers, end-arc centers and theoretical intersections. Check quantities, locations, depths, angles, chamfers and referenced edges. |
| 技术要求 · Specifications | 按已确认的版本核对基准顺序、公差带和配合。材料、热处理及粗糙度没有依据时留待确认。<br>Check datum order, tolerance zones and fits against the approved revision. Leave undocumented materials, heat treatment and surface finish open for review. |
| 交付检查 · Output | 按 `review.json` 的 `sheet_count` 逐页检查 DXF 和 PDF，检查文字、箭头、引线、图框及打印清晰度。<br>Use `sheet_count` in `review.json` to check every DXF and PDF sheet. Inspect text, arrows, leaders, borders and print legibility. |

[特征与尺寸覆盖 · Dimension coverage](../.agents/skills/gbt-mechanical-dimensioning/references/feature-dimension-coverage.md) · [视图方案 · View planning](../.agents/skills/gbt-precision-drawing/references/view-plan-checks.md) · [剖视与辅助视图 · Sections and auxiliary views](../.agents/skills/gbt-mechanical-dimensioning/references/native-supplementary-views.md) · [关联检查 · Associativity](../.agents/skills/gbt-mechanical-dimensioning/references/native-association-check.md)

## 给助手的示例 · Example request

> 读取本目录 AGENTS.md，按专业三视图流程处理 input/part.step。先检查主视方向、基准、孔槽和内腔，再根据真实几何标注定形和定位尺寸。提供 PDF、PNG、可编辑 DXF 与核查记录，列出未验证的关联和待核项。
>
> Read AGENTS.md and process input/part.step in Professional mode. Check the front view, datums, holes, slots and cavities before dimensioning sizes and locations from actual geometry. Provide PDF, PNG, editable DXF and review reports. List unverified associations and open issues.

自动稿需由负责工程师复核。超出自动范围的详图、完整标题栏、原生标注关联和模型更新后的尺寸联动仍需在相应 CAD 环境中补做或验证。

The responsible engineer must review each draft. Complete any additional details and title blocks in CAD, and verify native dimension associations and updates after model changes.
