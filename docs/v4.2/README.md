# V4.2｜实测、国标与工具 · Results, standards and tools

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

## 1. 程序排字改变了什么？ · What changed in lettering?

模型仍决定表达内容；首印前，同一个排版入口设置可编辑的 DXF 字体样式、字高和字距。普通尺寸采用 osifont，中文正文采用长仿宋，源剖号与剖名按各自角色设字高。明确锁定的字样保留；若增大字距会造成新的碰线，保留原标注并给出待处理项。数值、尺寸锚点、已经批准的技术值不由字体程序改写。字体需在本机合法提供，不随此更改打包。

The model still chooses what to draw. Before the first print, the layout tool sets editable DXF lettering by role: osifont for ordinary dimensions, FangSong for Chinese body text, and distinct roles for section marks and titles. Explicit overrides are preserved. If expanding the spacing would create a clash, the tool keeps the old setting and flags the item. It does not modify dimension values, anchors or approved technical inputs. Fonts must be provided lawfully on the host.

### 同稿重放 · Identical-draft replay

| 指标 · Metric | 原排字 · Before | 统一排字 · After |
|---|---:|---:|
| 相同43项中达到字距参考线 · Spacing target, same 43 dimensions | 24/43 (55.8%) | 41/43 (95.3%) |
| 两张图的名义尺寸字高 · Nominal dimension height | 3.5 mm | 3.5 mm |
| 数值保持正确 · Correct dimension values | 44/44 | 44/44 |
| 一次排版辅助平均 · Mean layout-helper call | 1.24 s | 1.71 s |

仅比较两份相同原生草稿。对纸面高 3.5 mm 的 B 型普通字母/数字，项目检查相邻墨迹净距是否达到 0.70 mm；这是本次专项指标，不等于字体或全部制图国标认证。第 44 项旧稿缺逐字证据，未混入同分母。新稿完整口径 42/44；两处因新碰线风险保留原样。

Two identical native drafts were replayed. For ordinary Latin letters/digits at nominal 3.5 mm type-B height, the test checks a 0.70 mm ink-gap threshold. It is not certification of lettering or the whole drawing. One old item lacked glyph evidence and was excluded from the matched denominator. On the new prints 42/44 met the threshold; two were left unchanged to avoid new clashes.

### 新件整图 · End-to-end on new parts

同模型、同件同题，每件两种排字流程，最多两次原生出图。以首次读源为零点，下面是两件的算术均值。 / Same model, part and brief in each pair; at most two original drawing outputs per run. All clocks start at first source read; values are means over two parts.

| 阶段 · Milestone | 原流程 · Before | 统一排字 · After | 观察差 · Change |
|---|---:|---:|---:|
| 首次完整出图 · First complete output | 278.27 s | 234.18 s | −44.10 s |
| 最后完整出图 · Final complete output | 484.31 s | 497.35 s | +13.04 s |
| 含审核封存 · Through checks and archive | 555.19 s | 579.98 s | +24.79 s |

### 独立末稿盲审 · Blinded final-output audit

[保管员公开双语实测摘要 · Bilingual evidence summary](T54-evidence.md)

| 指标 · Metric | 原排字 · Before | 统一排字 · After |
|---|---:|---:|
| 末稿普通数字方向墨迹净距 ≥0.70 mm · Final digit-pair spacing at threshold | 21/89 (23.60%) | 88/96 (91.67%) |
| 末稿整组字距达标 · Final text groups meeting spacing target | 10/57 | 58/64 |
| 末稿数字穿墨 · Final numeric groups crossed by ink | 2/57 | 1/65 |
| 首印数字穿墨 · First-print numeric groups crossed by ink | 2/57 | 5/59 |
| 末稿关键符号穿墨 · Final critical symbols crossed by ink | 1/24 | 0/21 |
| 两件末稿综合均分 · Mean final composite score | 69.13 | 72.65 |
| 明确硬错 · Confirmed hard errors | 7 | 6 |

末稿普通数字间距提高 **68.07 个百分点**；两件仅一件综合胜出。名义字高仍为 3.5 mm，B 型笔干净宽 0.3314–0.3431 mm 未证改善，严格 G2-font 两组均 FAIL；另有 29 项待证。此统计是项目具体字距指标，不是全部字体国标通过率。首印数字穿墨增多与末稿减少并存，未消除碰线。不同观察分母反映不同构图和字样，不把这组数字当成同稿逐一变化。

Final digit-pair spacing improved by **68.07 percentage points**; only one of two cases won on the composite score. Nominal height stayed at 3.5 mm. Type-B stem widths (0.3314–0.3431 mm) showed no verified improvement. Both arms failed the strict G2-font gate; 29 items remain unresolved. This is a specific project spacing metric, not a general GB/T compliance rate. First-print crossings increased even as final crossings decreased; crossings are not eliminated. Different layouts and text produce different denominators.

**两种流程均未得到可制造图（各0/2）。** 有的沉孔边由两段半圆组成，来源未被验收器完整证明；有的修订解决了穿字，却把局部尺寸挤入标题栏。修稿同时变化的还有构图和定位，机器负载未严格配对，不能把时间差全部归因于字体。首印快 15.85%，封存慢 4.46%。不要把首印变快写成整张合格图更快。 / **Neither workflow produced a manufacturing-approved drawing (0/2 each).** Two semicircles forming a counterbore rim could remain unproven; one revision fixed an overlap but put a detail dimension into the title block. Geometry, layout and load also varied. First print was 15.85% faster; archive completion was 4.46% slower. The first-print difference is not evidence of faster delivery of accepted drawings.

## 2. 如何理解本次实测？ · Interpreting the tests

本页比较的是加排字前后的V4.2候选：`f9ed59e8` 与 `00b229d9`；并非V4.0对V4.2的同条件整图评分。V4.0与V4.2的差异只列经项目包核对的功能增量。同件裸模型对照仅展示[原图](../v4.2.0-comparison/NOTICE.md)。历史实测的完整记录仍保留于[原发行证据页](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/e52968bb9bcfbb03aa15da240d348b595b5aae5c/docs/v4.2/README.md)。

These tests compare the previous and current V4.2 lettering candidates, not V4.0 vs V4.2 end-to-end performance. The version comparison lists verified functional changes only. The bare-model comparison is a pair of original drawings. The original release evidence remains archived at the pinned commit above. Historical trials used GPT-6.2 Astra Ultra; no model-minimum benchmark has been performed.

## 3. 国标用在何处？ · Where the GB/T references apply

| 参考标准 · Reference | 在包内的用途 · Application |
|---|---|
| [GB/T 14691—1993](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D788A0D3A7E05397BE0A0AB82A)；[GB/T 14665—2012](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=70754D508B84180E47F16754F19E13CE) | 制图字体、字高与CAD排字 · Lettering, paper height, CAD presentation |
| [GB/T 14689—2008](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7787CD3A7E05397BE0A0AB82A)；[GB/T 10609.1—2008](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=0F8577CB9AB82D5819048A87920CABAB) | 固定图框与标题栏 · Fixed sheet formats and title blocks |
| [GB/T 14692—2008](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=1072044E4F129FBC0423C354C2D6FE51)；[GB/T 4458.1—2002](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D79F7BD3A7E05397BE0A0AB82A) | 投影、视图与局部表达 · Projection, views and details |
| [GB/T 4458.6—2002](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=98FC4489987C8309C89CC2816AFFCE9C)；[GB/T 4457.5—2013](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=7E48457ABE06799AEBFB9E7C8651BF63) | 剖视、断面及剖面线 · Sectional views, sections and hatching |
| [GB/T 4458.4—2003](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D7A185D3A7E05397BE0A0AB82A)；[GB/T 16675.2—2012](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=B417261FEA72D7DFA7511F436BCC5344) | 尺寸注法、重复合注 · Dimensioning and simplified callouts |
| [GB/T 4458.5—2003](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=B3D186FBD9E19A097724C5BB61AB2C4C)；[GB/T 1182—2018](https://std.samr.gov.cn/gb/search/gbDetailed?id=7643B2F25130267CE05397BE0A0AAF6A) | 已批准尺寸、形位公差的表示；未覆盖任意复杂框格 · Presentation of approved dimensional and geometrical tolerances, bounded scope |
| [GB/T 1800.2—2020](https://std.samr.gov.cn/gb/search/gbDetailed?id=A47A713B760C14ABE05397BE0A0ABB25)；[GB/T 1804—2000](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D783B2D3A7E05397BE0A0AB82A) | 已指定配合与未注公差等级，需设计依据 · Supplied fit and general-tolerance classes |
| [GB/T 48124.1—2026](https://std.samr.gov.cn/gb/search/gbDetailed?id=5CB12E0EFAE52034E06397BE0A0A34FB) | 表面结构表示，未完整认证新版复杂符号 · Surface texture indication; complex new-edition symbols require review |
| [GB/T 4459.1—1995](https://std.samr.gov.cn/gb/search/gbDetailed?id=71F772D76290D3A7E05397BE0A0AB82A)；[4459.2—2003](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=DB37A333DC65C632DE6538C6DAD74E44)；[4459.4—2003](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=3F9A4EB0A1F6C9E483BAC10087F1B4B8) | 螺纹、齿轮、弹簧专项 · Thread, gear and spring conventions |

只对适用条款和已验证结构做子项核查；有规则不等于所有几何场景已通过。斜剖等选读规则也不等于所有取向都已自动验证。 / Checks apply to specific clauses and verified geometries. Guidance for oblique sections, for example, does not certify every orientation.

## 4. 工具与依赖 · Tools and dependencies

| 组件 · Component | 作用与边界 · Function and limits |
|---|---|
| cadquery-ocp-novtk / OCCT | 源实体、截面、真实尺寸 · Exact source solids, sections and measurements |
| ezdxf；PyMuPDF；Pillow；Shapely | 可编辑 DXF、PDF 矢量回读、像素诊断、轮廓相交 · Editable DXF, PDF readback, pixel and contour checks |
| Quiddity；Draftwright | 源特征／PMI及制图候选；不是签审 · Source-feature/PMI and drafting candidates, not approval |
| rectpack；cad-operations-skill | 关联视图排版候选；齿轮轮廓只读复核 · Layout candidates; read-only gear contour checks |
| mcpFreeCAD；外置 FreeCAD | 限定场景第二剖切核对；需单独安装运行时 · Conditional section cross-check; separate runtime |
| python-flint / FLINT | 默认不启用的临界数值复核 · Optional numerical checks, off by default |
| MCP；Pydantic | 工具通信和输入校验 · Tool protocol and input validation |

`SLDPRT-NOTICES.md` 记载两套离线转换器（blussyya/solidworks-converters、BlinkingSun/sldprt2step，均 Apache-2.0）；SOLIDWORKS 原生后端另需合法安装授权。各组件保留自身许可；外置依赖不等于随包发行。新版未增加字体依赖、CGAL 或 Analysis Situs。

The package’s `SLDPRT-NOTICES.md` records the two bundled offline converter subsets (Apache-2.0). The native SOLIDWORKS backend requires a separately licensed installation. Component licences remain separate; external runtimes are not bundled. This revision adds no font dependency, CGAL or Analysis Situs.

### 发布包 · Release package

`step-three-view-toolkit-v4.2.0-part-machining.zip` · 29,487,531 bytes · 466 files · SHA-256 `7e7c7452e625cd6bf48591b230acde0a227d0112ac664dbac3a305a222e6a0b2`. [逐文件校验 · File manifest](FILE-SHA256SUMS.txt)。已通过干净安装与38个工具入口核对，未作制造放行。 / Clean installation and 38 tool interfaces were verified; not manufacturing release.
