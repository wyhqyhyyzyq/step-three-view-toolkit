# STEP / STP 转三视图

将三维机械零件投影为同一张图上的主视、俯视和左视图。用模型几何计算体积，用投影边定位尺寸，交付可编辑 DXF、A3 PDF、PNG 和核查记录。

**基线 v2.1.1 · Windows · Python 3.12 · 第一角投影 · 本地运行**

## v2.1.1 → v2.1.1-功能修改2（本地预览，未发布）

v2.1.1 在普通视图保留了大量重复隐藏线，部分孔列只画一个代表性断面。现在两种模式都按真实孔轴剖切，保留剖切面后方可见轮廓，必要时补局部剖视或单独一页。程序逐孔核对两侧孔壁，只省去有依据的重复虚线。

同一块 [密集孔板原图](docs/section-preview/dense-before.png) 的 56 条隐藏线，在 [新图](docs/section-preview/dense.png) 中由两处过轴剖视和一处局部剖视交代，10 项尺寸全部保留。下图是带实体螺旋牙的自建法兰，主图和 [补页](docs/section-preview/thread-supplement.png) 合看可核对 5 个孔。

![外螺纹采用粗细线简画，A—A 通过中心沉孔](docs/section-preview/thread.png)

**审图时**请查 `review.json` 的 `unsectioned_holes`、`coverage_gaps`，复核孔槽连通、螺纹代号、有效长度及尺寸关联。内螺纹、边界不清的牙型和未核实的孔仍需人工处理。[核查方法与限制](docs/section-preview/README.md) · [更新记录](docs/更新记录.md)

以下下载链接仍指向已发布的 v2.1.1。预览代码仅在本地分支。

## 历史记录 · v2.1.1 相比 v2.1.0

**同一块孔槽板从 12 项精简到 8 项。** 省去的是能从对称轴和其他尺寸复算的 4 项定位。两个 `28.00` 分别控制槽长和孔距，仍然都标。

| 变化 | 上一版 v2.1.0 | 当前版 v2.1.1 |
| --- | --- | --- |
| 四个相同倒角 | 散热板左下角分标 `1.27` 和 `45.00°` | 合成 `4×C1.27`，移到右下角。尺寸不同的角另标 |
| 等距孔和同形槽 | 同一孔列逐段标距，部分槽尺寸挤不下 | 孔距写成 `3×22.00(=66.00)`。同形槽合并长宽，各自高度保留 |
| 散热板 D906 | `19.51` 靠近 A-A，四个通孔占用 B-B | `19.51` 移到俯视图。A-A、B-B 分别标沉孔，通孔见 [C-C 补页](docs/v2.1.1/D906-C.png) |
| 同一批 18 件公开模型 | 80 项尺寸没排下，实绘 32 个断面 | 50 项没排下，实绘 34 个断面。16 个单件仍需补核，2 个装配仅出投影 |

**从上次正式发布的 v1.0.0 升级**，现在只需把模型路径交给 `三视图.ps1`，程序会自动选边、布置尺寸并尝试补断面。原来的手动标注工具仍可用。

[新旧图逐项对比](docs/更新记录.md) · [GitHub 发布页](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases) · [报价版下载](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/raw/refs/heads/main/downloads/v2.1.1/step-three-view-quote.zip) · [专业版下载](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/raw/refs/heads/main/downloads/v2.1.1/step-three-view-professional.zip) · [回测范围与限制](docs/回测与代码审查.md)

## 一条命令生成审图稿

在解压目录打开 PowerShell 7。把 STEP/STP 放到 `input` 文件夹，替换下面的文件名。首次使用需安装 64 位 Python 3.12 和 `py` 启动器，脚本会在本目录准备依赖。以后可以离线运行，无需 AI、API 密钥或桌面 CAD。

```powershell
.\三视图.ps1 ".\input\零件.stp"
```

完整仓库默认报价模式，两个 ZIP 各自采用对应模式。需要指定用途时在路径后面加 `quote` 或 `professional`。运行结束后打开打印出的 `sheet.pdf` 和 `review.json`。如果另有 `supplement.pdf`，两页要一起看。有缺项先补核，只有投影时须另做零件标注。所有结果都需要工程师审图。

[36 组回归记录](docs/verification.json) · [发布核对与安装板复现](docs/v2.1.1/发布核对.md)

## 实际出图

**组合沉孔长圆槽安装板** · 136.00 × 76.00 × 16.00 mm · A3 · 1:1

![同一零件的三视图及三个过轴剖视，四个相同倒角只标一次](docs/section-preview/mounting-plate.png)

主图保留 11 个可编辑尺寸。四处等边 45° 倒角写作 **4×C4.00**。三段等距孔标为 **3×36.00(=108.00)**。A—A、C—C 分别通过两排沉孔，B—B 通过两个盲孔和长圆槽。相同孔径和孔深只标一次。下表列出 v2.1.1 的存档样例。

| 查看原尺寸效果图 | 核对内容 |
| --- | --- |
| [三个相同倒角、一个不同](docs/v2.1.1/mixed-corners.png) · [四处圆角](docs/v2.1.1/round.png) · [非 45°](docs/v2.1.1/inclined-corners.png) | 3×C4.00 与 C6.00 分开，四个相同圆角用 4×R5.00，30.00° 保留角度和边长 |
| [孔槽板专业版](docs/v2.1.1/plate.png) · [报价版](docs/v2.1.1/plate-quote.png) | 同一件 94.00 × 46.00 × 7.00 mm 板从 12 项减到 8 项。两处 28.00 分别控制槽长与纵向孔距 |
| [相同双槽](docs/v2.1.1/twin-slots.png) · [FTC10 交叉孔](docs/v2.1.1/FTC10.png) | 槽长、槽宽合并数量。跨视图共用孔位前检查同一投影轴 |
| [D906 散热板主图](docs/v2.1.1/D906.png) · [补充断面](docs/v2.1.1/D906-C.png) | 4×C1.27 与 98.27 分层，19.51 移至俯视图，C-C 补标 4×Ø3.25 |

![NIST D906 上散热板，尺寸按视图和断面分布](docs/v2.1.1/D906.png)

D906 为 [NIST 公开测试件](https://www.nist.gov/ctl/smart-connected-systems-division/smart-connected-manufacturing-systems-group/mbe-pmi-0)。本例另有一张补页，仍有 36 条待核记录，包含非平底孔、未解释的曲面与舍入边界。FTC10 也有未覆盖结构。两例用于检查自动排布和缺项提示。

## 选择用途

|  | [报价三视图](报价三视图/README.md) | [专业三视图](专业三视图/README.md) |
| --- | --- | --- |
| 适用场景 | 询价、核料、评估加工难度 | 工程审图、设计沟通、加工前核对 |
| 重点 | 端面总长、关键内外径、孔槽、壁厚、净体积、成形中心线 | 定形与定位尺寸、孔系与内腔、剖视与详图、基准和关联证据 |
| 准备资料 | STEP/STP，已有报价表可用来交叉核对 | STEP/STP，已有设计图、版次和技术要求 |
| 独立工具包 | **[下载报价版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/raw/refs/heads/main/downloads/v2.1.1/step-three-view-quote.zip)** | **[下载专业版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/raw/refs/heads/main/downloads/v2.1.1/step-three-view-professional.zip)** |

两个安装包都带有投影引擎和 MCP 服务，解压任意一个即可按对应流程使用。克隆仓库可同时使用两版。首次安装需要下载 Python 依赖。[核对两个压缩包的 SHA-256](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/raw/refs/heads/main/downloads/v2.1.1/step-three-view-SHA256SUMS.txt)

## 先试一件偏心孔样件

如需在使用前独立验证，下面的自测会构造一个偏心孔样件并检查五个 MCP 工具。已运行过启动器时，可直接使用 `.venv-cad-three-view` 中的 Python，跳过新建环境与装包。

```powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r .\mcp\cad-three-view\requirements.txt
& $py .\mcp\cad-three-view\demo_test.py --workspace .\work\demo
```

打开 `work/demo/verification.json`，在 `auto_job` 指向的目录查看自动标注稿，在 `dimension_job` 指向的目录查看手动选边生成的 `sheet.pdf` 和 `sheet.dxf`。再次测试时换一个新目录。

![偏心通孔测试件的第一角投影、六个尺寸与净体积](docs/v2.1.1/eccentric.png)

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
