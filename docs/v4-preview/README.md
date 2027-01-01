# 三视图工具包 · Three-View Drawing Toolkit

**V4 零件加工图专业预览版 1.5.15 · V4 Professional Part-drawing Preview 1.5.15**

**中英对照 · Chinese and English · v4.0.0-preview.1**

保留原 v3.0.2 独立离线轻量版，V4 专攻由模型自主规划、真实 CAD 执行和依据机械制图国标独立审查的零件加工图。此次是专业预览发布，不是可免签的制造图工具。正式装配图另行开发。

The original offline v3.0.2 remains unchanged. V4 focuses on model-led engineering drawings of individual parts, backed by genuine CAD geometry and independent drawing review. This is a professional preview, not unattended manufacturing approval. Formal assembly drawings are a separate development track.

## 两组提升 · Two comparisons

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

## V4 与离线 v3.0.2 的区别 · Comparison with offline v3.0.2

历史能力以正式 [v3.0.2 Release](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v3.0.2) 为基线。不是把旧版已存在的齿轮、螺纹、真实剖视或标注回读重新称为新发明。

The historical baseline is the public [v3.0.2 release](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v3.0.2). Existing gear, thread, true section and dimension-readback capabilities are not rebranded as new inventions.

| 方面 · Area | v3.0.2 原离线版 · Offline | V4 1.5.15 零件专业预览 · Professional preview |
|---|---|---|
| 工作方式 · Workflow | 安装后无需 AI、本地自动出图；保留报价/原专业两种模式。<br>Offline automation, no AI needed; original quotation/professional modes. | 由模型规划，多方法可选；真实CAD计算与独立复核。模型是否需要联网取决于宿主。<br>Model planning with alternative representations and exact CAD review; connectivity depends on the model host. |
| 输入 · Input | STEP/STP；原专业版已有双转换器核验的单配置SLDPRT。<br>STEP/STP plus supported dual-verified single-configuration SLDPRT in the original Professional mode. | 本次实证入口STEP/STP，绑定实际单个发生体。原SLDPRT流程继续用v3.0.2，本包不宣称直读。<br>Verified STEP/STP with individual occurrence binding. Keep v3.0.2 for its established SLDPRT path; no direct SLDPRT claim here. |
| 视图及尺寸 · Views and dimensions | 已有第一角三视图、补剖、局部详图、真实孔口和相贯、自动尺寸和冲突回读。<br>Existing first-angle views, sections/details, true opening/intersection curves, dimensions and conflict readback. | 按真实结构选视图，追查每个必要独立定形、位置、孔槽通盲/深度与重复特征；图面直接、唯一推导和受控数模分开报告。<br>Structure-led views, individual shape/location/depth and repeated-feature obligations; separate direct, uniquely derived and controlled-model evidence. |
| 特殊结构 · Special structures | 已有内/外圆柱齿轮和螺纹等画法。<br>Existing internal/external cylindrical gear and thread representations. | 分开齿轮、螺纹、弹簧专项；新增实证齿轮规范检查限于符合条件的单件外直齿轮，未知设计参数不猜。<br>Dedicated specialist skills; newly verified gear convention checks are bounded to qualifying external spur gears. No guessing missing specifications. |
| 纸面 · Sheet quality | 已有A3 DXF/PDF与图面核查；完整题签和原生关联仍需核。<br>Existing A3 DXF/PDF and review; complete title blocks and native associations require review. | 预制固定三种模板、字体与原生尺寸实印；动态字段仅填写已知值并核是否越界、碰线。<br>Three pre-built templates, native glyph/annotation print checks; established fields filled and checked for overflow/overlap. |
| 工具与范围 · Tools and scope | 原7项MCP；多实体整组投影/干涉核查，非完整自动装配尺寸。<br>Seven original MCP tools; group projection/interference checks, not complete assembly dimensioning. | 实测34项MCP、28专项；保留核心OCP/Quiddity/Draftwright/ezdxf等依赖口径。单件加工图包，不替代报价或正式装配图。<br>34 tested MCP tools, 28 skill cards; same core dependency versions including OCP/Quiddity/Draftwright/ezdxf. Individual parts, not quotation or formal assembly replacement. |

两版均要求工程复核。V4 不能根据三维形状编造材料、公差、粗糙度、热处理、齿轮精度或加工要求；自动公差模块暂不新增。

Both editions require engineering review. V4 does not invent materials, tolerances, surface finish, heat treatment, gear accuracy or process specifications from shape. Automatic tolerance expansion remains deferred.

## 同模型对照实验 · Same-model controlled comparison

### 实验结论 · Results

| 指标 · Metric | 裸模型 · Bare | V4 1.5.13 | V4 1.5.14-r1 |
|---|---:|---:|---:|
| 真实完成 / 正式质量通过 · Completed / formal passes | 3/3, 0/3 | 3/3, 0/3 | 3/3, 0/3 |
| 固定国标72项符合 · Passed checklist items | 48 | 52 | 59 |
| 硬错 / 建议偏差 · Hard errors / recommendations | 12 / 3 | 10 / 1 | 3 / 1 |
| 实际适用且已证硬项 · Applicable verified hard requirements | 42/54 | 44/54 | 51/54 |
| 真源充分义务 · Source obligations | 93/97 | 95/97 | 97/97 |
| 纯纸面充分义务 · Paper-only obligations | 85/97 | 89/97 | 90/97 |
| 真源三件等权均值 · Equal-part source mean | 96.41% | 98.04% | 100.00% |
| 纯纸三件等权均值 · Equal-part paper mean | 89.57% | 92.82% | 93.97% |
| 固定区域纯纸重建 · Fixed-region paper reconstruction | 4/6 | 4/6 | 4/6 |
| 实际题签字距 / 完整题签 · Title spacing / complete title | 0/3, 0/3 | 0/3, 0/3 | 3/3, 0/3 |
| 平均整图墙钟 · End-to-end mean | 23:10.99 | 31:00.61 | 33:24.92 |
| 已计自检秒 · Recorded check seconds | 131.64 | 196.38 | 69.06 |

- **对比裸模型：**明确国标符合+11，硬错−9（12→3），源充分+4，纯纸充分+5。
- **对比1.5.13：**明确国标符合+7，硬错−7（降低70%），源充分+2，纯纸充分+1。对旧版原有合格、已证源、纸面、固定区域证明未见丢失；对裸模型有一项合法局放由适用变为不适用，不能误计为退步或新增合格。
- **整图速度仍需改进：**三个新版任务均较旧版耗时更长，平均+2分24.32秒（+7.76%）；较裸模型+44.14%。已计自检平均下降64.84%，主要来自齿轮件旧版551.71→新版115.61秒，另两件增加51.13/2.98秒。不能承诺每件出图更快。
- **真实限制：**新版A件字号字形项GB22仍错，B/C件题签字段结构GB03仍错。三组均0/3正式生产放行。此轮采用1.5.14-r1，不是后续1.5.15整图测试。冻结对照包SHA-256：610c9f193d5350e5be9fc214551c29a23c630515dc1a499ce000badd63f4f4d4。

- **Against the bare model:** +11 clear standards passes, −9 hard errors (12 to 3), +4 source and +5 paper-only obligations.
- **Against 1.5.13:** +7 passes, −7 hard errors (70% fewer), +2 source and +1 paper obligation. No previously passed applicable item or proven source, paper or fixed-area coverage was lost versus 1.5.13; one legitimate detail-view rule changed to not applicable versus bare, not an invented pass or failure.
- **End-to-end speed still needs work:** all three new-version drawings took longer than 1.5.13; mean +2:24.32 (+7.76%), or +44.14% against bare. Recorded self-check means fell 64.84%, primarily driven by the gear (551.71 to 115.61 s); the other two grew by 51.13 and 2.98 s. It is not a universal speed improvement.
- **Remaining limitations:** sample A retained a GB22 typography issue, while B/C retained GB03 title-structure issues. All three groups had 0/3 formal manufacturing passes. This experiment used frozen 1.5.14-r1, not 1.5.15.

### 逐件结果 · Every matched run

| 样件 / 版本 · Part / arm | 国标符合/硬错 | 源 / 纸 / 总义务 | 全程s | 已计自检s |
|---|---:|---:|---:|---:|
| A 异形臂件 / Bare | 15/5 | 38/31/41 | 1733.44 | 367.04 |
| A / 1.5.13 | 17/4 | 40/35/41 | 1840.94 | 10.48 |
| A / 1.5.14-r1 | 20/1 | 41/35/41 | 2161.94 | 61.62 |
| B 六孔角板 / Bare | 16/3 | 27/27/27 | 1263.70 | 10.53 |
| B / 1.5.13 | 18/2 | 27/27/27 | 1386.67 | 26.95 |
| B / 1.5.14-r1 | 19/1 | 27/27/27 | 1389.54 | 29.94 |
| C 齿轮 / Bare | 17/4 | 28/27/29 | 1175.82 | 17.36 |
| C / 1.5.13 | 17/4 | 28/27/29 | 2354.21 | 551.71 |
| C / 1.5.14-r1 | 20/1 | 29/28/29 | 2463.29 | 115.61 |

同为 GPT-6.2 Astra Ultra、同原始提示、同 CAD/字体、同源件、同预算（45分钟/60业务动作）；按冻结顺序前三件，每件每版一次，不是同件重复三次。72条固定国标评分含不适用6、设计边界3/组，不能宣传为通用国标正确率。实际已计自检只统计可确认命令时间，不等于所有模型思考用时。

Same GPT-6.2 Astra Ultra model, source file, original prompt, CAD environment/fonts and budget (45 minutes/60 business actions). The first three parts in the pre-established order were evaluated once under each condition. The fixed 72-item checklist includes six not-applicable and three design-boundary items per group: not an industry-wide accuracy claim. Recorded checking measures identifiable executed commands, not all model reasoning.

完整公开报告 · [Verification summary](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4-preview/AB07-public-summary.zh.md) · [Nine runs CSV](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4-preview/AB07-public-nine-runs.csv) · [Group means CSV](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4-preview/AB07-public-group-means.csv)

### 质检固定回放 · Controlled checking replay

旧/新版历史五件固定操作、25对交错执行、50次实际运行，完整证据摘要相同。3次源链+3次指定PDF回读固定序列 26.1866→6.1815秒（−76.39%）；同源热规划7.8676→0.0464秒，源和依赖未变才复用，最终独立真源审查仍要做。该受控局部回放不能抵消真实整图变慢。

Five known historical parts, 25 crossed pairs, 50 actual executions and identical complete evidence summaries. A fixed sequence of three source calls and three designated PDF checks fell from 26.1866 to 6.1815 s (−76.39%); same-source warm planning fell from 7.8676 to 0.0464 s. Reuse is restricted to unchanged source and dependencies; independent final geometry verification remains. These controlled subtask timings cannot offset slower real end-to-end results.

## 实际同件原图 · Matched original drawings

仅展示最后两个样件，裸模型和1.5.14-r1直接生成的四个原PNG，原字节保存；没有拼图、二次渲染或修图。它们是原封盘审图稿，不是1.5.15新整图或生产批准。

Only the last two matched parts are shown, using the bare and frozen 1.5.14-r1 arms' four unchanged PNG originals. No composites, secondary rendering or image alteration. They are the originally sealed review drawings, not a 1.5.15 whole-drawing retest or manufacturing approval.

**B 六孔角板 · Six-hole corner plate (Jubilee)**

| 裸模型 · Bare | V4 1.5.14-r1 |
|---|---|
| ![Bare corner-plate original](https://raw.githubusercontent.com/wyhqyhyyzyq/step-three-view-toolkit/main/docs/v4-preview/K03-bare.png) | ![V4 corner-plate original](https://raw.githubusercontent.com/wyhqyhyyzyq/step-three-view-toolkit/main/docs/v4-preview/K03-V4-1.5.14-r1.png) |

**C 单件直齿轮 · Individual spur gear (E3D ToolChanger)**

| 裸模型 · Bare | V4 1.5.14-r1 |
|---|---|
| ![Bare gear original](https://raw.githubusercontent.com/wyhqyhyyzyq/step-three-view-toolkit/main/docs/v4-preview/K02-bare.png) | ![V4 gear original](https://raw.githubusercontent.com/wyhqyhyyzyq/step-three-view-toolkit/main/docs/v4-preview/K02-V4-1.5.14-r1.png) |

角板源Joshua Vasquez / Machine Agency (UW), CC BY 4.0；齿轮源E3D-Online Ltd / ToolChanger, GPL-3.0-or-later。图纸由相同公开STEP派生，齿轮两图的原生可编辑DXF及对应原始STEP、许可证随附件提供。原作者不为本次审图结果背书。详见 [完整来源及署名](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4-preview/ATTRIBUTION.md)。

Corner plate: Joshua Vasquez / Machine Agency (UW), CC BY 4.0. Gear: E3D-Online Ltd / ToolChanger, GPL-3.0-or-later. Drawings derive from the source STEP files; the corresponding original editable gear DXFs, upstream STEP and licence are included as an attachment. No upstream endorsement is implied. See the [full attribution and licence notice](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4-preview/ATTRIBUTION.md).

## 1.5.15 固定模板专项修复 · Separate 1.5.15 fixed-template improvement

1.5.14两件题签失败的根因是模型没有取得已封存的真实模板文件，转而自行画题签后试图补救。1.5.15增加一个实际MCP调取入口 pro_fixed_sheet_template，直接取得预制真实原生DXF，保留全部固定图框、19个固定标签、可填写字段、物理比例。模型只加工程图内容、填已知字段；固定结构一次验收，不重复求字体轮廓。

The two 1.5.14 title-structure failures stemmed in part from the missing direct template-retrieval path. The model drew title areas itself and attempted to repair them. The new pro_fixed_sheet_template tool returns a genuine pre-built editable DXF with the fixed frame, 19 labels, field anchors and physical scale. The model adds part geometry and known fields; immutable structure is verified once instead of recomputing static glyph outlines.

| 已独立核验 · Independently verified | 1.5.15 |
|---|---|
| A3装订、A3不装订、A2不装订 | 三种固定资产及干净离线安装通过；每种40固定线、82实际固定印墨路径、6动态字段的独立试验通过。<br>All three immutable variants and clean offline installation passed; each independently checked 40 fixed lines, 82 printed paths and six dynamic fields. |
| 实际MCP调用中位数 · Actual retrieval median | 0.0988 / 0.0874 / 0.0982 s；首冷1.974 s。<br>Cold first call 1.974 s. |
| 题签打印与复核 · Direct title print and check | 1.614 / 1.210 / 1.207 s，专项而非整图。<br>Specialist task, not end-to-end time. |
| 错误反例 · Negative controls | 自画、伪造资产/issue、改线、越框、侵题签、错误纸幅、字段溢出均拒；额外PDF文字、白栅格覆盖和黑栅格越框的真实反例均拒。<br>Handmade/forged/changed sheets, border/title intrusion, wrong paper and overflow are rejected; extra PDF text and raster overlays/cross-border images are also rejected. |
| 旧能力 · Existing checks | 旧8套回归通过，19个正反例语义一致；历史31原生DIM及381正文图元、另一实际7 DIM及44正文图元均保留。<br>Eight legacy regression suites passed and 19 positive/negative semantic results matched. Historical tests preserved 31 native dimensions/381 body entities and another seven dimensions/44 body entities. |

此候选现有34个实际MCP工具；在r1的33个原schema上只增加模板调取入口，28项Skill保持，D04更新。全包仍以工程/用户实际审查为限；未验证字体、打印器、A1全图或正式装配图须另验。1.5.15没有参加此前九次盲测，暂不宣传它的整图正确率、速度或完成制造图的能力。

This candidate exposes 34 verified MCP tools: the 33 previous schemas remain and the template retrieval tool is added. The 28 skill cards remain, with D04 updated. Unverified fonts, printers, full A1 sheets and actual assembly drawings remain subject to separate checks. 1.5.15 did not participate in the nine whole-drawing trials; do not attribute their accuracy, timing or manufacturing capability to it.

## 下载与使用 · Downloads and workflow

| 版本 · Edition | 原生项目包 · Package |
|---|---|
| V4 1.5.15 Professional Preview | [Download exact preview ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v4.0.0-preview.1/step-three-view-v4-part-machining-1.5.15-preview.zip) |
| SHA-256校验 · Checksums | [SHA256SUMS.txt](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v4.0.0-preview.1/SHA256SUMS.txt) |
| 齿轮对应可编辑源 · GPL corresponding source | [E3D gear source and editable drawings](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v4.0.0-preview.1/E3D-gear-corresponding-source.zip) |
| v3.0.2离线轻量原版 · Original offline | [Existing v3.0.2 downloads](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v3.0.2) |

预览ZIP SHA256：6bf20b53cfd05e6078a54e8877e23ac3497f53d129a12aaacdf41cad602170cc。以发布附带的独立V4 ZIP为准，GitHub自动源码压缩包并非新V4安装包。解压后按 install-part-machining.py 安装，放入STEP，运行 run-installed-part-machining.py 建立MCP。用 pro_fixed_sheet_template 先取实际模板，在该图上生成正文。Linux离线安装已实证，完整Windows环境未在本轮核定；可选FreeCAD运行时需另装，FLINT默认关闭。实测模型GPT-6.2 Astra Ultra，未对更低模型做能力门槛对照，故不宣称某个未经验证的最低版本。

Preview ZIP SHA-256: 6bf20b53cfd05e6078a54e8877e23ac3497f53d129a12aaacdf41cad602170cc. Use the attached standalone V4 ZIP, not GitHub's automatically generated repository source archives. Extract, follow install-part-machining.py, place a STEP file in the workspace, and run run-installed-part-machining.py for the MCP. Obtain an actual sheet with pro_fixed_sheet_template before adding drawing content. Offline Linux installation was verified; the complete Windows workflow remains unqualified in this round. Optional native FreeCAD runtime must be installed separately; FLINT is off by default. The tested model was GPT-6.2 Astra Ultra; lower-model thresholds have not been tested.

**预发布说明：**三件有限真实对照证明了部分规范性和质检改进，尚未证明总体出图时间优势或普适正确率；所有9张本轮案例均未授权制造。请在工程人员完成最终实印、全源义务及批准设计参数核查后再使用。

**Preview notice:** the three-part matched experiment demonstrates bounded gains in drafting conventions and selected checks, not universal quality or faster overall generation. None of the nine review drawings was approved for manufacturing. Qualified engineering review of printed drawings, full source obligations and approved design inputs is required.
