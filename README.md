# STEP / STP 转三视图

**简体中文** · [English](README.en.md)

**v3.0.1 · Windows · Python 3.12**　从 STEP 实体生成第一角三视图、剖视与断面，输出可编辑的 DXF、A3 PDF、PNG 和逐项核查记录。安装依赖后可在本地离线出图，无需 AI、API 密钥或桌面 CAD。

## v3.0.1 相比 v3.0.0 改了什么

v3.0.0 遇到小数尺寸、投影重合或交叉孔时，有些特征会漏标或重复标注。v3.0.1 回到实体面核对尺寸，逐页重读 DXF 检查交叉和遮挡。**自动稿仍需工程师核对孔壁、定位基准、尺寸链与模型动态关联。**

| 核对项 | v3.0.0 | v3.0.1 |
| --- | --- | --- |
| 凸台、槽和矩形腔 | 特征数据截断后可能匹配不到真实边 | 用特征数据找候选，再量取实体上的边和面。重合凸台须分别核实端圆、位置和直段高度，满足条件才合标数量 |
| 交叉孔 | 剖面画出了孔，核查记录仍可能写成未剖 | 逐孔记录剖切证据，核对孔壁后才省略重复虚线。相贯出口跨度存疑时保留原线和告警 |
| 齿轮 | 疑似齿轮投影或标注失败时可能中断出图 | 自动识别失败可退回普通三视图并说明原因。指定齿轮参数时仍严格报错 |
| 尺寸排布 | 报告中的 `passed` 无法说明实际是否有交叉 | 回读引线交叉、线性尺寸线交叉、箭头遮挡和轮廓穿箭头，列出图页及对象。密集同心圆可外置直径尺寸，必要时转到放大附页 |
| 助手协作 | 从完整结果中逐项查找 | 可选 `-Assist` 试排、补剖并返回摘要，按特征号查尺寸或单独补剖。MCP 工具从 5 个增至 7 个 |

## 同一件 D906 散热板，为什么主图少了一项

看主图右上方的左视图。原来 6.35 mm 的尺寸界线穿过 4.27 mm 纵向定位的箭头。新版把这项定位移到补页左下角，直接从底边标到孔心。两页仍有 26 项尺寸，主图打印的虚线从 99 条减到 87 条。A—A、B—B 各有一处箭头遮挡，报告已标出。

| v3.0.0 | v3.0.1 默认模式 |
| --- | --- |
| [![v3.0.0 D906 主图](docs/v3.0.0/D906.png)](docs/v3.0.0/D906.png) | [![v3.0.1 D906 主图](docs/v3.0.1/D906.png)](docs/v3.0.1/D906.png) |
| [![v3.0.0 D906 补页](docs/v3.0.0/D906-extra.png)](docs/v3.0.0/D906-extra.png) | [![v3.0.1 D906 补页](docs/v3.0.1/D906-extra.png)](docs/v3.0.1/D906-extra.png) |

## 18 件公开样件实测

沿用同一批 STEP，按全部图页计数。旧版也用新版检查器重新读了 DXF。

| 核对项 | v3.0.0 | v3.0.1 默认 | v3.0.1 辅助 |
| --- | ---: | ---: | ---: |
| 可编辑尺寸 | 444 | 455 | 463 |
| 已识别但没排入的尺寸 | 3 | 2 | 0 |
| 剖视已过轴核实的孔 | 96 | 97 | 135 |
| 引线交叉对数，含尺寸界线 | 76 | 28 | 28 |
| 尺寸间箭头遮挡对数 | 48 | 24 | 24 |
| 轮廓与箭头冲突对数 | 71 | 37 | 37 |

辅助模式仍有 189 个孔需要核查。两种模式均为 16 件部分标注、2 件仅投影。新增附页和图面检查需要时间，整套出图未必更快。

[更新记录及历版对照](docs/更新记录.md) · [回测与代码审查](docs/回测与代码审查.md) · [齿轮与特征](docs/圆柱齿轮与特征标注.md) · [使用指南](docs/使用指南.md)

## 选择下载包

| 用途 | 常规压缩 | 同内容高压缩 |
| --- | --- | --- |
| [报价版](报价三视图/README.md) · 净体积、孔槽和工序判断 | [报价版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.1/step-three-view-quote.zip) | [报价版 tar.xz](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.1/step-three-view-quote.tar.xz) |
| [专业版](专业三视图/README.md) · 设计依据、图样和关联检查 | [专业版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.1/step-three-view-professional.zip) | [专业版 tar.xz](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.1/step-three-view-professional.tar.xz) |

两版共用几何引擎。任选一个压缩包，按 [SHA-256 清单](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.1/step-three-view-SHA256SUMS.txt)核对后解压。首次运行需要 64 位 Python 3.12、`py` 启动器和联网安装依赖。命令行默认使用无 VTK 内核，接入助手时再安装 MCP 依赖。

## 在本地出图

把模型副本放到工具包的 `input` 目录，在工具包根目录打开 PowerShell 7，替换下方文件名。完整仓库默认报价模式，独立包默认使用对应模式。

```powershell
.\三视图.ps1 ".\input\零件.stp"
```

如需按专业版要求审图并尝试补排、补剖，运行下面的命令。`-Assist` 也在本地执行。它能减少助手首次读取的信息，额外图页和图面检查可能增加总耗时。

```powershell
.\三视图.ps1 ".\input\零件.stp" professional -Assist
```

打开本次返回的 `sheet.pdf` 和 `review.json`，查看 `draft_state`、`gap_count` 和 `next_action`。按 `sheet_count` 核对全部图页，连同列出的 `supplement.pdf`、`detail.pdf`、`focus.pdf` 一起审查。`projection_only` 表示只有投影，尚须补标。

## 从底图到审图

[Quiddity](https://github.com/pzfreo/quiddity) 提供特征，[Draftwright](https://github.com/pzfreo/draftwright) 提供候选尺寸。[Open CASCADE](https://github.com/CadQuery/OCP) 处理投影与真实剖切，[ezdxf](https://github.com/mozman/ezdxf) 写入可编辑尺寸。每次按本次 STEP 的哈希、真实投影边、剖切面和回读值检查标注。没有可靠依据的尺寸留待补核。

两版均生成审图稿。复杂内腔、斜孔、非圆截面管路、局部详图、工艺展开及模型动态关联需另核。公差、材料、粗糙度及工艺要求只采用已确认的设计依据。正式放行须由负责工程师复核。
