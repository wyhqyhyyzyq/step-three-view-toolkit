> 本页保留分支开发时的截图和数据。v3.0.0 已整合此功能，最新实测见[同件回测](../回测与代码审查.md)，本目录的 verification.json 用于复现 V3。

# 过轴剖视、局部剖视与外螺纹简画

本地分支预览 v2.1.1-功能修改2，基线为 v2.1.1 的 `7248f1a`。下列图片均为程序直接导出的审图稿。螺纹样件由测试脚本生成，未用截图估测尺寸。

## 先看图

| 自建样件 | v2.1.1 | 本分支 | 核对项目 |
| --- | --- | --- | --- |
| 三个错位通孔 | [原图](dense-before.png) | [过轴剖视与局部剖视](dense.png) | A—A、B—B 加左视图中的波浪线局部剖视。主图隐藏线 56 → 0，10 项尺寸 |
| 组合沉孔长圆槽安装板 | [原图](mounting-plate-before.png) | [三排剖视](mounting-plate.png) | 8 个沉孔和 2 个盲孔均过轴。主图隐藏线 167 → 0，11 项尺寸 |
| 报价四孔长圆槽板 | [原图](plate-quote-before.png) | [两排剖视](plate-quote.png) | 两排孔共用 4×Ø7.00。主图隐藏线 65 → 4，保留长槽所需轮廓，8 项尺寸 |
| 平底盲孔 | — | [局部剖视](dense-blind.png) | 波浪线绕过孔底，仅在切到的材料内画剖面线 |
| 两孔相交 | — | [两个方向的剖视](cross.png) | 保留通道相交处必要的分段轮廓，孔深还需复核 |
| 实体外螺纹法兰 | — | [主图](thread.png) · [补页](thread-supplement.png) | 真实螺旋切削体，中心沉孔和 4 个安装孔均过轴，主图 11 项，补页 1 项，原件净体积 53316.06 mm³ |
| 旋转后的八孔外螺纹法兰 | — | [主图](bolts-8.png) · [补页](bolts-8-supplement.png) | A—A 至 E—E 分别通过 5 排共 9 个孔，主图 14 项，补页 2 项 |

前三行逐件比对了同一输入文件的 SHA-256，可对照新旧图框中的哈希前缀。隐藏线数量按主图三视图中 DXF 隐藏轮廓实体统计，一条虚线的短划不单独计数。标注数按可编辑 DIMENSION 对象计数。

## 如何审查

- 参照 [GB/T 4458.6—2002《机械制图 图样画法 剖视图和断面图》](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=98FC4489987C8309C89CC2816AFFCE9C) 区分剖视和断面。通过孔轴并显示后方可见结构的图记录为 `section_view`。仅取截交形状的移出断面记为 `removed_section`，无法核实后方轮廓时列入待核。局部剖视记为 `local_section`，只用于位置明确、边界完整且不与邻近结构冲突的情况。逐孔核查是本工具的项目要求。
- 在 `review.json` 对照 `sections`、`local_sections` 和 `supplement.sections`。核对剖切位置、观察方向、代号以及 `bores` 中的孔标识、轴线偏差、实测直径和两侧孔壁句柄。闭合截交区域按内外环填充，回读 DXF 比较剖面面积和边界。中心线不计入隐藏线。
- `hidden_lines.omitted` 按原句柄记录省略依据，包括可见轮廓覆盖、重合虚线、已经剖清的孔槽或已验证的弯管纵剖。省略的线在成图的 `HIDDEN_REF` 层中关闭显示及打印，原投影底图仍保留相应句柄。交叉孔不完整的切线、未剖槽等仍可见。
- 参照 [GB/T 4459.1—1995《机械制图 螺纹及螺纹紧固件表示法》](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=026B5C6659F37FBE052E85E8C4C9D83E) 简画已核实的实体圆柱外螺纹。检查螺旋导程、旋向、牙顶和牙底、两端边界、替代显示实体的闭合性及实际可见母线。轴向剖面线到牙顶，可见端面牙底用细实线画 270°。净体积仍取原 STEP。内螺纹、截断牙型和证据不足的结构保留原投影。螺纹代号、有效长度和公差须按设计资料核对。
- 主图保留同页第一角三视图。编号剖视最多排到 E—E，允许一张补页。主选面每个视图最多尝试 10 排孔，补剖会再按横、竖两个方向尝试候选。无可靠孔壁、斜孔需要辅助视图、轮廓不闭合或空间不足时，按 `unsectioned_holes` 和 `coverage_gaps` 逐项补核。不要用同组中另一个孔的截面代替该孔的验证。

## 本地复测

使用已安装工具包依赖的 Python 3.12，以下命令各用一个不存在的测试目录。

```powershell
python -X utf8 -B mcp/cad-three-view/regression_test.py --workspace work/regression
python -X utf8 -B mcp/cad-three-view/section_test.py --workspace work/sections
python -X utf8 -B mcp/cad-three-view/demo_test.py --workspace work/demo
python -X utf8 -B scripts/public_examples.py --workspace work/public --inputs work/public-input --cases all
```

公开复测使用已按 [v2.1.1 来源清单](../verification.json) 校验的 18 组输入。最后一条命令的 `--inputs` 指向本地样件目录，省略该参数会按清单下载。预览版另外核对 [各件统计与尺寸文件哈希](verification.json)，原版清单保持不变。

| 范围 | 复核结果 |
| --- | --- |
| 原有 36 个用例 | 66 个识别孔均核实过轴，219 项主图尺寸、2 项补页尺寸，未排 0 项。另测识别器超时降级 |
| 新增 10 个用例 | 局部单独成图、密集盲孔、沉孔无尺寸补页、外螺纹及旋转件、普通环槽、六孔和八孔法兰、竖向剖切、剖切失败保留虚线 |
| 18 个公开样件 | 两版逐件比较，旧版已绘的尺寸文本和出现次数均保留。实绘尺寸 322 → 359，带代号剖视或断面 34 → 48，未排尺寸 50 → 19。主图隐藏线 13956 → 6169 |
| 公开样件的限制 | 16 个单件均为 `partial`，2 个装配为 `projection_only`。324 个已识别孔中 99 个通过逐孔核查，225 个待补剖。CTC02 有 85 个孔，竖向剖视核实 2 个，另 83 个待核。未排尺寸分布为 CTC02 15 项、CTC04 1 项、FTC09 3 项 |

自动出图保留 `review_required`、`manual_review_required=true`。请逐件阅读 `warnings`。已检查 DXF 引用与尺寸、渲染文件和图面，AutoCAD 原生界面及尺寸对源 STEP 的动态关联未验证。
