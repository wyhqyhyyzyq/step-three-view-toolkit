# STEP / STP 转三视图

将三维机械零件投影为同一张图上的主视、俯视和左视图。用模型几何计算体积，用投影边定位尺寸，交付可编辑 DXF、A3 PDF、PNG 和核查记录。

**v2.1.0 · Windows · Python 3.12 · 第一角投影 · 本地运行**

## 一条命令生成审图稿

在解压目录打开 PowerShell 7。把 STEP/STP 放到 `input` 文件夹，替换下面的文件名。首次使用需安装 64 位 Python 3.12 和 `py` 启动器，脚本会在本目录准备依赖。以后可以离线运行，无需 AI、API 密钥或桌面 CAD。

```powershell
.\三视图.ps1 ".\input\零件.stp"
```

完整仓库默认报价模式，两个 ZIP 各自采用对应模式。需要指定用途时在路径后面加 `quote` 或 `professional`。运行结束后打开打印出的 `sheet.pdf` 和 `review.json`。如果另有 `supplement.pdf`，两页要一起看。有缺项先补核，只有投影时须另做零件标注。所有结果都需要工程师审图。

[30 组回归与公开样件对照](docs/回测与代码审查.md) · [机器可读结果](docs/verification.json) · [版本记录](docs/更新记录.md)


![孔槽板示例。主视图标槽，俯视图标长度与横向孔位，左视图标高度与纵向孔位，A-A 断面标孔径](docs/孔槽板分视图标注.jpg)

同一件孔槽板共 12 项尺寸。带断面时，主视图标槽长、槽宽和槽中心的两项定位。俯视图标总长、板厚、横向孔位和孔距。左视图标总高、纵向孔位和孔距。A-A 断面上只标一次 **4×Ø7.00**。查看[无断面版](docs/孔槽板普通投影.jpg)可对照孔径引线的位置。

## 选择用途

|  | [报价三视图](报价三视图/README.md) | [专业三视图](专业三视图/README.md) |
| --- | --- | --- |
| 适用场景 | 询价、核料、评估加工难度 | 工程审图、设计沟通、加工前核对 |
| 重点 | 端面总长、关键内外径、孔槽、壁厚、净体积、成形中心线 | 定形与定位尺寸、孔系与内腔、剖视与详图、基准和关联证据 |
| 准备资料 | STEP/STP，已有报价表可用来交叉核对 | STEP/STP，已有设计图、版次和技术要求 |
| 独立工具包 | **[下载报价版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/raw/refs/heads/main/downloads/v2.1.0/step-three-view-quote.zip)** | **[下载专业版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/raw/refs/heads/main/downloads/v2.1.0/step-three-view-professional.zip)** |

两个安装包都带有投影引擎和 MCP 服务，解压任意一个即可按对应流程使用。克隆仓库可同时使用两版。首次安装需要下载 Python 依赖。[核对两个压缩包的 SHA-256](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/raw/refs/heads/main/downloads/v2.1.0/step-three-view-SHA256SUMS.txt)

## 先试一件偏心孔样件

如需在使用前独立验证，下面的自测会构造一个偏心孔样件并检查五个 MCP 工具。已运行过启动器时，可直接使用 `.venv-cad-three-view` 中的 Python，跳过新建环境与装包。

```powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r .\mcp\cad-three-view\requirements.txt
& $py .\mcp\cad-three-view\demo_test.py --workspace .\work\demo
```

打开 `work/demo/verification.json`，在 `auto_job` 指向的目录查看自动标注稿，在 `dimension_job` 指向的目录查看手动选边生成的 `sheet.pdf` 和 `sheet.dxf`。再次测试时换一个新目录。

![偏心通孔测试件的第一角投影、六个尺寸与净体积](docs/偏心孔示例.jpg)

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
