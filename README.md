# 三视图工具包 · Three-View Drawing Toolkit

**V4.2｜零件加工图专业版 · Professional Part Drawings**

V4.2 把尺寸字和剖视标识的排版交给程序，模型仍负责选视图、剖切和标注。两件旧图用同一份 CAD 原稿重排，43 项可前后核对的尺寸中，字距到达项目参考线的由 **24 项增至 41 项**；44 项尺寸值均保持正确。两件新件的首印平均快 44 秒，但到封存反而多 25 秒。新件末稿的普通数字字距达标率由 23.60% 升至 91.67%，但严格字体审查仍未通过。**改善的是字距一致性，尚未证实整图提速。**

V4.2 sets native dimension lettering and section labels programmatically. The model still chooses views, sections and dimensions. On two unchanged CAD drafts, **41 of 43** comparable dimensions met the spacing target, up from **24 of 43**; all 44 dimension values stayed correct. On two fresh parts the first print arrived 44 s earlier on average, but the complete run took 25 s longer. On the final fresh-part drawings, ordinary digit spacing rose from 23.60% to 91.67% at the project threshold; the strict lettering gate still failed. This is a spacing improvement, not a proven end-to-end speedup.

[下载 V4.2 · Get V4.2](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v4.2.0) · [实测与边界 · Tests and limitations](docs/v4.2/README.md) · [V4.1 历史预发行 · V4.1 historical preview](docs/v4.1/README.md) · [原主页完整存档 · Prior homepage](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/c98a6c6c1490cf2b51d4b807d897bea36656adcb/README.md)

## 相较离线 V3.0.2 · Changes from offline V3.0.2

| 新版能力 | What changes |
|---|---|
| 模型按结构选择视图 | The model chooses views from the part geometry. |
| 28项制图技能按需读取 | Load the relevant drawing skills instead of all 28. |
| 按孔轴核对剖视后缘 | Check the retained back edges of axial bore sections. |
| 阶梯剖合并前核对孔道 | Check bore passages before combining offset sections. |
| 斜视与局放按真形核验 | Check true shapes in auxiliary and detail views. |
| 重复标注逐一核对成员 | Verify which features each grouped callout covers. |
| 定位尺寸核对真实起点 | Check location dimensions against their source anchors. |
| 统一字高并复核实印字距 | Set native text height and check spacing on the print. |
| 经确认的偏好按需复用 | Recall confirmed drafting preferences within their scope. |

[发行包逐文件校验 · Release file hashes](docs/v4.2/FILE-SHA256SUMS.txt)

V3.0.2 已有剖视、齿轮和尺寸回读。上表是**选图与审查方式**的变化，不是新增了所有画法，也不是与 V3.0.2 的精度跑分。 / V3.0.2 already supported sections, gears and dimension readback. These are workflow changes, not a matched accuracy benchmark.

## 相较不用项目 · Compared with the bare model

同模型、同零件、同题目、同通用 CAD；裸模型不加载项目包。下列数据来自**加排字前**的 V4.2 候选 `f9ed59e8`，3 个复杂零件，不是最终包的新得分。 / Same model, parts, brief and generic CAD; the bare arm had no project installed. These are results from **the preceding V4.2 candidate** on three complex parts, not fresh scores for the final package.

| 裸模型 → 候选 | Observed difference |
|---|---|
| 明确硬错27→6项 | Confirmed hard errors: 27 → 6. |
| 纸面完整结构44→102处 | Fully expressed structures: 44 → 102 of 221. |
| 错绑几何对象6→3处 | Wrong source bindings: 6 → 3. |
| 数字穿墨5组→1组 | Number groups hit by lines: 5/284 → 1/218. |
| 综合分73.61→78.76 | Mean composite score: 73.61 → 78.76. |

同次 V4.0 得 **85.06** 分，纸面完整结构 **196/221**，两项均高于该候选。更早的另一批五件为裸版 **86.09**、V4.0 **90.02**、当时候选 **92.00**。不能从不同批次得出“新版全面领先”。 / V4.0 scored **85.06** and fully expressed **196/221** structures in that same three-part trial, outperforming this candidate on both metrics. In an earlier five-part study the means were **86.09 / 90.02 / 92.00** for bare / V4.0 / the then-current candidate. Neither trial proves universal superiority.

## 同件原图 · Original drawings of the same part

同一个导轨安装支承，两张均为对应工作站直接导出的末稿，**未经修图或二次渲染**。点击图片看原 PDF。图样用于比较，不作加工依据。 / Same rail carrier and brief; both images are direct final outputs, with no retouching or secondary rendering. Click each image for its original PDF. Review examples only.

**裸模型 · Bare model**  
[![裸模型原图 / Bare-model original](docs/v4.2.0-comparison/H20-bare.png)](docs/v4.2.0-comparison/H20-bare.pdf)

**V4.2 · With V4.2**  
[![V4.2 原图 / V4.2 original](docs/v4.2.0-comparison/H20-v42.png)](docs/v4.2.0-comparison/H20-v42.pdf)

[裸版可编辑 DXF · Bare DXF](docs/v4.2.0-comparison/H20-bare.dxf) · [V4.2 可编辑 DXF · V4.2 DXF](docs/v4.2.0-comparison/H20-v42.dxf) · [上游设计及许可 · Source & licence](docs/v4.2.0-comparison/NOTICE.md)

## 下载哪个包？ · Which package?

| 用途 · Use case | 独立下载 · Download |
|---|---|
| 专业零件加工图：模型规划、真实几何、原生 DXF 与实印审核 · Professional part drawings | [V4.2 ZIP（28.12 MiB）](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v4.2.0/step-three-view-toolkit-v4.2.0-part-machining.zip) |
| 小模型或离线部署：保留原版，不随 V4.2 更新 · Lightweight or offline use; original unchanged | [V3.0.2 轻量版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-professional.zip) |
| 报价用三视图、选定尺寸及几何量 · Quotation drawings and geometry data | [V3.0.2 报价版 ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-quote.zip) |

**使用边界 · Scope.** STEP/STP 单件为实测主路。保留显式选择的 SLDPRT 转换入口，本轮未重测 Windows、SOLIDWORKS 或 SLDPRT。经验库默认关闭；经用户确认后才按授权范围复用。公差、材料、粗糙度与处理要求须有设计依据；不凭外形发明公差。不含自动预标注试验；不宣称正式装配图或钣金展开能力。软件发布不等于制造放行，出图仍须工程签审。

STEP/STP single-part drawings were tested. The explicit SLDPRT conversion routes remain available but Windows, SOLIDWORKS and SLDPRT were not retested here. Personal preferences are opt-in and require confirmation; tolerances and process requirements need design authority. Automatic pre-dimensioning is not included. This is not an assembly- or sheet-metal-flat-pattern release. Generated drawings require engineering review before manufacture.
