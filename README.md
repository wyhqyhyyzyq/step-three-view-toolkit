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

同一张 QX17 试验图上，V4.1 印出了 9 处深度符号和 5 处沉孔符号。四组都能确定 55 项几何信息。V4.1 的终印比 V4 慢 18.80 秒，比空白组慢 29.00 秒。改进集中在标注含义和复核流程。

The QX17 sheet shows nine depth symbols and five counterbore symbols. All four drawings conveyed 55 geometric items. The final V4.1 PDF took 18.80 seconds longer than V4 and 29.00 seconds longer than the bare control. The gains are in annotation clarity and verification.

[V4.1 实测、适用范围与用法 · Results, scope and workflow](docs/v4.1/README.md) · [English](README.en.md)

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

---

## 历史版本 · Previous releases

### 历史下载 · Previous downloads

| 版本 · Edition | 定位 · Purpose | 独立下载 · Download |
|---|---|---|
| **V4 全新专业零件出图版 · 1.5.15**<br>Professional Part-drawing Preview | 模型主导、国标选读、真实几何复核；零件加工图专业预览。<br>Model-led part drawings, GB/T guidance and exact-geometry review. | [ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v4.0.0-preview.1/step-three-view-v4-part-machining-1.5.15-preview.zip) · [V4 详细介绍](docs/v4-preview/README.md) |
| **V3.0.2 轻量模型部署版**<br>Lightweight / Offline | 原代码优先离线版，适合轻量模型辅助，也可无需AI运行。<br>Original code-led offline edition; optional lightweight models. | [ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-professional.zip) · [tar.xz](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-professional.tar.xz) |
| **V3.0.2 报价图版**<br>Quotation Drawings | 快速生成报价所需视图、关键尺寸及几何计算。<br>Quick quotation views, key dimensions and geometry calculations. | [ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-quote.zip) · [tar.xz](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-quote.tar.xz) |

V4是专业零件加工图预览版，仍需工程签审；正式装配图另行开发。原V3.0.2及报价图原包不变。 / V4 is a professional part-drawing preview requiring engineering review; formal assembly drawings are separate. The original v3.0.2 packages remain unchanged.

> **V4 零件加工图专业预览版（1.5.15）已另行提供。** 模型主导、28张按需Skill、固定A3/A2底图、真实源与原生图复核；三件九次实测数据及后两件原图详见 [V4 中英双语介绍及对照](docs/v4-preview/README.md)。预发行而非制造批准，原v3.0.2、报价版及原下载路径保留。
> **V4 Professional Part-drawing Preview (1.5.15)** is available separately. See the [bilingual V4 introduction and matched comparison](docs/v4-preview/README.md). This is a preview, not manufacturing approval. Original v3.0.2, quotation workflow and download links remain unchanged.


## V4 历史对照 · V4 comparisons

### 相比离线 V3.0.2 · 功能升级

- 模型自主选择视图与比例
- 28项专项按需选读
- MCP工具7项扩至34项
- 全剖按真实几何配准
- 半剖按对称结构选用
- 两三段阶梯剖实测
- 局部剖真材及边界核验
- 斜剖表达具专项引导
- 斜视真形及双换面实测
- 断面孔口后缘专项核验
- 局放真形及比例核验
- 断裂总长保真专项引导
- 旋转剖选型具专项引导
- 相贯孔轴及真实后缘复核
- 纵向肋板免剖线核验
- 对称重复结构等价核验
- 逐项核验定形与定位
- 孔槽通盲及深度核验
- 过轴剖优先标注引导
- 角度弧绑定真实角顶
- 直径半径倒角符号复核
- 单件外直齿轮规范复核
- 螺纹标准表达专项核验
- 弹簧规定画法专项引导
- 原生字形及印刷路径复核
- 三套预制国标底图直接调取
- 拒绝伪模板及越框侵题签

原版已有真实剖视、相贯、齿轮、螺纹及尺寸回读；以上是规划、规范和审查升级。斜剖、断裂、旋转剖及弹簧的专项引导不等于通用自动出图已验证。未做与 v3.0.2 同条件精度对照。

### 相比裸模型 · 三件九次实测

- 国标符合48→59项
- 硬错12→3，减少75%
- 适用硬项42→51/54
- 真源充分93→97/97
- 纯纸充分85→90/97
- 全源充分零件1→3件
- 三件线型专项硬错转通过
- 两件孔径均按过轴剖标注
- 齿轮分度线及齿根线规范
- 补读模数、齿数与压力角
- 一件消除实际尺寸碰线
- 两件字号字形硬错转通过
- 一件题签结构转通过
- 题签实际字距0→3件通过
- 自检均值131.64→69.06秒
- 自检平均下降47.54%

同一 GPT-6.2 Astra Ultra，结果属于冻结的 1.5.14-r1。整图平均耗时增加44.14%，固定纸面重建4/6不变，齿轮径向孔标注仍有偏差，三件均未达制造放行。1.5.15 模板另行实测，不混入本组。

### Compared with offline V3.0.2 · Capability upgrades

- Model-led views and scale
- 28 on-demand skill cards
- MCP tools grow from 7 to 34
- Source-aligned full sections
- Symmetry-guided half sections
- Verified two/three-step sections
- Local-section material/boundary checks
- Oblique-section guidance
- Verified auxiliary-view true shape
- Opening rear-edge section checks
- True-detail shape and scale checks
- Broken-view true-length guidance
- Rotated-section selection guidance
- Intersecting-bore geometry checks
- Longitudinal rib hatch checks
- Symmetry and repeat equivalence checks
- Shape/location obligation checks
- Through/blind bore and slot depths
- Through-axis dimension placement
- Angle arcs tied to actual vertices
- Diameter, radius and chamfer checks
- External spur-gear convention checks
- Thread convention checks
- Spring representation guidance
- Native glyph and print-path checks
- Three pre-built GB sheet templates
- Reject forged templates and intrusions

The previous version already supported true sections, intersections, gears, threads and dimension readback. These are planning, convention and review upgrades. Oblique sections, broken views, rotated sections and springs retain guidance-only boundaries for general automation. There is no matched v3.0.2 accuracy trial.

### Compared with the bare model · Three parts, nine runs

- Standards passes: 48 to 59
- Hard errors: 12 to 3 (−75%)
- Proven hard items: 42 to 51/54
- Source obligations: 93 to 97/97
- Paper-only obligations: 85 to 90/97
- Fully source-backed parts: 1 to 3
- Line-convention errors cleared on all three
- Two parts fully use axial-section diameter callouts
- Correct gear pitch and root lines
- Recover supplied module, teeth and pressure angle
- Eliminate actual dimension crossing on one part
- Typography errors cleared on two parts
- Title-structure error cleared on one part
- Title-spacing passes: 0 to 3
- Recorded checks: 131.64 to 69.06 s
- Recorded checking time drops 47.54%

Same GPT-6.2 Astra Ultra; results belong to frozen 1.5.14-r1. Mean end-to-end time increased 44.14%; paper-only reconstruction remained 4/6; radial-bore placement still had a deviation; none passed manufacturing approval. Separate 1.5.15 template checks are excluded.

## 采用及引用的国标 · Referenced GB/T standards

以下28个编号来自冻结包：25项带版次；17453、18594仅裸号，4458.2仅装配代码引用，三者版次均由官方登记补全。10609.2及4458.2只作装配范围边界。链接为官方登记。仅核查适用条款或实物专项，不代表全文通读、全部功能实施或国标认证。

### 主要制图规范（已有适用条款或专项证据）

- [GB/T 14689-2008](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7787CD3A7E05397BE0A0AB82A)：图幅、图框与对中符号
- [GB/T 10609.1-2008](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=0F8577CB9AB82D5819048A87920CABAB)：标题栏格式与分区
- [GB/T 14690-1993](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7889FD3A7E05397BE0A0AB82A)：主图及局部比例
- [GB/T 14691-1993](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D788A0D3A7E05397BE0A0AB82A)：制图字体、字高
- [GB/T 14665-2012](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=70754D508B84180E47F16754F19E13CE)：CAD字距及制图规则
- [GB/T 14692-2008](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=1072044E4F129FBC0423C354C2D6FE51)：第一角投影配置
- [GB/T 17451-1998](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D78FA3D3A7E05397BE0A0AB82A)：基本及特殊视图
- [GB/T 4458.1-2002](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D79F7BD3A7E05397BE0A0AB82A)：机械视图与局放
- [GB/T 4458.6-2002](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=98FC4489987C8309C89CC2816AFFCE9C)：全剖、半剖、阶梯剖及断面
- [GB/T 4457.4-2002](https://std.samr.gov.cn/gb/search/gbDetailed?id=2Z1fGS956m0&mode=p)：机械图线及粗细线组
- [GB/T 4457.5-2013](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=7E48457ABE06799AEBFB9E7C8651BF63)：剖面线及材料区域
- [GB/T 4458.4-2003](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7A185D3A7E05397BE0A0AB82A)：尺寸、角度及标注符号
- [GB/T 24739-2009](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=45A11E9DCDDF8AA40E0BA8093005C8B8)：倾斜结构真形真角
- [GB/T 4459.1-1995](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D76290D3A7E05397BE0A0AB82A)：螺纹及紧固件画法
- [GB/T 4459.2-2003](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=DB37A333DC65C632DE6538C6DAD74E44)：齿轮线型及啮合画法
- [GB/T 6443-2025](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=E5BD97CDEF7D48667688745F3319089A)：单件圆柱齿轮图样数据

### 辅助规范与按需引导（未全场景验证）

- [GB/T 17452-1998](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=06E5A0FCC09804941A558A9757815E14)：一般剖视和断面
- [GB/T 17453-2005](https://std.samr.gov.cn/gb/search/gbDetailedCNF?id=71F772D77C21D3A7E05397BE0A0AB82A)：一般剖面区域画法
- [GB/T 16675.1-2012](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=518C27563B4CB6F2AD7F962A42768242)：对称等简化画法
- [GB/T 16675.2-2012](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=B417261FEA72D7DFA7511F436BCC5344)：简化尺寸及重复合注
- [GB/T 18594-2001](https://std.samr.gov.cn/gb/search/gbDetailed?id=2UUNpIz1ZwM%3D&mode=p)：CAD数字字母符号字体
- [GB/T 4459.3-2000](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=6B91F79092CA8E3E4745C5D0DFD25E1E)：花键规定画法
- [GB/T 4459.4-2003](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=3F9A4EB0A1F6C9E483BAC10087F1B4B8)：弹簧规定画法
- [GB/T 4459.5-1999](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=32597378C7CB20302B983687DA7EE5CB)：中心孔规定画法
- [GB/T 15754-2025](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=C23AF6AF93CAE3BD30F1895AE521399A)：圆锥尺寸与公差
- [GB/T 4458.5-2003](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7A186D3A7E05397BE0A0AB82A)：仅保留已批准公差表达
- [GB/T 10609.2-2009](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7D331D3A7E05397BE0A0AB82A)：装配明细栏边界
- [GB/T 4458.2-2003](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7A184D3A7E05397BE0A0AB82A)：装配序号与编排边界

齿轮规定画法与单件制造图数据分开。装配明细/序号只作为范围预留，不代表正式装配图能力；自动公差新增模块仍暂停。

### Core drawing standards (selected clause or task evidence)

- [GB/T 14689-2008](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7787CD3A7E05397BE0A0AB82A)：Paper sizes, frames and centering marks
- [GB/T 10609.1-2008](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=0F8577CB9AB82D5819048A87920CABAB)：Title-block layout and fields
- [GB/T 14690-1993](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7889FD3A7E05397BE0A0AB82A)：Main and detail scales
- [GB/T 14691-1993](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D788A0D3A7E05397BE0A0AB82A)：Lettering and character height
- [GB/T 14665-2012](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=70754D508B84180E47F16754F19E13CE)：CAD typography and drawing rules
- [GB/T 14692-2008](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=1072044E4F129FBC0423C354C2D6FE51)：First-angle projection layout
- [GB/T 17451-1998](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D78FA3D3A7E05397BE0A0AB82A)：Basic and special views
- [GB/T 4458.1-2002](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D79F7BD3A7E05397BE0A0AB82A)：Mechanical views and details
- [GB/T 4458.6-2002](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=98FC4489987C8309C89CC2816AFFCE9C)：Full, half, offset and cross-sections
- [GB/T 4457.4-2002](https://std.samr.gov.cn/gb/search/gbDetailed?id=2Z1fGS956m0&mode=p)：Mechanical line types and widths
- [GB/T 4457.5-2013](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=7E48457ABE06799AEBFB9E7C8651BF63)：Section hatching and material regions
- [GB/T 4458.4-2003](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7A185D3A7E05397BE0A0AB82A)：Dimension, angle and annotation symbols
- [GB/T 24739-2009](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=45A11E9DCDDF8AA40E0BA8093005C8B8)：True shape and angles of inclined features
- [GB/T 4459.1-1995](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D76290D3A7E05397BE0A0AB82A)：Thread and fastener representation
- [GB/T 4459.2-2003](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=DB37A333DC65C632DE6538C6DAD74E44)：Gear line conventions and meshing views
- [GB/T 6443-2025](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=E5BD97CDEF7D48667688745F3319089A)：Individual cylindrical gear drawing data

### Supporting references (not fully validated across all cases)

- [GB/T 17452-1998](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=06E5A0FCC09804941A558A9757815E14)：General sectional views
- [GB/T 17453-2005](https://std.samr.gov.cn/gb/search/gbDetailedCNF?id=71F772D77C21D3A7E05397BE0A0AB82A)：General section-area representation
- [GB/T 16675.1-2012](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=518C27563B4CB6F2AD7F962A42768242)：Simplified drawing representation
- [GB/T 16675.2-2012](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=B417261FEA72D7DFA7511F436BCC5344)：Simplified and repeated dimensions
- [GB/T 18594-2001](https://std.samr.gov.cn/gb/search/gbDetailed?id=2UUNpIz1ZwM%3D&mode=p)：CAD Latin letters, digits and symbols
- [GB/T 4459.3-2000](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=6B91F79092CA8E3E4745C5D0DFD25E1E)：Spline representation
- [GB/T 4459.4-2003](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=3F9A4EB0A1F6C9E483BAC10087F1B4B8)：Spring representation
- [GB/T 4459.5-1999](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=32597378C7CB20302B983687DA7EE5CB)：Centre-hole representation
- [GB/T 15754-2025](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=C23AF6AF93CAE3BD30F1895AE521399A)：Cone dimensioning and tolerances
- [GB/T 4458.5-2003](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7A186D3A7E05397BE0A0AB82A)：Approved tolerances and fits only
- [GB/T 10609.2-2009](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7D331D3A7E05397BE0A0AB82A)：Assembly parts-list scope only
- [GB/T 4458.2-2003](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7A184D3A7E05397BE0A0AB82A)：Assembly numbering/layout scope only

These 28 references come from the frozen package: 25 include editions; 17453 and 18594 appear without editions, and 4458.2 appears only in the assembly-scope code. Official records complete those three editions; 10609.2 and 4458.2 are assembly scope only. Links point to official registrations. Selected clauses or specific task evidence do not establish full-text coverage, implementation of every requirement, or standards certification. Gear representation is separate from standalone manufacturing data; assembly references define scope only, and automated tolerance expansion remains deferred.

## 引用的工具与插件 · Referenced tools and plugins

### 主运行依赖（独立安装，沿用锁定版本）

- [cadquery-ocp-novtk 8.0.1.2.0](https://pypi.org/project/cadquery-ocp-novtk/8.0.1.2.0/)：真实三维测量与剖切（Apache-2.0 + LGPL-2.1/OCCT exception）
- [ezdxf 1.4.4](https://pypi.org/project/ezdxf/1.4.4/)：原生DXF及尺寸对象（MIT）
- [PyMuPDF 1.27.2.3](https://pypi.org/project/PyMuPDF/1.27.2.3/)：PDF实印矢量核验（AGPL-3.0 / commercial）
- [Pillow 13.0.0](https://pypi.org/project/Pillow/13.0.0/)：图像及像素诊断（MIT-CMU）
- [Quiddity 0.7.5](https://pypi.org/project/quiddity/0.7.5/)：源特征与PMI候选读取（Apache-2.0）
- [Draftwright 0.6.1](https://pypi.org/project/draftwright/0.6.1/)：几何制图候选方案（AGPL-3.0-only）
- [Shapely 2.2.0](https://pypi.org/project/shapely/2.2.0/)：轮廓及纸面碰撞计算（BSD-3-Clause）
- [packaging 26.4](https://pypi.org/project/packaging/26.4/)：依赖版本核验（Apache-2.0 OR BSD-2-Clause）
- [MCP SDK 1.30.0](https://pypi.org/project/mcp/1.30.0/)：主工具通信接口（MIT）
- [Pydantic 2.13.4](https://pypi.org/project/pydantic/2.13.4/)：输入数据验证（MIT）
- [pydantic-settings 2.14.2](https://pypi.org/project/pydantic-settings/2.14.2/)：配置校验（MIT）

### 随包互补插件（适用时调用）

- [rectpack 0.2.2](https://pypi.org/project/rectpack/0.2.2/)：关联视图排版候选（Apache-2.0）
- [cad-operations-skill 2.18.1](https://github.com/XiaoGuai23/cad-operations-skill/tree/f1b715db541213be2c9c14cb0ebcd70e7264097b)：齿轮剖面只读复核（MIT）
- [mcpFreeCAD 0.0.6](https://github.com/tspspi/mcpFreeCAD/tree/245d3e40472309e19660bae553d124776b906d88)：受限原生CAD诊断桥（Custom BSD-style attribution）
- [MCP SDK 2.4.1](https://pypi.org/project/mcp/2.4.1/)：独立FreeCAD桥通信（MIT）

rectpack 原始源包、齿轮只读源子集及mcpFreeCAD原轮包/独立依赖轮包均实际纳入。FreeCAD桥不默认启动；齿轮插件只提示，不能签审。上游齿轮插件固定提交f1b715d，80条删线反例检出76条。

### 外部选装（本体不随包）

- [FreeCAD 1.0.0](https://github.com/FreeCAD/FreeCAD/tree/1.0.0)：独立真实剖切复核（LGPL-2+; component-specific licences）
- [python-flint 0.8.0](https://pypi.org/project/python-flint/0.8.0/)：临界数值区间复核（MIT wrapper）
- [FLINT 3.3.1](https://flintlib.org/doc/introduction.html)：独立高精度数值计算（LGPL-3+）
- [GMP 6.3.0](https://gmplib.org/)：FLINT底层整数运算（LGPL-3/GPL-2 dual）
- [MPFR 4.2.2](https://www.mpfr.org/)：FLINT底层浮点运算（LGPL-3+）

FreeCAD 1.0.0 Linux受限剖切实测；另备26.3官方[独立安装资产](https://github.com/FreeCAD/FreeCAD/releases/tag/26.3)，尚未验证其完整制图。FLINT默认关闭并隔离安装，数值结果不改变原源；不能将未触发的插件归因为盲测增益。Analysis Situs、CGAL未并入。字体需合法自备，本项目34项MCP/28张Skill不是34个外部插件。

### Main runtime dependencies (separate installation)

- [cadquery-ocp-novtk 8.0.1.2.0](https://pypi.org/project/cadquery-ocp-novtk/8.0.1.2.0/)：Exact 3D geometry and sections（Apache-2.0 + LGPL-2.1/OCCT exception）
- [ezdxf 1.4.4](https://pypi.org/project/ezdxf/1.4.4/)：Native DXF and dimension objects（MIT）
- [PyMuPDF 1.27.2.3](https://pypi.org/project/PyMuPDF/1.27.2.3/)：Printed PDF vector verification（AGPL-3.0 / commercial）
- [Pillow 13.0.0](https://pypi.org/project/Pillow/13.0.0/)：Image and pixel diagnostics（MIT-CMU）
- [Quiddity 0.7.5](https://pypi.org/project/quiddity/0.7.5/)：Source features and PMI candidates（Apache-2.0）
- [Draftwright 0.6.1](https://pypi.org/project/draftwright/0.6.1/)：Drafting-plan candidates（AGPL-3.0-only）
- [Shapely 2.2.0](https://pypi.org/project/shapely/2.2.0/)：Contour and paper collision geometry（BSD-3-Clause）
- [packaging 26.4](https://pypi.org/project/packaging/26.4/)：Dependency version checks（Apache-2.0 OR BSD-2-Clause）
- [MCP SDK 1.30.0](https://pypi.org/project/mcp/1.30.0/)：Main tool protocol（MIT）
- [Pydantic 2.13.4](https://pypi.org/project/pydantic/2.13.4/)：Input-data validation（MIT）
- [pydantic-settings 2.14.2](https://pypi.org/project/pydantic-settings/2.14.2/)：Settings validation（MIT）

### Bundled complements (conditional use)

- [rectpack 0.2.2](https://pypi.org/project/rectpack/0.2.2/)：Related-view layout candidates（Apache-2.0）
- [cad-operations-skill 2.18.1](https://github.com/XiaoGuai23/cad-operations-skill/tree/f1b715db541213be2c9c14cb0ebcd70e7264097b)：Read-only gear-section review（MIT）
- [mcpFreeCAD 0.0.6](https://github.com/tspspi/mcpFreeCAD/tree/245d3e40472309e19660bae553d124776b906d88)：Guarded native CAD diagnostic bridge（Custom BSD-style attribution）
- [MCP SDK 2.4.1](https://pypi.org/project/mcp/2.4.1/)：Isolated FreeCAD bridge protocol（MIT）

The original rectpack sdist, limited read-only gear checker and mcpFreeCAD wheel/wheelhouse are actually bundled. The FreeCAD bridge does not start by default. The gear checker alerts but does not approve drawings; fixed upstream commit f1b715d reported 76 of 80 deleted-line controls.

### External optional runtimes (not distributed in the package)

- [FreeCAD 1.0.0](https://github.com/FreeCAD/FreeCAD/tree/1.0.0)：Independent genuine-section checks（LGPL-2+; component-specific licences）
- [python-flint 0.8.0](https://pypi.org/project/python-flint/0.8.0/)：Borderline interval arithmetic checks（MIT wrapper）
- [FLINT 3.3.1](https://flintlib.org/doc/introduction.html)：Independent high-precision arithmetic（LGPL-3+）
- [GMP 6.3.0](https://gmplib.org/)：FLINT integer arithmetic dependency（LGPL-3/GPL-2 dual）
- [MPFR 4.2.2](https://www.mpfr.org/)：FLINT floating-point dependency（LGPL-3+）

FreeCAD 1.0.0 Linux was verified in restricted section tests. Official [26.3 installation assets](https://github.com/FreeCAD/FreeCAD/releases/tag/26.3) are separate and not validated for end-to-end drafting. FLINT is off by default, installs in isolation, and cannot be credited for drawing gains when not invoked. Analysis Situs and CGAL are not included. Fonts must be legally supplied; 34 MCP tools/28 skills are project capabilities, not 34 third-party plugins. Original v3.0.2 skill attributions and inherited licence notices are preserved, not asserted as additional loaded V4 plugins.

This product includes software developed by Thomas Spielauer.

---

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
