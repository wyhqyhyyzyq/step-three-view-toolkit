# SLDPRT 导入核验 · SLDPRT import checks

**v3.0.2 · Windows · Python 3.12 · Node.js 24.22.1**

共 21 份不同的 SLDPRT 原件，按 SHA-256 去重。12 件通过导入检查，9 件停止出图。按常规模式计，4 件可送审，7 件有缺项，1 件为双实体仅投影。双实体按各自体积列出，重叠情况和装配净体积须单独核实。尺寸数为 0 表示仅投影，横线表示未出图。全部图纸仍须工程师复核。

Of 21 distinct SLDPRT files, 12 passed import checks and 9 were stopped before drafting. Inputs were deduplicated by SHA-256. In standard mode, 4 drafts were ready for review, 7 had gaps and one two-solid part received projections only. For a part with two solids, the volumes are listed separately. Check overlap and net assembly volume independently. A zero dimension count means projections only. A dash means no drawing was issued. All drawings require engineering review.

| 样件 · Sample | SHA-256 前 12 位 · Prefix | 导入 · Import | 各实体体积 · Volume per solid (mm³) | 常规稿 · Draft | 尺寸数 · Dimensions | 备注 · Notes |
| --- | --- | --- | ---: | --- | ---: | --- |
| `C00_cube_10mm` | `ecef0ce6fbcf` | 通过 · Pass | 1000.00 | `ready_for_review` | 3 | — |
| `C04_cube_hole_5mm` | `992519fdcf8c` | 通过 · Pass | 803.65 | `ready_for_review` | 6 | Ø5.00 mm 通孔 · Through hole |
| `C10_cube_shell_1mm` | `5001239cf49c` | 通过 · Pass | 424.00 | `partial` | 3 | — |
| `C15_torus` | `f2981cb684eb` | 拦截 · Stop | — | — | — | 环面仅一路可读 · Only one converter read the torus |
| `CTC01` | `0557f86aefe6` | 拦截 · Stop | — | — | — | 曲线拟合，面积、体积核对未通过 · Fitted curves and inconsistent area and volume |
| `CTC02` | `a6297b96be3f` | 拦截 · Stop | — | — | — | 一路超时，另一路含近似 · One timeout, one approximation |
| `CTC03` | `beb3db719615` | 通过 · Pass | 331392.46 | `partial` | 30 | AP203 体积差 −545.81 mm³ · Volume vs. AP203 −545.81 mm³ |
| `CTC04` | `eebfaa9bda53` | 拦截 · Stop | — | — | — | 源件积分与转换体积不符 · Source and STEP volumes disagree |
| `CTC05` | `f82fa0aad916` | 拦截 · Stop | — | — | — | 曲面近似，另一路超时 · Approximated surfaces and one timeout |
| `cube` | `f31f59f82751` | 通过 · Pass | 1000.00 | `ready_for_review` | 3 | — |
| `extrude_up_to_vertex_high` | `f106470df251` | 通过 · Pass | 1408.00 / 3200.00 | `projection_only` | 0 | 2 个实体 · Two solids |
| `FTC06` | `6612f7bc9b2b` | 通过 · Pass | 3323546.07 | `partial` | 30 | 另核参考件中的独立线框 · Check separate wire geometry in the reference |
| `FTC07` | `87a31ad519dd` | 拦截 · Stop | — | — | — | 净体积相差 955.48 mm³ · Volumes differ by 955.48 mm³ |
| `FTC08` | `9b09ab03fb01` | 通过 · Pass | 503633.02 | `partial` | 39 | AP203 体积差 +40.85 mm³ · Volume vs. AP203 +40.85 mm³ |
| `FTC09` | `17a4ad8ba0a4` | 通过 · Pass | 136445.10 | `partial` | 60 | — |
| `FTC10` | `0db9f445acab` | 拦截 · Stop | — | — | — | 未通过体积和表面积检查 · Volume and area checks failed |
| `FTC11` | `07f8b1f55d6a` | 通过 · Pass | 5129.39 | `partial` | 5 | Ø63.00 / Ø32.00 / 3.00 mm |
| `revolve_90_default` | `9ec6685cc12e` | 通过 · Pass | 2356.19 | `partial` | 3 | — |
| `sketch_ellipse` | `3ebd605801dc` | 拦截 · Stop | — | — | — | 源件积分与转换体积不符 · Source and STEP volumes disagree |
| `solidworks-2026_P01a` | `622f4edb16e0` | 通过 · Pass | 6000.00 | `ready_for_review` | 3 | — |
| `two_configurations` | `1d4160ee9814` | 拦截 · Stop | — | — | — | 配置不唯一 · Multiple configurations |

## 如何理解结果 · Reading the results

先清点配置和实体，再用两套转换器读同一原件。检查实体体积、表面积、孔槽、范围和对齐后的双向差集。体积按两位显示，核查保留了原始精度。报告包含配置及转换的警告。表中列出关键原因，遇到拦截请核对本次 `conversion/report.json`。

The importer checks configurations and solid inventory before reading the same part with two converters. It compares volume, area, holes, slots, extents and differences in both directions after alignment. Displayed volumes are rounded to two decimals. Checks use full precision. See the current `conversion/report.json` for the complete warnings and rejection reasons.

## 复杂件如何处理标注冲突 · Layout checks on complex parts

下表统计 SLDPRT 报告记录的首次排布冲突及移至同一投影视图附页的尺寸。常规和辅助模式最终逐页读取实际 DXF，三件都未再检出引线交叉、尺寸线相交、尺寸间箭头遮挡和轮廓穿箭头。三件仍有缺项，状态均为 `partial`。

The table lists conflicts in the initial SLDPRT layout and the dimensions moved to a supplementary sheet of the same projection. Final DXF readback in both modes found no leader crossings, linear dimension crossings, arrow obstructions between dimensions or contours cutting into arrows on these three parts. Each drawing still has gaps and remains `partial`.

| 零件 · Part | 初排冲突 · Initial conflicts | 移至附页 · Moved to the extra sheet | 实绘尺寸，常规 / 辅助 · Dimensions, standard / assisted |
| --- | --- | --- | ---: |
| CTC03 | 2 处引线交叉，2 处穿廓<br>2 leader crossings, 2 contour conflicts | R6.35 | 30 / 30 |
| FTC08 | 3 处引线交叉，1 处穿廓<br>3 leader crossings, 1 contour conflict | 12×R3.05 | 39 / 39 |
| FTC09 | 2 处引线交叉，1 处箭头遮挡，1 处穿廓<br>2 leader crossings, 1 arrow obstruction, 1 contour conflict | 槽宽 9.53 mm、4×R3.18、2×Ø8.00<br>9.53 mm slot width, 4×R3.18, 2×Ø8.00 | 60 / 61 |

三件在两种模式下共 21 页，保留了 259 项尺寸。逐项核对后，特征、视向、引用边和显示值一致。共消除 14 处引线交叉、2 处箭头遮挡和 8 处轮廓穿箭头。常规模式仍有 40 项（CTC03）、88 项（FTC08）和 45 项（FTC09）待核。这些数字包括需要复核的结构和提示，不等于少标的尺寸数量。

Across both modes, the three parts retained 259 dimensions on 21 sheets. The feature IDs, views, reference edges and displayed values matched. The new layout resolved 14 leader crossings, 2 arrow obstructions and 8 contour conflicts. Standard mode still reports 40 review items for CTC03, 88 for FTC08 and 45 for FTC09. The counts include feature checks and warnings, so they do not directly measure how many dimensions are missing.

## 旧版 STEP 对照 · Regression checks against v3.0.1

专业版对照采用 CTC03、CTC04、FTC06、FTC08、FTC09、FTC11，报价版采用 FTC09、FTC11，每件分别测试常规和辅助模式。用相同 STEP 和相同模式做了 16 组对照。v3.0.1 的 36 页、561 项尺寸在本版变为 38 页、567 项，14 页 PNG 逐字节一致。页数变化包括将 CTC03 的槽宽、孔径及圆角移至同向附图。

Professional used CTC03, CTC04, FTC06, FTC08, FTC09 and FTC11. Quoting used FTC09 and FTC11. Each test ran in standard and assisted modes. Across 16 matched STEP runs, the drawings went from 36 sheets and 561 dimensions in v3.0.1 to 38 sheets and 567 dimensions in this release. PNGs matched byte for byte on 14 sheets. CTC03 now uses an extra sheet for the slot width, a bore diameter and fillet radii in the original views.

**剖视与实体尺寸 · Sections and solid dimensions**

部分型腔补页和齿轮剖视在 v3.0.1 只显示切到的材料。本版投影保留下来的实体，恢复可见孔口和相贯曲线，并重开 DXF 核对。单实体无附加面的 STEP 使用实体边界测量。CTC01 的两项外形由 1170.00 × 650.00 改为 800.00 × 450.00 mm，CTC03 由 550.21 × 419.10 改为 485.44 × 302.96 mm，FTC06 的厚度由 106.68 改为 97.79 mm。请重核依赖旧基准的定位尺寸。

Some pocket and gear sections in v3.0.1 showed only the cut material. This release projects the remaining solid, restores visible edges and intersection curves, and reopens each DXF for verification. For single-solid STEP parts without extra faces, overall measurements now follow the solid. Two spans on CTC01 changed from 1170.00 × 650.00 to 800.00 × 450.00 mm, two on CTC03 changed from 550.21 × 419.10 to 485.44 × 302.96 mm and FTC06 thickness changed from 106.68 to 97.79 mm. Recheck dimensions that used the earlier datums.

### 公开 STEP 样件 · Public STEP fixtures

各项均来自相同的 18 份公开 STEP，统计专业版常规模式下的全部图页。逐项核对尺寸所引用的特征，检查外形、孔槽和剖视。16 件有部分标注，另 2 件为多实体，仅作投影。

Both releases used the same 18 public STEP files in standard Professional mode. Totals include every sheet. We checked dimension references, overall sizes, holes, slots and sections. Sixteen drafts had partial annotations and two multi-solid parts had projections only.

| 核对项 · Metric | v3.0.1 | v3.0.2 |
| --- | ---: | ---: |
| 尺寸项 · Editable dimensions | 455 | 461 |
| 已识别未排入 · Unplaced dimensions | 2 | 2 |
| 已过轴孔 · Bores verified in axial sections | 97 | 99 |
| 引线交叉 · Leader crossings | 28 | 23 |
| 箭头相互遮挡 · Arrow conflicts between dimensions | 24 | 21 |
| 箭头与轮廓冲突 · Arrow and outline conflicts | 37 | 35 |

- CTC03 保留两槽的 2×107.95 和 2×19.05，按实体重算共同的 X 定位 166.52 和两个 Y 定位 59.54、123.04 mm。槽宽必须绑定同一条端弧的两个真实极点，缺少可用引用时报告缺项。<br>CTC03 retained 2×107.95 and 2×19.05. The revised solid datums give a common X location of 166.52 and Y locations of 59.54 and 123.04 mm. A width requires both extrema on one end arc. Missing references are reported.
- FTC06 补页 C–C 的 4×⌴Ø15.88 ↧ 12.70 取自同组另一实测沉孔。STEP 和 SLDPRT 两种输入的常规稿各有 30 项，辅助稿各有 34 项。<br>FTC06 shows 4×⌴Ø15.88 ↧ 12.70 in C–C using a verified member of the same group. Both STEP and SLDPRT produced 30 dimensions in standard mode and 34 with assistance.
- [孔槽板](plate.png) A–A 和 B–B 的 4 个孔共有 8 条孔口边。[D906 主图](../v3.0.1/D906.png) A–A 在左上小孔外侧约 0.45 mm，保留材料剖面线。[第二页 C–C](../v3.0.1/D906-extra.png) 才通过孔轴。<br>The [plate](plate.png) has eight visible rim edges across four bores. On [D906](../v3.0.1/D906.png), A–A passes about 0.45 mm outside the upper-left bore and cuts material. [C–C on sheet 2](../v3.0.1/D906-extra.png) passes through the axis.

[核验基准 · Regression data](verification.json) 包含尺寸、净空和剖视证据。仍须核对未过轴孔、附面用途、干涉标记、尺寸基准和未验证的模型关联。<br>The baseline records dimensions, clearance and section evidence. Review unsectioned holes, separate faces, overlaps, datums and unverified links to source geometry.

## 原件与投影用 STEP 的直接对照 · From the saved part to the STEP used for drafting

本次发版另做了一次抽查。对 12 份通过导入的原件，读取其保存的 XT 实体，逐面核对实际投影所用 STEP 中的几何参数。357 个平面、309 个圆柱面、25 个球面、20 个环面和 8 个圆锥面均能配对。对同类曲面按适用的法向、轴线、位置、半径或锥角核验，按出现次数一一对应。原件明确保存的 1,014 个顶点在各自的 STEP 中都能找到对应位置，距离不超过 0.000001 mm。FTC11 没有显式顶点，该件仅计入面对照。

For this release we also checked the saved XT geometry of the 12 accepted parts against the STEP files used for projection. We paired 357 planes, 309 cylinders, 25 spheres, 20 tori and 8 cones by type and by the applicable normal, axis, position, radius or cone angle, counting repeated surfaces separately. Each of the 1,014 explicit source vertices had a corresponding STEP vertex within 0.000001 mm. FTC11 had no explicit source vertices and contributed only to the surface comparison.

这项核验只覆盖本批零件。曲面参数相符不能证明裁剪边界或拓扑完全相同，STEP 接缝还可能引入额外的顶点。这里的距离用于本次数据比对，不是制造公差。

This check covers the tested files only. Matching surface parameters do not establish identical trim boundaries or topology. STEP seams can add vertices. The distance threshold applies only to this data comparison and sets no manufacturing tolerance.

## 同编号 STEP 与原件的差异 · Independent STEP comparisons

将通过检查的实体与 [NIST 的不同 STEP 文件](https://www.nist.gov/document/nist-pmi-step-files)分开对照。体积差值按未舍入的转换实体体积减去参考实体体积计算。外部文件不能证明是相同配置的原生导出件。

We compared the imported solids with [different NIST STEP files](https://www.nist.gov/document/nist-pmi-step-files). Volume differences are computed before rounding by subtracting the reference volume from the imported volume. These files do not establish that the original configuration was identical.

- **CTC03**　对 AP203 纯几何件为 −545.81 mm³，对 AP242 e2 为 −730.45 mm³。原件与转换 STEP 的 53 个圆柱面半径逐项吻合。原件中有一组 7 个圆柱面，其半径与 AP203 不同，整体体积差的原因仍需用同配置导出件核实。<br>Compared with the geometry-only AP203 and AP242 e2 files, the differences are −545.81 mm³ and −730.45 mm³. All 53 cylinder radii in the saved part match the converted STEP. One group of seven cylindrical faces already differs in radius from AP203 in the source. Confirm the overall discrepancy against a native export of the same configuration.
- **FTC08**　对 AP203 纯几何件为 +40.85 mm³。对 AP242 e2 双向相减均无剩余实体，但实体分面不同，不能认定拓扑一致。<br>The difference from the geometry-only AP203 file is +40.85 mm³. Subtraction against AP242 e2 left no residual solid in either direction. The face counts differ, so the topologies are not identical.
- **FTC06**　参考 STEP 还包含 73 条独立边。含线框的跨度是 106.68 mm，单算实体是 97.79 mm。<br>The reference STEP includes 73 standalone edges. The span is 106.68 mm including wires and 97.79 mm for the solid alone.

[复测步骤与样件来源 · Reproduction steps and sample sources](../../专业三视图/SLDPRT.md) · [库版本和许可 · Converter versions and licenses](../../extras/sldprt/sldprt_vendor/README.md) · [首页 · README](../../README.md)
