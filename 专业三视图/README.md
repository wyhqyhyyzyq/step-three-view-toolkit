# 专业三视图 · Professional drawings

**v4.1.0-preview.1 · 版本说明 · Version notes**

## 两组提升 · Two comparisons

### 本版核心更新（V4.1）

1. **按需导入** SLDPRT
2. **轴测入图** 先导出再插入
3. **制图经验** 45→49条
4. **孔槽标注** 区分孔深与沉孔
5. **阶梯剖视** 合并前核对孔道
6. **剖面线距** 按纸面比例复核
7. **实印检查** 核对图符和箭头
8. **原图输出** 取消二次渲染
9. **标注修复** 校验外径和槽位
10. **安装修复** 兼容长路径
11. **倒角核验** 支持圆锥面
12. **穿线检查** 复核箭头与孔口
13. **发布检查** 核对包与文档

### 相比 V4 1.5.15 · QX17 实测

- **深度图符** 0→9处
- **沉孔图符** 0→5处
- **可编辑尺寸** 45→48个
- **直接明确** 46→47项
- **终印用时** 增加18.8秒

### 相比空白组 · QX17 实测

- **孔槽图符** 0→14处
- **可编辑尺寸** 45→48个
- 体积差 0.16→0.00 mm³
- **几何覆盖** 同为55/55
- **终印用时** 增加29秒

### Highlights (V4.1)

1. **SLDPRT input**
2. **Isometric DXF**
3. **45→49 rules**
4. **Hole symbols**
5. **Offset checks**
6. **Hatch spacing**
7. **Print checks**
8. **Direct export**
9. **Anchor fixes**
10. **Path fixes**
11. **Cone checks**
12. **Line checks**
13. **ZIP checks**

### Compared with V4 1.5.15 · QX17

- ↧ symbols 0→9
- ⌴ symbols 0→5
- Dimensions 45→48
- Explicit 46→47
- PDF time +18.8 s

### Compared with the bare model · QX17

- Symbols 0→14
- Dimensions 45→48
- ΔV 0.16→0.00 mm³
- Both cover 55/55
- PDF time +29 s

[V4.1 预览版下载 · Download preview](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v4.1.0-preview.1)

### V4.1 穿线检查范围

`print_clearance` 在单页 PDF 上检查直线是否穿过实心箭头，平行于箭轴的线也要核对与本尺寸的连接。它还将 DXF 中线性和对齐尺寸的直线段与实印线段匹配，检查斜线、相连的折线和深度尺寸界线是否穿过无关圆孔。

按同一套扩展规则复查 QX17，原试验图检出 5 处干扰，首次修图后仍有 2 处界线穿孔，其中 54.00 mm 定位尺寸的界线穿过了 Ø16.00 mm 沉孔。再次调整界线后，复查未检出这两类干扰。四组试验对照表中的穿线数据仍只统计穿箭头的情况。

单件复查结果仅适用于受检图纸。请放大终印图，逐处核对孔中心定位、相切或遮挡的轮廓、曲线、未匹配的线段及其他标注类型。请根据源模型确认每个孔的两端结构、入口方向和剖切壁归属。

本轮在 Windows 上实测了显式离线导入。未测试原生 SLDPRT 后端、其他操作系统或可选的 FreeCAD 运行时。随附的齿轮轮廓测试另需 `pytest`，主运行依赖未包含它。

### V4.1 crossing checks

On a single PDF sheet, `print_clearance` checks straight strokes through filled arrowheads. For strokes parallel to an arrow, it checks attachment to that dimension. It also matches straight segments of linear and aligned DXF dimensions to the print and checks for crossings through unrelated circular openings, including oblique lines, connected segments and depth extensions.

Using the same expanded checks on all three QX17 drawings, we found five crossings in the original trial and two extension lines crossing holes after the first revision. One extension from the 54.00 mm location dimension crossed a Ø16.00 mm counterbore. After a second adjustment, the checks detected neither type of crossing. The four-way comparison still counts arrowhead crossings only.

These results apply only to the sheets checked. Zoom in on the final print to review hole-centre locations, tangent or obscured outlines, curves, unmatched segments and other annotation types. Check each hole's two ends, entry direction and section walls against the source model.

This round tested explicit offline import on Windows. The native SLDPRT backend, other operating systems and the optional FreeCAD runtime remain untested. The included gear contour test requires `pytest` separately from the main runtime dependencies.

> **工程审图预览 · Engineering review only**
>
> 下表记录修复前的四组实测。修复后对同件重新核查，未重新计时。所有图纸均需工程人员复核。
>
> The table records the original four-way trial. The later QX17 verification was untimed. All drawings require engineering review.

同一张 QX17 试验图上，V4.1 印出了 9 处深度符号和 5 处沉孔符号。四组都能确定 55 项几何信息。V4.1 的终印比 V4 慢 18.80 秒，比空白组慢 29.00 秒。改进集中在标注含义和复核流程。

The QX17 sheet shows nine depth symbols and five counterbore symbols. All four drawings conveyed 55 geometric items. The final V4.1 PDF took 18.80 seconds longer than V4 and 29.00 seconds longer than the bare control. The gains are in annotation clarity and verification.

[V4.1 详细介绍与实测 · Full results](../docs/v4.1/README.md)

以上对照仅针对 V4.1 单件加工图流程。下方保留 V3.0.2 离线专业版的说明。

The comparison above applies to the V4.1 single-part workflow. The standalone V3.0.2 offline instructions follow.

---

## V3.0.2 · 原版说明 · Previous edition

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