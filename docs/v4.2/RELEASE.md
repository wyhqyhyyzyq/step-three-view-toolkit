**模型主导 · Model-led drafting**

V4.2 依赖大模型决定视图、剖切、标注和布局。项目为模型提供国标总则与按需Skill、真实源几何与CAD执行、经确认的制图经验、统一原生排字及独立审图。它增强模型的测量、表达和纠错能力，而不是替代模型的判断。

V4.2 relies on the model to choose views, sections, dimensions and layouts. The toolkit supplies GB/T guidance and on-demand skills, exact CAD geometry, confirmed drafting preferences, native lettering and independent checks. It gives the model evidence and tools to reduce errors rather than replacing its judgement.

## 两组提升 · Two groups of changes

### 本版核心更新（V4.2）

1. 新增可选制图经验库
2. 新增技术要求终审
3. 已批准公差绑定源几何
4. 新增SLDPRT双路径入口
5. 新增统一原生排字策略
6. MCP工具34→38项

### 相比 V4.0 · 功能改进

- 纸面字高字距按角色统一
- 首印前辅助尺寸避让
- 修复重排尺寸值退化
- 加强尺寸轮廓穿墨复核
- 圆心长画交点复核
- 补核过轴孔真实可见后缘
- 孔组通盲深度定位核验
- 沉孔埋头孔及深度符号核验
- 可选同源基准关系核验
- 强化原生尺寸实印复核

### Highlights (V4.2)

1. Opt-in drafting preference library
2. Final review of approved technical requirements
3. Bind supplied tolerances to source geometry
4. Explicit native and offline SLDPRT entry points
5. Unified native lettering policy
6. MCP tools: 34 to 38 verified interfaces

### Compared with V4.0 · Capability improvements

- Consistent printed lettering height and spacing by role
- Dimension layout assistance before first print
- Preserve displayed dimension values during reflow
- Stronger review of dimension and outline ink collisions
- Check actual long-stroke centreline intersections
- Verify the visible rear contours of true axial bores
- Review supported bore-group ends, depths and positions
- Check supported counterbore, countersink and depth symbols
- Optional checks of source-bound reference relationships
- Stronger review of native dimensions against printed ink

沿用 V4.0 的28张按需Skill与三套固定模板，不重复计作新增。以上是功能与审查升级，不代表同件全面精度提升；SLDPRT入口本轮未在Windows/SOLIDWORKS实测。无设计依据不自动选公差。

The 28 on-demand skills and three fixed templates carry over from V4.0. These are capability and review changes, not a universal matched accuracy gain. The SLDPRT entry points were not retested on Windows/SOLIDWORKS. No tolerance is inferred without design authority.

## 采用及引用的国标 · Referenced GB/T standards

### 主要制图规范 · Core drafting references

- GB/T 14689—2008、10609.1—2008：图框与标题栏 / Sheet and title block
- GB/T 14691—1993、14665—2012：字体字高字距 / Lettering and spacing
- GB/T 14692—2008、4458.1—2002：投影与视图 / Projection and views
- GB/T 4458.6—2002、4457.5—2013：剖视与剖面线 / Sections and hatching
- GB/T 4458.4—2003、16675.2—2012：尺寸注法与合注 / Dimensioning and grouped symbols
- GB/T 4459.1—1995、4459.2—2003、4459.4—2003：螺纹、齿轮、弹簧 / Threads, gears and springs

### 辅助规范与按需审查 · Supporting references

- GB/T 4458.5—2003、1182—2018：尺寸与几何公差 / Dimensional and geometrical tolerances
- GB/T 1800.2—2020、1804—2000：配合表值与未注公差 / Fit tables and general tolerances
- GB/T 48124.1—2026：表面结构表示 / Surface texture indication

仅核查适用条款与有证场景，不宣称全部国标认证；公差表值须有适用条件，复杂公差和表面结构仍需人工核验。/ Selected applicable clauses and verified cases only, not standards certification. Tolerance tables need defined design inputs; complex tolerances and surface texture remain subject to qualified review.

## 引用的工具与插件 · Referenced tools and plugins

### 主运行依赖 · Runtime dependencies

- [OCP/OCCT](https://github.com/CadQuery/OCP)：真实几何与剖切 / Exact geometry and sectioning
- [Quiddity](https://github.com/pzfreo/quiddity)、[Draftwright](https://github.com/pzfreo/draftwright)：特征及尺寸候选 / Feature and dimension candidates
- [ezdxf](https://github.com/mozman/ezdxf)、PyMuPDF、Pillow、Shapely：原生图及实印复核 / Native drawings and print verification

### 随包互补插件 · Bundled complements

- rectpack、cad-operations-skill：排版及齿轮只读复核 / Layout and read-only gear checks
- mcpFreeCAD：原生CAD诊断桥 / Guarded native CAD diagnostic bridge
- 两套离线 SLDPRT 转换器 / Two offline SLDPRT converters：solidworks-converters、sldprt2step

### 外部选装 · Optional runtimes

- FreeCAD：限定场景独立剖切复核 / Conditional independent section checks
- python-flint / FLINT：临界数值可选复核 / Optional borderline precision checks

外部FreeCAD需独立安装；FLINT默认关闭。组件沿用原许可及分工，不把28项Skill或38项工具视为第三方插件。/ FreeCAD is installed separately; FLINT is off by default. Component licences and roles remain distinct.

---

## 真实同件原图 · Controlled original drawing comparison

同一公开零件、同等模型与题目，仅展示两张工作站直接生成的原PNG，不作拼图、修图或二次渲染。图样仅供审阅，不作加工依据。/ The same public part, model and brief; these are the two direct original PNG outputs, not retouched or composited. Review drawings only.

**H20 导轨安装支承 · Main Rail Carrier V2**

| 裸模型 · Bare | V4.2 |
|---|---|
| [![裸模型原图](https://raw.githubusercontent.com/wyhqyhyyzyq/step-three-view-toolkit/main/docs/v4.2.0-comparison/H20-bare.png)](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4.2.0-comparison/H20-bare.pdf) | [![V4.2原图](https://raw.githubusercontent.com/wyhqyhyyzyq/step-three-view-toolkit/main/docs/v4.2.0-comparison/H20-v42.png)](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4.2.0-comparison/H20-v42.pdf) |

[裸版可编辑DXF](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4.2.0-comparison/H20-bare.dxf) · [V4.2可编辑DXF](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4.2.0-comparison/H20-v42.dxf) · [原作者、原始STEP及GPL许可 / Source and licence](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4.2.0-comparison/NOTICE.md)（4Pi-SMS consortium，固定上游提交）

## 统一排字专项 · Native lettering improvement

同稿44项尺寸值保持正确，字距指标24→41/43项；两件新图末稿普通数字字距筛查23.60%→91.67%。这是排字专项，不是V4.0整图跑分。严格字体复核仍未通过，尚未证明整图提速。[独立实测](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4.2/README.md) · [T54双语实测摘要](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4.2/T54-evidence.md)。

All 44 matched dimension values stayed correct; 41/43 met the spacing target, up from 24/43. On two new parts the final digit-gap screen rose from 23.60% to 91.67%. This is a typography test, not a V4.0 end-to-end benchmark. Strict lettering checks still failed; overall speedup is unproven.

软件发行不等于制造批准。仅零件加工图，自动预标注、正式装配图及钣金展开不属于本次发行。/ Software release is not manufacturing approval. Individual part drawings only; no automatic pre-dimensioning, formal assembly or flat patterns.

## 附件 · Assets

V4.2独立ZIP：29,487,531 B，466文件，SHA-256 `7e7c7452e625cd6bf48591b230acde0a227d0112ac664dbac3a305a222e6a0b2`。解压按包内双语说明安装；GitHub自动源码包不是安装包。[逐文件校验](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4.2/FILE-SHA256SUMS.txt)。/ Extract the standalone ZIP and follow its bilingual instructions; automatic GitHub source archives are not the installer. Clean installation and 38 tool interfaces were verified.

[历史V4.0发行](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v4.0.0-preview.1) · [V4.1历史预发行](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/main/docs/v4.1/README.md) · [原主页存档](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/c98a6c6c1490cf2b51d4b807d897bea36656adcb/README.md)

**独立专业版 · Professional edition:** [下载V4.2 ZIP / Download V4.2 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v4.2.0/step-three-view-toolkit-v4.2.0-part-machining.zip) · [三版选择 / Choose an edition](https://github.com/wyhqyhyyzyq/step-three-view-toolkit#下载与使用--downloads-and-workflow)
