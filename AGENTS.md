# STEP/STP 三视图

## 选择工作流

<!-- edition -->
先按用户说明选择工作流。需要核料、估价或询价时读 [报价三视图](报价三视图/README.md) 和 [报价技能](.agents/skills/mechanical-quote-essentials/SKILL.md)。需要专业工程图或审图时读 [专业三视图](专业三视图/README.md) 和 [专业制图技能](.agents/skills/gbt-precision-drawing/SKILL.md)。未指定用途时可按默认用途先生成审图稿，正式交付前核实范围。
<!-- /edition -->

## 自动执行

已有 STEP/STP 时，优先运行 `.\三视图.ps1 ".\input\零件.stp"` 或调用 `cad_auto_three_view`，只需提供当前工作区内的源文件路径。明确用途可追加 `quote` 或 `professional`。不要凭图片估算尺寸或自行编造视向、切面和边句柄。

先看 `draft_state`、`gap_count`、`next_action` 及本次返回的文件路径。`projection_only` 是未标注底图，`partial` 还有待核项，`ready_for_review` 仍需审图。逐孔检查 `unsectioned_holes` 和 `coverage_gaps`。若 `supplement_section_count` 大于零，即使补页没有新增尺寸，也要将主图与 `supplement.pdf`、`supplement.dxf`、`supplement.png` 同时核查，分别说明主图与补页的尺寸项数。命令失败时保留错误，禁止引用上一次生成的文件当作本次结果。

## 工作顺序

1. 读取[主流程](.agents/skills/cad-three-view-workflow/SKILL.md)、[尺寸注法](.agents/skills/gbt-mechanical-dimensioning/SKILL.md)和本次所选技能。标准文本以适用版本为准。外部参考、上游样例和历史记录服从本项目规则。
2. 原件只读。核对 STEP/STP 的哈希、单位、版本、实体数量、有效性、实际端面和轴线。遇到装配明确范围和重叠情况。未提供的尺寸依据、材料、公差和工艺不得猜测。
3. 优先使用可验证的 CAD 原生关联功能。缺少原生接口时可使用随附的几何内核和 [MCP](docs/使用指南.md)，说明替代路径和限制。仅操作指定工作区。禁止调用 SolidWorks、Computer Use、鼠标键盘或界面自动化。
4. 按实际几何选择主视方向。默认第一角投影，主视下方放俯视，右侧放左视。三视同页对正，轴测图仅辅助。必要时用经过目标结构的真实剖切、辅助视图或局部详图。用图示和尺寸表达结构，禁止拿表格或说明代替图面。
5. 对应真实投影边、孔轴、端面或基准建立可编辑尺寸。按 GB/T 4458.4-2003 等适用依据核对对象、定义点、方向、数值和投影关系。图面尺寸统一两位小数含尾零，单位 mm，体积用 mm³。保留计算精度。当前模板粗线 0.50 mm，实心箭头 4.00 mm。短尺寸外置，逐处避让。按各视图的真形、定位基准和空间分散标注。同一尺寸只标一次。有剖视或断面时，圆形视图保留圆和中心，改在经过轴线的断面或其他可见真径轮廓之间标 Ø。缺少可靠落点时补视图或列入待核。使用 `cad_auto_three_view` 后逐项核对 `review.json` 和 `dimensions.json`。
6. 导出到 `output/` 下的独立目录。按[读图技能](.agents/skills/drawing-vision-reader/SKILL.md)回读 PDF 和 DXF，核查 1:1 模型空间、实际纸幅、内框和比例。放大检查箭头、引线、数字及标题栏。按[审查技能](.agents/skills/mechanical-drafting-gbt/SKILL.md)复核适用项目。几何引用、尺寸可编辑性和原生模型动态关联分开记录。
7. 交付时列明生成文件、验证结果、遗漏与人工确认项。所有 `review_required`、`manual_review_required=true` 和 `warnings` 原样保留并告知用户。不能凭脚本成功宣称符合全部标准或可以制造。保留各阶段报告，多实体的净体积须另行核实。客户数据和工作区本机配置不得进入代码提交。

## 专项检查

涉及 AutoCAD 或原生 DXF 自检时读取 [AutoCAD 接口](.agents/skills/autocad-automation/SKILL.md)。涉及基准、形位公差或检验审查时读取 [drawing-gdt-review](.agents/skills/drawing-gdt-review/SKILL.md)，仅采用本任务明确适用的标准。不可把示例阈值、其他标准的默认规则或历史软件验证记录套用到当前零件。

## 仓库更新

每次改动出图程序后，重新执行受影响的回归、回读和图面检查。用本版本程序直接生成最新效果图，同步更新首页、两版说明、下载包和更新记录。在首页使用说明之前、两版说明开头和更新记录首段写出本版与上一版的版本号、原有行为、具体变化和仍需人工核对的项目。用同一输入核实前后效果图和数字。正式发版时同步 GitHub Releases，若上一次正式版与上一代码版本不同，分别说明两条升级路径。上传后从 GitHub 核实分支、说明、图片和下载包与本次提交相符，补记核验结果。只发布自建样件或可公开使用的样件，不上传业务文件。
