# 专业三视图

### v2.1.1 → v2.1.1-功能修改2（本地预览，未发布）

旧版安装板用两个断面表达孔组，普通视图保留 167 条隐藏线。新版增加第三处过轴剖视，10 个孔逐一核实，主图保留 11 项尺寸，重复隐藏线全部省去。[原图](../docs/section-preview/mounting-plate-before.png) · [新图](../docs/section-preview/mounting-plate.png) · [局部剖视](../docs/section-preview/dense.png)

还需人工核对交叉通道、未剖孔、螺纹设计依据和模型关联。[核查记录](../docs/section-preview/README.md) 列出自动处理的边界。下方下载链接仍为 v2.1.1。

用于工程审图、技术沟通和加工前的图样核对。先核实模型、版本和设计依据，再用三视图、必要的剖视与详图交代结构。专业版同时检查尺寸来源、关联状态和打印后的可读性。

[下载专业版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/raw/refs/heads/main/downloads/v2.1.1/step-three-view-professional.zip) · [更新记录](../docs/更新记录.md) · [安装和自测](../docs/使用指南.md) · [专业制图技能](../.agents/skills/gbt-precision-drawing/SKILL.md)

### 历史记录 · v2.1.0 → v2.1.1

- **孔槽板从 12 项减到 8 项。** 主视图 4 → 2，俯视图 4 → 3，左视图 3 → 2。A-A 断面仍只标一次 `4×Ø7.00`。
- **D906 散热板从 2 个断面增至 3 个。** 原来分开的 `1.27` 和 `45.00°` 合成 `4×C1.27`。两档沉孔各标在对应断面，四个通孔改在 [C-C 补页](../docs/v2.1.1/D906-C.png) 表达。

[上一版出图](../docs/v2.1.0/plate.png) · [本版出图](../docs/v2.1.1/plate.png) · [完整对比与待核项](../docs/更新记录.md)

### 运行方式

在工具包根目录用 PowerShell 7 运行 `.\三视图.ps1 ".\input\part.stp" professional`。首次自动安装本地依赖，运行环境见[使用指南](../docs/使用指南.md)。对可识别的通孔也尝试补过轴断面。孔径从两侧真实孔壁标一次，圆形视图保留中心和必要定位。外形、孔距和槽尺寸分视图放置。[查看孔槽板样例](../docs/v2.1.1/plate.png)

输入模型路径即可自动生成审图稿。见[回测与代码审查](../docs/回测与代码审查.md)了解已验证范围和待核项目。

![组合沉孔长圆槽安装板](../docs/section-preview/mounting-plate.png)

安装板用 11 项尺寸表达外形、孔槽、位置和四角。四个相同等边倒角只标一次 4×C4.00。断面集中表达孔径和深度，跨视图复算过程保存在 `dimensions.json`。另见 [D906 主图](../docs/v2.1.1/D906.png)与[补充断面](../docs/v2.1.1/D906-C.png)，两张须合看。

## 可以直接发给助手

> 读取本目录 AGENTS.md，按专业三视图流程处理 input/part.step。用第一角投影，先检查主视方向、基准、孔槽与内腔。按真实几何补齐定形和定位尺寸，必要时增加剖视、辅助视图或局部详图。只采用已有依据的公差与技术要求。提供 PDF、PNG、可编辑 DXF 和逐项核查记录，注明原生关联验证结果和待确认项。

## 先准备依据

至少提供 STEP/STP。已有原图、修订记录、基准、图幅、材料或技术要求时，一起提供并注明优先顺序。遇到版本冲突或遮挡，保留两种来源和影响范围。模型无法说明设计公差、材料牌号、热处理或粗糙度时，不自行指定。

## 审图顺序

| 阶段 | 检查要点 | 记录 |
| --- | --- | --- |
| 选视向 | 保持三视对正，功能面和关键孔槽便于辨认。斜面需真形时另选辅助视图 | 观察方向、坐标变换和实际比例 |
| 表达内部结构 | 阶梯孔、交叉孔、内腔或密集虚线用真实剖切解决。标明剖切位置、方向和代号，只在切到材料处填充 | 剖切平面、被切实体、孔口至各级终点 |
| 核对特征 | 区分内外缘、孔轴、槽端圆心、槽中心和理论交点。检查数量、定位、深度、角度及必要倒角 | 被测对象、视图、基准、定义点与单位 |
| 补充技术要求 | 对照正式图和明确的适用标准，核对公差带、基准顺序及配合 | 来源文件、版次、视图和依据 |
| 导出与复核 | 重开 DXF 检查尺寸，渲染 PDF 检查比例、图框和引线。小尺寸外置，数字不得压线 | 原生关联、打印结果、未解决事项 |

查看[特征与尺寸覆盖](../.agents/skills/gbt-precision-drawing/references/feature-dimension-coverage.md)、[视图方案](../.agents/skills/gbt-precision-drawing/references/view-plan-checks.md)、[剖视与辅助视图](../.agents/skills/gbt-precision-drawing/references/native-supplementary-views.md)和[关联检查](../.agents/skills/gbt-precision-drawing/references/native-association-check.md)。

## 何时仍需复核

自动模式按实体生成过轴剖视及局部剖视。只有截面闭合、后方轮廓无法核实时，保留移出断面并提示补核。查看 `unsectioned_holes` 和 `coverage_gaps`，非空时逐项处理。局部详图、完整标题栏和模型动态关联仍需在相应 CAD 环境中补做并验证。制造放行由负责工程师确认。
