# 三视图工具包 · Three-View Drawing Toolkit

**V4 零件加工图专业预览版 1.5.15 · V4 Professional Part-drawing Preview 1.5.15**

**中英对照 · Chinese and English · v4.0.0-preview.1**

保留原 v3.0.2 独立离线轻量版，V4 专攻由模型自主规划、真实 CAD 执行和依据机械制图国标独立审查的零件加工图。此次是专业预览发布，不是可免签的制造图工具。正式装配图另行开发。

The original offline v3.0.2 remains unchanged. V4 focuses on model-led engineering drawings of individual parts, backed by genuine CAD geometry and independent drawing review. This is a professional preview, not unattended manufacturing approval. Formal assembly drawings are a separate development track.

## 本版核心更新 · Highlights

1. **模型主导，几何代码兜底。** 不把固定三视图或剖切方案限定为唯一答案；模型选择合适视图、剖面、尺寸和比例，代码追查真实几何、定形定位以及必要孔槽深。
2. **通读总则 + 28 张选读 Skill。** 只在实际需要时读取完整专项，涵盖半剖、阶梯剖、局部剖、斜视、断面、局放、符号、尺寸、特殊结构等。国标优先；合理不同表达允许成立。
3. **用图纸真正说明白零件。** 尺寸少而不漏、同型可证合注，剖视足以表达内部时不再使用冗余虚线。真实源约束、原生尺寸和PDF实印均保留。
4. **1.5.15 固定模板一次预制，直接调取。** A3装订/不装订、A2不装订三套实际可编辑DXF和PDF、字段JSON随包提供。出图只调取一张工作副本并填已知字段；不再临时重画图框及标题栏。
5. **明确实测收益与尚存问题。** 上一冻结的1.5.14-r1 在三件九次匹配测试中，较裸模型国标符合多11项、硬错少9项、源充分义务增加4项；较1.5.13已计自检时间均值下降64.84%，但整图总耗时增加7.76%。1.5.15的模板专项另行实测，不能冒称整图速度提高。

1. **Model-led drafting backed by exact geometry:** the model chooses views, sections, dimensions and scales from actual part features. CAD and review check shape, location, depth and real-source evidence instead of enforcing a single view plan.
2. **Mandatory principles + 28 on-demand skills:** detailed cards for half, offset and local sections, auxiliary views, cross-sections, details, dimensions, symbols and special features are read only when applicable. Legitimate alternatives remain possible.
3. **Recoverable drawing information:** fewer but complete dimensions, justified repeated-feature callouts, and no redundant hidden lines where a genuine section expresses the structure. Preserve source geometry, native dimension and printed-PDF evidence.
4. **1.5.15 pre-built fixed templates:** package editable DXF, PDF and field maps for bound/unbound A3 and unbound A2. Retrieve a new working copy and fill established fields; do not redraw the frame or title block.
5. **Measured gains and limitations:** the frozen 1.5.14-r1 added 11 clear standards passes, removed nine hard errors and resolved four additional source obligations versus the bare model across three parts and nine runs. Recorded self-check time fell 64.84% versus 1.5.13, but end-to-end wall time increased 7.76%. The 1.5.15 template-specific checks are separate, not a new end-to-end claim.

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
