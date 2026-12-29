# STEP / STP 转三视图

将三维机械零件投影为同一张图上的主视、俯视和左视图。用模型几何计算体积，用投影边定位尺寸，交付可编辑 DXF、A3 PDF、PNG 和核查记录。

**v2.1.2 本地候选版 · Windows · Python 3.12 · 第一角投影**

## 从 v2.1.1 到 v2.1.2

**同一块对向沉孔板，原来只合标通孔孔径。现在两个入口各有独立的断面、孔径和深度。** 未核实的台阶、凸台和孔口列入 `review.json`。自动图仍需工程师核对视向、入口方向、尺寸基准和模型关联。

| 同一份 STEP | v2.1.1 | v2.1.2 |
| --- | --- | --- |
| [对向沉孔板](docs/v2.1.2/opposed.png) | 8 项尺寸，通孔合为 `2×Ø6.00`，沉孔缺失 | 11 项尺寸，A-A、B-B 各标 `Ø6.00` 和 `⌴Ø12.00 ↧ 5.00` |
| [六排孔报价稿](docs/v2.1.2/six-rows.png) | 未被四个断面切到的两排孔缺直径 | 保留 Ø11.00、Ø8.00 的整圆引线，仍需补核这两排的轴向结构 |
| [带扁位的法兰](docs/v2.1.2/flange.png) | 外形 80.00 和同心定位 40.00 各标两次 | 一次 Ø80.00，两个 40.00 均可从中心线和外径复算，偏心时保留定位 |
| [英制换算孔](docs/v2.1.2/fractional-bore.png) | 仅标三向外形 | 恢复 Ø8.47 和 25.12、20.65 两向定位 |
| [非等边倒角](docs/v2.1.2/bevel.png) | 只标 4.00 | 同侧标出 4.00 和 29.74° |
| 18 件公开样件 | 50 项尺寸无法排布 | 34 项无法排布。16 个单件需补核，2 个装配只出投影 |

此版本只在本地核验。使用脚本前请更新依赖。两位小数的半值统一进一，`4.125` 显示为 `4.13`，原始测量值保持不变。

[更新记录与同源对照图](docs/更新记录.md) · [本地核验](docs/v2.1.2/本地核验.md) · [报价版 ZIP](downloads/v2.1.2/step-three-view-quote.zip) · [专业版 ZIP](downloads/v2.1.2/step-three-view-professional.zip)

## 一条命令生成审图稿

在解压目录打开 PowerShell 7。把 STEP/STP 放到 `input` 文件夹，替换下面的文件名。首次使用需安装 64 位 Python 3.12 和 `py` 启动器，脚本会在本目录准备依赖。以后可以离线运行，无需 AI、API 密钥或桌面 CAD。

```powershell
.\三视图.ps1 ".\input\零件.stp"
```

完整仓库默认报价模式，两个 ZIP 各自采用对应模式。需要指定用途时在路径后面加 `quote` 或 `professional`。运行结束后打开打印出的 `sheet.pdf` 和 `review.json`。如果另有 `supplement.pdf`，两页要一起看。有缺项先补核，只有投影时须另做零件标注。所有结果都需要工程师审图。

[36 组回归记录](docs/verification.json) · [本地检查与复现](docs/v2.1.2/本地核验.md)

## 实际出图

**组合沉孔长圆槽安装板** · 136.00 × 76.00 × 16.00 mm · A3 · 1:1

![同一零件的三视图及两个过轴断面，四个相同倒角只标一次](docs/v2.1.2/mounting-plate.png)

主图有 11 个可编辑尺寸。四处等边 45° 倒角写作 **4×C4.00**。三段等距孔标为 **3×36.00(=108.00)**。通孔、柱形沉孔和盲孔的规格放在 A-A、B-B。五项定位可从图面中心线与保留尺寸复算。本版复核了保留尺寸、断面和定位算式。

| 查看原尺寸效果图 | 核对内容 |
| --- | --- |
| [三个相同倒角、一个不同](docs/v2.1.2/mixed-corners.png) · [四处圆角](docs/v2.1.2/round.png) · [非 45°](docs/v2.1.2/inclined-corners.png) | 3×C4.00 与 C6.00 分开，四个相同圆角用 4×R5.00，30.00° 保留角度和边长 |
| [孔槽板专业版](docs/v2.1.2/plate.png) · [报价版](docs/v2.1.2/plate-quote.png) | 同一件 94.00 × 46.00 × 7.00 mm 板保留 8 项。两处 28.00 分别控制槽长与纵向孔距 |
| [相同双槽](docs/v2.1.2/twin-slots.png) · [FTC10 交叉孔](docs/v2.1.2/FTC10.png) | 槽长、槽宽合并数量。跨视图共用孔位前检查同一投影轴 |
| [D906 散热板主图](docs/v2.1.2/D906.png) · [补充断面](docs/v2.1.2/D906-C.png) | 主视图四角为 4×C1.27。俯视图另有重合倒角，数量待核。C-C 补标 4×Ø3.25 |

![NIST D906 上散热板，尺寸按视图和断面分布](docs/v2.1.2/D906.png)

D906 为 [NIST 公开测试件](https://www.nist.gov/ctl/smart-connected-systems-division/smart-connected-manufacturing-systems-group/mbe-pmi-0)。本例另有一张补页，仍有 43 条待核记录，包含非平底孔、未解释的曲面与舍入边界。FTC10 也有未覆盖结构。两例用于检查自动排布和缺项提示。

## 选择用途

|  | [报价三视图](报价三视图/README.md) | [专业三视图](专业三视图/README.md) |
| --- | --- | --- |
| 适用场景 | 询价、核料、评估加工难度 | 工程审图、设计沟通、加工前核对 |
| 重点 | 端面总长、关键内外径、孔槽、壁厚、净体积、成形中心线 | 定形与定位尺寸、孔系与内腔、剖视与详图、基准和关联证据 |
| 准备资料 | STEP/STP，已有报价表可用来交叉核对 | STEP/STP，已有设计图、版次和技术要求 |
| 独立工具包 | **[下载报价版 ZIP](downloads/v2.1.2/step-three-view-quote.zip)** | **[下载专业版 ZIP](downloads/v2.1.2/step-three-view-professional.zip)** |

两个安装包都带有投影引擎和 MCP 服务，解压任意一个即可按对应流程使用。克隆仓库可同时使用两版。首次安装需要下载 Python 依赖。[核对两个压缩包的 SHA-256](downloads/v2.1.2/step-three-view-SHA256SUMS.txt)

## 先试一件偏心孔样件

如需在使用前独立验证，下面的自测会构造一个偏心孔样件并检查五个 MCP 工具。已运行过启动器时，可直接使用 `.venv-cad-three-view` 中的 Python，跳过新建环境与装包。

```powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r .\mcp\cad-three-view\requirements.txt
& $py .\mcp\cad-three-view\demo_test.py --workspace .\work\demo
```

打开 `work/demo/verification.json`，在 `auto_job` 指向的目录查看自动标注稿，在 `dimension_job` 指向的目录查看手动选边生成的 `sheet.pdf` 和 `sheet.dxf`。再次测试时换一个新目录。

![偏心通孔测试件的第一角投影、六个尺寸与净体积](docs/v2.1.2/eccentric.png)

测试件尺寸为 30.00 × 20.00 × 10.00 mm，通孔 Ø4.00 mm。孔心距左、下两边分别为 7.00 mm 和 4.00 mm。用偏心孔可以检查左右视向是否颠倒。实测体积为 **5874.34 mm³**，与长方体体积减去通孔体积的结果一致。[查看测试记录](docs/verification.json)

## 换成自己的文件

将模型放到 `input/`。在工作区根目录运行以下命令，生成本版的自动标注稿。单独解压的工具包默认采用对应模式，完整仓库默认采用报价模式。

```powershell
& $py .\mcp\cad-three-view\project.py .\input\part.stp --auto
```

到输出的 `output/auto-…` 目录打开 `sheet.pdf`、`sheet.png` 和 `sheet.dxf`，先查 `review.json` 的 `coverage_gaps`，再按 `dimensions.json` 核对尺寸。补页尺寸的几何证据保存在 `supplement_dimensions.json`。只需三视底图时省略 `--auto`。需要通过助手调用时运行 `& $py .\mcp\cad-three-view\configure.py`，只配置当前项目。

[使用指南](docs/使用指南.md)介绍两种模式、五个 MCP 工具、图纸回读和测试。[技能目录与来源](docs/技能与来源.md)列出配套技能与依赖。

## 从底图到审图

[Quiddity](https://github.com/pzfreo/quiddity) 提供特征，[Draftwright](https://github.com/pzfreo/draftwright) 提供候选尺寸。[Open CASCADE](https://github.com/CadQuery/OCP) 处理投影与真实剖切，[ezdxf](https://github.com/mozman/ezdxf) 写入可编辑尺寸。每次按本次 STEP 的哈希、真实投影边、剖切面和回读值检查标注。没有可靠依据的尺寸留待补核。

两版均生成审图稿。复杂内腔、斜孔、非圆截面管路、局部详图、工艺展开及模型动态关联需另核。公差、材料、粗糙度及工艺要求只采用已确认的设计依据。正式放行须由负责工程师复核。
