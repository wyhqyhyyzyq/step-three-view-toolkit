# STEP / STP 转三视图

将三维机械零件投影为同一张图上的主视、俯视和左视图。用模型几何计算体积，用投影边定位尺寸，交付可编辑 DXF、A3 PDF、PNG 和核查记录。

**Windows · Python 3.12 · 第一角投影 · 本地 MCP**

## 选择用途

|  | [报价三视图](报价三视图/README.md) | [专业三视图](专业三视图/README.md) |
| --- | --- | --- |
| 适用场景 | 询价、核料、评估加工难度 | 工程审图、设计沟通、加工前核对 |
| 重点 | 端面总长、关键内外径、孔槽、壁厚、净体积、成形中心线 | 定形与定位尺寸、孔系与内腔、剖视与详图、基准和关联证据 |
| 准备资料 | STEP/STP，已有报价表可用来交叉核对 | STEP/STP，已有设计图、版次和技术要求 |
| 独立工具包 | **[下载报价版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/latest/download/step-three-view-quote.zip)** | **[下载专业版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/latest/download/step-three-view-professional.zip)** |

两个安装包都带有投影引擎和 MCP 服务，解压任意一个即可按对应流程使用。克隆仓库可同时使用两版。第一次安装需要下载 Python 依赖。

## 先试一件偏心孔样件

从解压目录或仓库根目录打开 PowerShell 7。下面的自测自行构造一个样件，无需提供生产图纸，也无需启动桌面 CAD。

```powershell
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r .\mcp\cad-three-view\requirements.txt
& $py .\mcp\cad-three-view\demo_test.py --workspace .\work\demo
```

打开 `work/demo/verification.json`，在 `dimension_job` 指向的目录查看 `sheet.pdf` 和 `sheet.dxf`。再次测试时换一个新目录。

![偏心通孔测试件的第一角投影、六个尺寸与净体积](docs/偏心孔示例.jpg)

测试件尺寸为 30.00 × 20.00 × 10.00 mm，通孔 Ø4.00 mm。孔心距左、下两边分别为 7.00 mm 和 4.00 mm。用偏心孔可以检查左右视向是否颠倒。实测体积为 **5874.34 mm³**，与长方体体积减去通孔体积的结果一致。[查看测试记录](docs/verification.json)

## 换成自己的文件

将模型放到工作区的 `input/` 文件夹。以下命令生成带有体积和图框的三视底图。需要助手协作时再运行第二条命令，它只配置当前项目。

```powershell
& $py .\mcp\cad-three-view\project.py .\input\part.stp
& $py .\mcp\cad-three-view\configure.py
```

[使用指南](docs/使用指南.md)介绍视向选择、四个 MCP 工具、标注方法、文件回读和常见问题。[技能目录与来源](docs/技能与来源.md)列出项目工作流和可选组件。

## 从底图到审图

投影引擎用 [Open CASCADE 的 Python 绑定](https://github.com/CadQuery/OCP)计算可见与隐藏轮廓，用 [ezdxf](https://github.com/mozman/ezdxf)写入毫米几何和尺寸对象，随后渲染并检查 PDF。水平、垂直及整圆直径尺寸需要明确选择投影边。每项尺寸可以追溯到所属视图、实体句柄、定义点和回读值。

两版共用同一套引擎，区别在尺寸取舍、补充视图和验收要求。复杂剖切、管件展开和原生动态关联需要单独完成并核验。样件展示的是工具自测结果。正式图样须由工程人员复核，不能据此直接放行生产。
