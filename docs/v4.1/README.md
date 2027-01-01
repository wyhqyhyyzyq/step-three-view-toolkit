# 三视图工具包 · Three-View Drawing Toolkit

**v4.1.0-preview.1 · 零件加工图专业预览版 · Professional Part Drawings Preview**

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

## 同件对照 · QX17 results

| 核验项 · Metric | V4 1.5.15 | V4.1 改前 · Before | V4.1 改后 · After | 空白组 · Control |
|---|---:|---:|---:|---:|
| 直接明确 / 唯一可推 · Explicit / inferred | 46 / 9 | 47 / 8 | 47 / 8 | 48 / 7 |
| 可确定的几何项 · Items covered | 55/55 | 55/55 | 55/55 | 55/55 |
| 原生可编辑尺寸 · Editable dimensions | 45 | 45 | 48 | 45 |
| 深度 / 沉孔图符 · Depth / counterbore symbols | 0 / 0 | 0 / 0 | 9 / 5 | 0 / 0 |
| 基本视图 / 剖视 · Base / section views | 1 / 4 | 1 / 5 | 3 / 4 | 3 / 4 |
| 隐藏轮廓 · Hidden outlines | 0 | 0 | 0 | 0 |
| 剖面线宽 · Hatch stroke (mm) | 0.25 | 0.25 | 0.25 | 0.18 |
| 剖线法向间距 · Hatch pitch (mm) | 3.75 | 2.54 | 3.65 | 2.69 |
| 直线穿尺寸箭头 · Arrowhead crossings | 0 | 3 | 2 | 0 |
| 净体积 · Volume (mm³) | 817092.38 | 817092.38 | 817092.38 | 817092.22 |
| 首印 · First PDF (s) | 356.7 | 407.8 | 381.5 | 363.4 |
| 终印 · Final PDF (s) | 820.2 | 854.6 | 839.0 | 810.0 |
| 含自查 · Including self-checks (s) | 998.7 | 1023.1 | 1030.8 | 894.4 |

## V4.1 具体改了什么

### 从零件到图纸

V4.1 延续 V4 的单件加工图流程。输入 `STEP` 或 `STP` 时仍直接读取几何。识别到 `.SLDPRT` 零件才进入专用导入流程，核对配置、单位、实体范围和导出几何。原生路径需要 Windows 和已获许可的 SOLIDWORKS。离线路径需显式选择，适用于受支持的单配置零件。某一路校验失败后，程序保留拒绝结果，不会自动换另一路。

V4 已有剖视与尺寸复核能力。V4.1 新增 `pro_insert_axonometric`，从同一实体独立导出正等轴测 DXF，重新读取后插入图框右下角，避开标题栏、视图与尺寸。QX17 轴测比例为 1:2，回读核对了 81 个图元。四组都按提示词放置了轴测图，V4.1 的变化是把导出、插入与校验纳入工具包。

### 从读出数字到看清加工含义

以两只 Ø6.00 mm 的盲孔为例，V4.1 在 C-C 剖视中分别标出 ↧12.00 和 ↧18.00，避免把同径孔理解为同深孔。闭底槽在俯视图标宽 12.00 mm、总长 48.00 mm，A-A 标深 ↧8.00 mm。槽宽量取两壁间距。相贯通道没有独立孔底，不把圆柱壁长度当成盲孔深度。

QX17 首印已有 14 个原生图符，打印路径只完整核到 10 个。调整尺寸位置并从 DXF 重新打印后，才在 PDF 中核到全部 9 个深度符号和 5 个柱形沉孔符号。交付文件保留原生 DXF、直接打印的 PDF、同版 PNG 和独立轴测 DXF。图面问题回到生成流程修正。

### 经验库如何影响选图

原有 45 条经验保留。新增 4 条分别用于孔槽图符、剖面线、阶梯剖取舍和原图输出。选图前读取适用条目，结合实际几何决定如何使用。

阶梯剖先核对各孔的深度、位置、后缘和连通关系。QX17 的候选转折会经过后侧盲孔并截断横向通道，因此保留四个独立剖视。专项几何试验中，两段和三段平行通孔各有一个正例，漏孔、重复计孔、分组不共面及无实材转折区四种情况均被拦截。

普通剖面按纸面比例校验方向、细线宽度和法向间距。本例采用 45°、0.25 mm 和约 3.65 mm。该间距是本例的版式选择，不能当作统一国标数值。另修正了过轴剖视外径、槽定位共顶点和混排文字宽度的误判，并改进了 Windows 长路径兼容性和字体检查的编码处理。

### 相比 V4 与空白组

与 V4 相比，V4.1 在同一张 A2 上保留主视、俯视和左视，前孔轴高 30.00 mm 可以直接读出。V4 需要结合水平剖切位置判断。与空白组相比，V4.1 多标了 9 处深度和 5 处沉孔图符，净体积读数也与高精度复算一致。空白组直接标出的几何项反而多一项。

四组均能直接读出或唯一推导全部 55 项。新增的图符让孔深和沉孔含义更明确，新增的尺寸对象并不等于多覆盖了三项几何。V4.1 比 V4 晚 18.80 秒完成终印，比空白组晚 29.00 秒。

### 实测边界

同一模型在独立会话中处理相同的 QX17 STEP 文件和提示词。四组各出一张 A2 图，主比例 1:1。空白组使用通用 Python 库，没有项目技能、程序或模板。前三组并行，空白组随后单独计时。同一名审图者先读匿名原图，再按 55 项几何基准逐项核对。图符、线宽、体积和时间另计。这是一件零件的单轮结果。

表中的“改前”指原始 V4.1 恢复包，“改后”指带 49 条经验的四组试验候选，早于下文的单独修复。V4 对照采用公开的 1.5.15 预览包。旧版发布页中其他样件的成绩未计入本表。

空白组的净体积少 0.16 mm³。用同一 STEP 和默认积分设置可复现这一差异。提高积分精度后，结果稳定为 817092.38 mm³。该差异反映本轮积分设置对末位数字的影响。

SLDPRT 未参加四组对照。此前单独测试的 21 件零件中，原生路径有 9 件通过导入几何核验，离线路径有 12 件通过，其中 8 件两路均通过。这是较早的导入专项记录，未在本轮候选上重跑全部 21 件加工图。两种路径都需要复查配置和特征含义。

### 原试验图的局限

受测 V4.1 的 14 处图符均能在终稿中核到，但整图审核器把凸台上的圆锥倒角送入了平面倒角检查，保留拒收结果。孔组和复合图符的几何证明、部分线宽检查当时未完成。另查到 A-A 的 4×Ø5.00 有两处界线穿箭头，B-B 的前沉孔深度界线穿过左前角孔。V4 和空白组均未发现直线穿尺寸箭头。各组都未获得制造放行，外部 CAD 重生成、STEP 动态关联和实体打印仍需验证。

### 修复后单独复核

同一 QX17 模型重新出图，核对了 3 个基本视图、4 个剖视、48 个可编辑尺寸和 14 处图符。圆锥倒角按真实圆边、轴向高度、半径差和投影落点核验。沉孔和盲孔须能追溯到实际孔口、环形台肩或孔底。

按扩展后的规则复查原 V4.1 试验图，共发现 2 处直线穿箭头、3 处尺寸界线穿过无关圆孔。调整原生尺寸界线的起点和断开位置后，复查 95 个尺寸箭头及线性和对齐尺寸，以上 5 处问题均已消除。其他三组未按新增的穿孔规则重评，表中穿箭头一行仍按原口径统计。

原有 15 个改错案例均被拒收。针对等径、等长的孔段，新检查还对比两端开口方向、封闭孔底和同轴台阶。3 组同类孔可合并，6 组异类孔均被拦下。6 份穿线测试图中的问题也全部检出，包括平行于箭身的线和斜向折线。独立预览包另查文件清单、校验值和文档链接。

本次只复核改动涉及的同件图纸，未替换四组原始成绩。程序接受这张图进入独立审查。长圆槽定位、C-C 的相切边界、轴测图中文字和图纸重建仍需复核，不能据此直接加工。

## What changed in V4.1

### From a part to a drawing

V4.1 builds on V4’s single-part workflow. STEP and STP files go straight to the geometry engine. Only an identified SLDPRT part activates the dedicated importer. It checks the configuration, units, solid scope and exported geometry. The native route requires Windows and a licensed installation of SOLIDWORKS. The explicitly selected offline route covers supported single-configuration parts. A failed check stops that route without switching backends.

V4 already supported sections and dimension checks. The new `pro_insert_axonometric` tool exports a separate isometric DXF from the same solid, reads it back and places it in the lower-right corner clear of the frame, title block, views and dimensions. The QX17 inset uses a 1:2 scale, with 81 entities checked against the export. All four runs included an isometric view as requested. V4.1 brings the export, placement and verification into the toolkit.

### What the operator sees

Section C-C shows two Ø6.00 mm blind holes with separate depths of ↧12.00 and ↧18.00. The top view gives the slot width of 12.00 mm between its walls and the overall length of 48.00 mm. Section A-A shows the depth of ↧8.00 mm. An intersecting passage has no separate bottom, so its cylindrical wall length is never treated as a blind depth.

The first QX17 DXF contained all 14 symbols. Only ten could be fully verified in the first PDF. After repositioning dimensions and printing again from the DXF, all nine depth symbols and five counterbore symbols were verified in the PDF. The workflow retains the native DXF, its direct PDF and PNG outputs and the independent isometric DXF. Corrections happen in the drawing process before reprinting.

### How the rules guide view selection

The 45 existing rules remain in place. Four new entries cover hole and slot symbols, hatching, offset-section selection and direct output. The workflow reads the relevant entries before selecting views and checks them against the actual solid.

Before combining sections, the workflow checks depths, positions, rear edges and connected passages. The proposed offset on QX17 crossed a rear blind hole and cut through the transverse passage. Four separate sections were retained. Separate geometry tests accepted one two-plane and one three-plane through-hole example. They rejected missing holes, double counting, noncoplanar groups and turns without a solid corridor.

Hatching is checked at print scale. QX17 uses a 45° angle, a 0.25 mm stroke and approximately 3.65 mm perpendicular spacing. The spacing is a design choice for this specific layout. Other fixes address false rejections of outside diameters in axial sections, shared slot datum vertices and mixed-text widths, plus Windows long paths and font-probe encoding.

### Compared with V4 and the bare model

V4.1 keeps front, top and left views on the same A2 sheet. The front bore’s 30.00 mm axis height is directly dimensioned. V4 requires the reader to relate it to the horizontal section. Compared with the bare model, V4.1 supplies the same 14 additional symbols and matches the higher-precision volume calculation. The bare model expressed one more geometric item directly.

All four drawings convey the same 55 items either directly or by unique inference. Three extra editable dimensions do not increase the number of geometric items covered. The final V4.1 PDF took 18.80 seconds longer than V4 and 29.00 seconds longer than the bare control.

### Test scope

The same model received an identical prompt and QX17 STEP file in four separate sessions. Each produced one A2 sheet at a main scale of 1:1. The bare control had general-purpose Python libraries with no project skills, drawing package or templates. The first three sessions ran concurrently. The control was timed separately afterward. One reviewer examined the anonymized originals before checking 55 geometric items. Symbols, line weights, volume and time were assessed separately. This was a single run per configuration on one part.

“Before” denotes the original V4.1 recovery package. “After” denotes the tested V4.1 candidate with 49 rules, before the separate fixes below. The V4 baseline was the public 1.5.15 preview. The table excludes results for other parts from the previous release.

The bare control displayed a volume 0.16 mm³ below the reference. The default integration settings reproduced this difference on the same STEP file. Tighter integration settings converged to 817092.38 mm³.

SLDPRT was excluded from the four-way comparison. In an earlier, separate set of 21 import tests, nine parts passed geometry checks through the native route, twelve through the offline route and eight through both. These checks covered import geometry. The current candidate did not repeat all 21 complete drawings. Configuration and feature intent still need review on both routes.

### Limitations of the original trial

All 14 symbols were verified in the final V4.1 PDF. Full-sheet admission still failed because the validator applied a planar chamfer check to the conical chamfer on the boss. Feature-group and compound-symbol evidence and some line-weight checks were still pending at that point. In section A-A two extension lines cross arrowheads at 4×Ø5.00. In B-B the front counterbore depth extension line crosses the front-left mounting hole. Neither V4 nor the control showed straight lines crossing dimension arrowheads. None of the drawings was approved for production. Regeneration in external CAD, dynamic STEP associations and physical printing remain unverified.

### Separate verification after the fixes

A fresh QX17 drawing retained three basic views, four sections, 48 editable dimensions and 14 depth or counterbore symbols. The chamfer check uses circular rims, axial height, change in radius and projected anchors. Recesses and blind holes require evidence of an actual mouth, annular shoulder or floor.

The expanded checks found two strokes through arrowheads and three dimension extensions through unrelated holes in the original V4.1 trial. After adjusting the starts and breaks of native extension lines, a recheck of all 95 dimension arrows and the linear and aligned dimensions found none of these five crossings. The other three groups were not rescored for hole crossings. The arrowhead row in the table retains its original definition.

The validator rejected the original 15 deliberately incorrect cases. It also compares opening directions, closed floors and coaxial steps on bore segments with the same diameter and span. It accepted three equivalent groups and rejected six dissimilar groups. It detected the defects in all six clearance fixtures, including a stroke parallel to the arrow axis and a jogged extension. Separate preview package checks cover file lists, checksums and documentation links.

This untimed check retains the original four-way results. The drawing was admitted for independent review. Slot location, the tangent boundary in C-C, Chinese caption typography and reconstruction from the drawing still require review before any manufacturing decision.

## 采用及引用的国标 · Referenced GB/T standards

| 专项 · Topic | 参考标准 · References |
|---|---|
| 尺寸与简化注法 · Dimensions and simplified notation | GB/T 4458.4—2003、GB/T 16675.2—2012 |
| 剖视与剖面线 · Sections and hatching | GB/T 4458.6—2002、GB/T 4457.5—2013 |
| 投影与轴测 · Projection and axonometry | GB/T 14692—2008、GB/T 4458.3—2013 |
| 机械工程 CAD 制图 · Mechanical CAD drafting | GB/T 14665—2012 |

以上列出本次改动涉及的标准。图符数量、间距选择和单项检查结果均不能代替整图符合性审查。

These references cover the changes described here. Symbol counts, selected spacing and individual checks do not establish full-sheet compliance.

## 使用与复核 · Workflow and review

1. 使用 Python 3.12，在独立目录中运行 `install-part-machining.py` 配置环境和字体。使用 `run-installed-part-machining.py` 启动 MCP。
2. 选择一个有效实体。对 `.SLDPRT` 核实配置及导出的 STEP，保留原件与派生件的校验值。普通 STEP/STP 不启动原生转换。
3. 通过 `pro_fixed_sheet_template` 取得底图。检查投影、剖面、尺寸和图框后，再插入独立轴测。回读实际输出，保留全部警告。

1. Use Python 3.12 and a separate directory. Configure dependencies and fonts with `install-part-machining.py`. Start the MCP server with `run-installed-part-machining.py`.
2. Select one valid solid. For SLDPRT, check the configuration and exported STEP file and retain both hashes. Ordinary STEP/STP input skips native conversion.
3. Obtain a sheet with `pro_fixed_sheet_template`. Check projections, sections, dimensions and borders before inserting the exported isometric view. Inspect the saved files and retain all warnings.

**历史版本 · Previous releases** · [V4 1.5.15](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v4.0.0-preview.1) · [V3.0.2](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v3.0.2)