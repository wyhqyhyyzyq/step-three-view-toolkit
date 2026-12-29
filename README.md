# STEP / STP 转三视图

**v3.0.0  ·  Windows  ·  Python 3.12**　从 STEP 实体生成第一角三视图、剖视与断面，输出可编辑的 DXF、A3 PDF、PNG 和逐项核查记录。

[报价版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.0/step-three-view-quote.zip)　·　[专业版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.0/step-three-view-professional.zip)　·　[SHA-256](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.0/step-three-view-SHA256SUMS.txt)

## v3.0.0 相比上一正式版 v2.1.1

**[NIST D906 散热板](https://www.nist.gov/document/nist-d2mi-modelszip)的主图从 20 项尺寸增加到 25 项，可见虚线从 337 条减到 99 条。** 两版使用同一份 STEP，主图均为 A3、1:1，净体积均为 22,869.37 mm³。下方是程序直接输出的两张图，点击可放大。

| v2.1.1 · 原主图 | v3.0.0 · 新主图 |
| --- | --- |
| [![v2.1.1 散热板主图](docs/v3.0.0/D906-before.png)](docs/v3.0.0/D906-before.png) | [![v3.0.0 散热板主图](docs/v3.0.0/D906.png)](docs/v3.0.0/D906.png) |

**看左下角俯视图和右上角左视图。** V3 为两个凸台各补出 Ø9.53 和高度 6.35，并在俯视图补出 C1.27。孔位由 60.32 显示为 60.33，实际测量值仍为 60.325 mm。与剖视或现有轮廓重复的 238 条虚线移入不打印的参考层。

| 核对内容 | v2.1.1 | v3.0.0 |
| --- | --- | --- |
| D906 角孔 | [补页](docs/v3.0.0/D906-before-extra.png)只给一个断面 | [补页](docs/v3.0.0/D906-extra.png)分上、下排剖切，4×Ø3.25 只标一次 |
| D906 复核 | 36 条待核记录 | 43 条待核记录。仍须核对台阶、重合倒角数量和凸台高度界线 |
| 对向沉孔 | 两通孔合标，沉孔方向和深度缺失 | 两个断面各标 Ø6.00、沉孔 Ø12.00 和深度 5.00 |
| 常用结构 | 齿形、螺旋线和密集孔群较难辨认 | 支持单件直齿内外齿轮的简化画法、外螺纹简画、均布孔和局部剖视。分度圆须有设计依据 |
| 程序与安装 | 命令行与 MCP 一起安装，带 VTK | 默认无 VTK，MCP 按需安装。独立 ZIP 不带示例图库，运行时仍保留本地出图和回读脚本 |

**18 件公开样件复测**　主图和补页合计实绘尺寸 322 → 444，未排布 50 → 3，主图可见虚线 13,956 → 6,169。待核记录 1,152 → 1,205。16 个单件仍需补核，2 个装配只生成投影。尺寸排下后仍须核对孔壁、引线、基准与关联。

本地候选版 v2.1.2 未单独发布。V3 保留其对向沉孔、真形定位、半值进一和投影修复，进一步整合齿轮、加工特征、剖切与轻量化。若曾试用此候选版，建议新建独立环境，避免两种 OCP 混装。

[逐件结果](docs/回测与代码审查.md)　·　[更新记录](docs/更新记录.md)　·　[齿轮与特征](docs/圆柱齿轮与特征标注.md)　·　[安装指南](docs/使用指南.md)

## 一条命令生成审图稿

在解压目录打开 PowerShell。推荐使用 PowerShell 7。验收时，Windows PowerShell 5.1 也已跑通 v3.0.0 报价版启动脚本。把 STEP/STP 放到 `input` 文件夹，替换下面的文件名。首次使用需安装 64 位 Python 3.12 和 `py` 启动器，脚本会在本目录准备依赖。以后可以离线运行，无需 AI、API 密钥或桌面 CAD。

```powershell
.\三视图.ps1 ".\input\零件.stp"
```

完整仓库默认报价模式，两个 ZIP 各自采用对应模式。需要指定用途时在路径后面加 `quote` 或 `professional`。运行结束后打开打印出的 `sheet.pdf` 和 `review.json`。如果另有 `supplement.pdf`，两页要一起看。有缺项先补核，只有投影时须另做零件标注。所有结果都需要工程师审图。

## 选择用途

[报价版](报价三视图/README.md) 优先核对净体积、孔槽和工序判断需要的尺寸。[专业版](专业三视图/README.md) 增加设计依据、图样与关联的审查要求。两版使用同一几何引擎，完整仓库可切换模式。

## 从底图到审图

[Quiddity](https://github.com/pzfreo/quiddity) 提供特征，[Draftwright](https://github.com/pzfreo/draftwright) 提供候选尺寸。[Open CASCADE](https://github.com/CadQuery/OCP) 处理投影与真实剖切，[ezdxf](https://github.com/mozman/ezdxf) 写入可编辑尺寸。每次按本次 STEP 的哈希、真实投影边、剖切面和回读值检查标注。没有可靠依据的尺寸留待补核。

两版均生成审图稿。复杂内腔、斜孔、非圆截面管路、局部详图、工艺展开及模型动态关联需另核。公差、材料、粗糙度及工艺要求只采用已确认的设计依据。正式放行须由负责工程师复核。
