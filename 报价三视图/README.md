# 报价三视图 · Quoting drawings

**v4.1.0-preview.1 · 版本说明 · Version notes**

## 两组提升 · Two comparisons

### 本版核心更新（V4.1）

1. **按需导入** SLDPRT
2. **轴测入图** 先导出再插入
3. **制图经验** 45→49条
4. **孔槽标注** 区分孔深与沉孔
5. **阶梯剖视** 合并前核对孔道
6. **剖面线距** 按纸面比例复核
7. **实印检查** 核对图符和箭头
8. **原图输出** 取消二次渲染
9. **标注修复** 校验外径和槽位
10. **安装修复** 兼容长路径
11. **倒角核验** 支持圆锥面
12. **穿线检查** 复核箭头与孔口
13. **发布检查** 核对包与文档

### 相比 V4 1.5.15 · QX17 实测

- **深度图符** 0→9处
- **沉孔图符** 0→5处
- **可编辑尺寸** 45→48个
- **直接明确** 46→47项
- **终印用时** 增加18.8秒

### 相比空白组 · QX17 实测

- **孔槽图符** 0→14处
- **可编辑尺寸** 45→48个
- 体积差 0.16→0.00 mm³
- **几何覆盖** 同为55/55
- **终印用时** 增加29秒

### Highlights (V4.1)

1. **SLDPRT input**
2. **Isometric DXF**
3. **45→49 rules**
4. **Hole symbols**
5. **Offset checks**
6. **Hatch spacing**
7. **Print checks**
8. **Direct export**
9. **Anchor fixes**
10. **Path fixes**
11. **Cone checks**
12. **Line checks**
13. **ZIP checks**

### Compared with V4 1.5.15 · QX17

- ↧ symbols 0→9
- ⌴ symbols 0→5
- Dimensions 45→48
- Explicit 46→47
- PDF time +18.8 s

### Compared with the bare model · QX17

- Symbols 0→14
- Dimensions 45→48
- ΔV 0.16→0.00 mm³
- Both cover 55/55
- PDF time +29 s

[V4.1 预览版下载 · Download preview](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v4.1.0-preview.1)

### V4.1 穿线检查范围

`print_clearance` 在单页 PDF 上检查直线是否穿过实心箭头，平行于箭轴的线也要核对与本尺寸的连接。它还将 DXF 中线性和对齐尺寸的直线段与实印线段匹配，检查斜线、相连的折线和深度尺寸界线是否穿过无关圆孔。

按同一套扩展规则复查 QX17，原试验图检出 5 处干扰，首次修图后仍有 2 处界线穿孔，其中 54.00 mm 定位尺寸的界线穿过了 Ø16.00 mm 沉孔。再次调整界线后，复查未检出这两类干扰。四组试验对照表中的穿线数据仍只统计穿箭头的情况。

单件复查结果仅适用于受检图纸。请放大终印图，逐处核对孔中心定位、相切或遮挡的轮廓、曲线、未匹配的线段及其他标注类型。请根据源模型确认每个孔的两端结构、入口方向和剖切壁归属。

本轮在 Windows 上实测了显式离线导入。未测试原生 SLDPRT 后端、其他操作系统或可选的 FreeCAD 运行时。随附的齿轮轮廓测试另需 `pytest`，主运行依赖未包含它。

### V4.1 crossing checks

On a single PDF sheet, `print_clearance` checks straight strokes through filled arrowheads. For strokes parallel to an arrow, it checks attachment to that dimension. It also matches straight segments of linear and aligned DXF dimensions to the print and checks for crossings through unrelated circular openings, including oblique lines, connected segments and depth extensions.

Using the same expanded checks on all three QX17 drawings, we found five crossings in the original trial and two extension lines crossing holes after the first revision. One extension from the 54.00 mm location dimension crossed a Ø16.00 mm counterbore. After a second adjustment, the checks detected neither type of crossing. The four-way comparison still counts arrowhead crossings only.

These results apply only to the sheets checked. Zoom in on the final print to review hole-centre locations, tangent or obscured outlines, curves, unmatched segments and other annotation types. Check each hole's two ends, entry direction and section walls against the source model.

This round tested explicit offline import on Windows. The native SLDPRT backend, other operating systems and the optional FreeCAD runtime remain untested. The included gear contour test requires `pytest` separately from the main runtime dependencies.

> **工程审图预览 · Engineering review only**
>
> 下表记录修复前的四组实测。修复后对同件重新核查，未重新计时。所有图纸均需工程人员复核。
>
> The table records the original four-way trial. The later QX17 verification was untimed. All drawings require engineering review.

同一张 QX17 试验图上，V4.1 印出了 9 处深度符号和 5 处沉孔符号。四组都能确定 55 项几何信息。V4.1 的终印比 V4 慢 18.80 秒，比空白组慢 29.00 秒。改进集中在标注含义和复核流程。

The QX17 sheet shows nine depth symbols and five counterbore symbols. All four drawings conveyed 55 geometric items. The final V4.1 PDF took 18.80 seconds longer than V4 and 29.00 seconds longer than the bare control. The gains are in annotation clarity and verification.

[V4.1 详细介绍与实测 · Full results](../docs/v4.1/README.md)

本次对照未测试报价版。SLDPRT 导入和孔槽图符复核属于 V4.1 单件加工图流程。报价仍使用 STEP/STP。

The quotation edition was outside the comparison. The SLDPRT and hole-notation changes apply to the V4.1 part-drawing workflow. Use STEP/STP for quotations.

---

## V3.0.2 · 原版说明 · Previous edition

**v3.0.2 · Windows · Python 3.12**

## 从 v3.0.1 升级 · Changes since v3.0.1

1. **保持轻量 STEP 流程**：报价版不含 SLDPRT 转换器，全程无需 `Node.js`
2. **补全剖视可见轮廓**：型腔补页与齿轮剖视投影保留实体的孔口边，孔内留白
3. **单实体外形纠偏**：单实体无附加面 `STEP` 自动排除独立点线后再测外形并报告数量

`v3.0.2` 在 `v3.0.1` 基础上的核心改进：

- **外形防偏**：排除外部辅助点线，避免总长/板厚被线框拉大（旧图请复核）
- **剖视完整**：修复漏画孔口可见边，重开 `DXF` 核验无误后交付

---

1. **Lightweight STEP workflow**: Quoting excludes SLDPRT converters and requires no `Node.js`
2. **Complete section edges**: Pocket and gear sections project visible opening rims of the remaining solid with unhatched voids
3. **Solid-only overall sizes**: Single-solid `STEP` files without extra faces exclude stray points and wires and report excluded counts

Core improvements in `v3.0.2` over `v3.0.1`:

- **No wireframe span bias**: Isolated points and wires no longer inflate overall sizes (recheck earlier drawings)
- **Verified sections**: Restored missing opening edges with `DXF` readback

报价版继续从 STEP/STP 生成第一角三视图。本版不包含 SLDPRT 转换器，无需 Node.js。收到原始零件时，先向供图方索取所需配置的 STEP，或使用专业版核验转换。

The Quoting edition continues to produce first-angle views from STEP/STP. It ships without SLDPRT converters and does not require Node.js. If you receive a native part, request the correct STEP configuration or use the Professional edition to check and convert it.

v3.0.1 在部分型腔补页和齿轮剖视中漏画了孔口的可见轮廓。本版按剖切后保留的实体补全轮廓，孔内不画剖面线。单实体 STEP 如果另带独立点线且没有附加面，程序会排除这些点线再测外形，报告中会列出数量。请重核旧图的外形和孔槽定位。

Version 3.0.1 omitted visible edges at some openings in pocket and gear sections. This release projects the remaining solid and keeps cut voids free of hatching. If a STEP file contains one solid, extra points or wires and no additional faces, the toolkit excludes those points and wires from the measurements and reports their counts. Recheck overall sizes and feature locations on previous drawings.

[更新记录 · Release notes](../docs/更新记录.md) · [安装和自测 · Setup and tests](../docs/使用指南.md)

## 在本地出图 · Local workflow

把模型副本放入 `input`，在工具包根目录打开 PowerShell 7。首次运行会检查并安装 Python 依赖。安装后可以离线运行。末尾添加 `-Assist` 可尝试补排尺寸、补做过轴剖视并返回摘要。

Put a copy of the model in `input` and open PowerShell 7 at the toolkit root. The first run checks and installs Python dependencies. After setup, drafting works offline. Append `-Assist` to try additional dimension placements and sections through hole axes and return a summary.

```powershell
.\三视图.ps1 ".\input\part.stp" quote
```

## 报价前核对 · Before estimating

先确认版本、单位、实体数和计量范围。按实际端面和功能基准测量，核对报价表中的单位、内外径及定位。保留原始精度，尺寸和净体积显示两位小数，体积单位为 mm³。主视、俯视与左视同页，内腔、阶梯孔或斜孔按需要增加剖视或真形详图。

Confirm revision, units, body count and scope. Measure from actual end faces and functional datums. Verify units, inside and outside diameters and locations against the estimate. Keep full precision internally and display dimensions and net volume to two decimals, with volume in mm³. Use front, top and left-side views on one sheet, adding sections or true-shape details for cavities, stepped bores or angled holes as needed.

| 零件 · Part | 重点核实 · What to check |
| --- | --- |
| 回转件 · Turned parts | 两端面总长、内外径、台阶、孔深、接口、槽宽<br>Overall length between end faces, diameters, shoulders, depths, interfaces and groove widths |
| 板件 · Plates | 外形、板厚、孔槽数量与定位、缺口、折弯方向、关键半径<br>Outline, thickness, hole and slot counts and positions, notches, bend direction and radii |
| 管件与杆件 · Tubes and rods | 实际端缘跨度、外径、壁厚、各弯曲段和三维中心线长度 `L_c`<br>End-to-end extent, outside diameter, wall thickness, bends and 3D centerline length `L_c` |
| 装配件 · Assemblies | 单件规格、每套用量、镜像差异、实体重叠和净体积<br>Part specifications, quantities per set, mirrored parts, overlapping solids and net volume |

弯管应逐段核对直线、圆弧及过渡段的中心线长度。实际下料还要核实切边、成形变形和工艺补偿。折弯板缺少展开条件时留待确认。未提供材料或密度时只报告几何量，实体相交时单独核对重叠体积。

Check the centerline length of each straight, arc and transition. Cut length also depends on trimming, forming and process allowances. Flag missing sheet-metal development inputs. Report only geometry if material or density is unknown. Account for overlap before totaling assembly volume.

## 输出与复核 · Review the output

按 `review.json` 中的 `sheet_count` 逐页查看主图和补页。回读 DXF 的定义点、基准、方向、数值与显示。放大 PDF 核对引线、短尺寸、纸面比例和体积。列出未剖孔、缺项、原始警告和未验证的原生关联，交工程师复核工序依据。

Check all sheets listed by `sheet_count` in `review.json`. Reopen the DXF to verify definition points, datums, directions, measurements and displayed values. Zoom into the PDF to check leaders, short dimensions, print scale and volume. Report holes without sections, missing dimensions, original warnings and unverified CAD associations for engineering review.

[报价特征清单 · Feature checklist](../.agents/skills/mechanical-quote-essentials/references/quote-coverage.md) · [体积精度 · Volume accuracy](../.agents/skills/gbt-mechanical-dimensioning/references/volume-accuracy.md) · [展开与真长 · Development and true length](../.agents/skills/mechanical-quote-essentials/references/unfolding-and-length.md)

## 给助手的示例 · Example request

> 读取本目录 AGENTS.md，按报价流程处理 input/part.stp。把三视图放在同一页，标出实际总长、影响报价的孔槽、内外径、壁厚、定位与净体积。管件另核对中心线长度。提供可编辑 DXF 和核查记录，列出缺失的工艺依据。
>
> Read AGENTS.md and process input/part.stp for quoting. Keep three views on one sheet and dimension the overall length, relevant holes and slots, diameters, wall thickness and locations. Include net volume and check tube centerline lengths. Provide editable DXF and review reports, listing missing process inputs.