# 机械零件三视图

## 选择工作流

<!-- edition -->
先按用户说明选择工作流。需要核料、估价或询价时读 [报价三视图](报价三视图/README.md) 和 [报价技能](.agents/skills/mechanical-quote-essentials/SKILL.md)。需要专业工程图或审图时读 [专业三视图](专业三视图/README.md) 和 [专业制图技能](.agents/skills/gbt-precision-drawing/SKILL.md)。未指定用途时可按默认用途先生成审图稿，正式交付前核实范围。

在源码树使用 SLDPRT 时，只走[专业版自动导入](专业三视图/SLDPRT.md)。传入原件并显式指定 professional，核对本次返回的原件和 STEP 哈希、配置、转换报告、图面复核结果与警告。报价用途请提供 STEP/STP。
<!-- /edition -->

## 剖视与测量复核

完整剖视须核对真实剖切区域和保留实体的可见轮廓。通孔检查孔口，盲孔检查孔底，相贯孔检查交线。仅被剖到的材料填剖面线。不要跨越空腔补直线，也不要用移出断面替代缺少后方投影的剖视。独立点线、附面、多实体的处理分别看 warnings。对照各特征的来源、定位、尺寸和落点，不能只核对标注总数。

## 自动出图

先读[主流程](.agents/skills/cad-three-view-workflow/SKILL.md)、[尺寸注法](.agents/skills/gbt-mechanical-dimensioning/SKILL.md)及所选技能。标准按适用版本核对，示例、历史记录和外部建议服从本项目规则。

优先用 `cad_auto_three_view(source, assist=true)` 或 `.\三视图.ps1 ".\input\零件.stp" -Assist`。程序选向、排布并尝试补剖。去掉辅助选项为常规模式。见[命令与 MCP](docs/使用指南.md)。

1. 只在指定工作区处理只读原件。核实哈希、版本、单位、实体数、有效性、端面和轴线。装配另核范围、重叠和净体积。禁止猜测材料、尺寸、公差和工艺。禁用 SolidWorks、Computer Use 及鼠标键盘或界面自动化。
2. 第一角三视同页对正，俯视在下，左视在右。轴测仅辅助。必要时补真实剖切、辅助视图或详图。禁止以表格或说明代替图面。优先 CAD 原生关联，缺少接口时用随附几何内核并说明限制。
3. 按 GB/T 4458.4-2003 等在真实边、轴或基准上建可编辑尺寸，核实定义点、方向、数值、投影。按真形和空白分散标注，每项一次。过轴剖面有真径时在两壁间标 Ø，圆视图保留轮廓和中心。保留内部精度，mm 和 mm³ 显示两位含尾零。粗线 0.50 mm，实心箭头 4.00 mm。短尺寸外置避让。
4. 查看 `draft_state`、`gap_count`、`next_action`。`projection_only` 仅投影，`partial` 有缺项，`ready_for_review` 仍须审图。用 `cad_review_features` 按分类和特征核实尺寸、交叉、箭头和孔壁。未剖孔可用 `cad_hole_section` 补图。缺依据或落点时保留待核。
5. 在本次 `output/` 目录逐页核对 `review.json` 和尺寸记录，含零尺寸补页。按[读图技能](.agents/skills/drawing-vision-reader/SKILL.md)回读 DXF、PDF，放大核对 PNG、箭头、引线、数字、标题栏、内框、纸幅、比例和 1:1 几何。按[审查技能](.agents/skills/mechanical-drafting-gbt/SKILL.md)逐项复核。
6. 分别报告几何引用、可编辑性和模型动态关联。保留各阶段报告，列明文件、验证、遗漏和人工确认项，原样转告 `review_required`、`manual_review_required=true` 和 `warnings`。失败须报错，禁止沿用旧结果或凭运行成功宣称可制造。禁止提交客户数据和本机配置。

## 专项检查

涉及 AutoCAD 或原生 DXF 自检时读取 [AutoCAD 接口](.agents/skills/autocad-automation/SKILL.md)。涉及基准、形位公差或检验审查时读取 [drawing-gdt-review](.agents/skills/drawing-gdt-review/SKILL.md)，仅采用本任务明确适用的标准。不可把示例阈值、其他标准的默认规则或历史软件验证记录套用到当前零件。

## 仓库更新

每次改动出图程序后，重新执行受影响的回归、回读和图面检查。用本版本程序直接生成最新效果图，同步更新首页、两版说明、下载包和更新记录。
- **更新要点先列后展开（一目了然版式）**：GitHub Release、`README.md` / `README.en.md`、两版 `README.md` 和 `docs/更新记录.md` 本版开头，必须先用单行编号短句（`1. **短标题**：一句话说明`、`2. **短标题**：…`）列出核心更新，紧接“`` `新版本` 在 `旧版本` 基础上的核心改进：``”短项目符号量化清单（中英分块排版、不混行写长段，行内代码标出版本/格式/关键数字），再在下方分节详细展开原行为、具体变化和仍需人工核对的项目。
- **中英双语与中英双注释**：对外公开材料（GitHub About、Release、`README.md`、`README.en.md`、两版 `README.md`、`docs/更新记录.md` 当版节、及本版新增或被英文首页直链的专题说明文档）必须同步维护中英双语对照，事实、版本与限制保持一致，命令、路径与标识符沿用原文；对外公开仓库中本轮新增或修改的关键模块头部、核心函数/类及关键逻辑说明，采用简洁中英双语注释（中英双注释）。
- 用同一输入核实前后效果图和数字。正式发版时同步 GitHub Releases，若上一次正式版与上一代码版本不同，分别说明两条升级路径。上传后从 GitHub 核实分支、说明、图片和下载包与本次提交相符，补记核验结果。只发布自建样件或可公开使用的样件，不上传业务文件。
