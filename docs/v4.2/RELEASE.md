# V4.2.0｜零件加工图专业版 · Professional Part Drawings

**尺寸字、剖号和正文由程序排版，模型负责选图与标注。** 原生 DXF 仍可编辑；不引入自动预标注。两份同稿的 43 项可比尺寸中，达到字距参考线的从 24 项增至 41 项（55.8% → 95.3%）；44 项尺寸值未变。两件新件末稿普通数字间距达标率为 23.60% → 91.67%，末稿数字穿墨为 2/57 → 1/65；首稿反有增加，严格字体审核均未通过。四组均未通过制造放行，本次不宣称全面达标、消除穿线或整图提速。

**Programmatic lettering, model-led view selection and dimensions.** Native DXF remains editable; automatic pre-dimensioning is excluded. On two identical CAD drafts, 24/43 → 41/43 matched dimensions met the spacing target (55.8% → 95.3%). All 44 values stayed correct. On the new final drawings, ordinary-digit spacing rose from 23.60% to 91.67% at the project threshold; digit groups crossed by ink changed from 2/57 to 1/65, although first-print errors rose. The strict lettering gate still failed. No fresh trial passed manufacturing release; neither full compliance, elimination of line crossings nor end-to-end acceleration is claimed.

### 相较离线 V3.0.2 · Changes from offline V3.0.2
- 28项制图技能按需读取 / 28 on-demand drawing skills
- 半剖阶梯剖按结构选用 / Select half or offset sections by structure
- 斜视与局放按真形核验 / Check auxiliary views and details against true shape
- 相同特征合注逐一核对 / Verify each member of a grouped callout
- 源几何与纸面尺寸双重核对 / Check source dimensions and their printed values
- 字高字距在首印前统一 / Apply native lettering before first print

以上为功能变化，未对 V3.0.2 做同条件精度跑分。 / Feature changes; no matched v3.0.2 precision score.

### 相较不用项目 · Compared with the bare model
加排字前的 V4.2 候选，3 件实测 · Prior V4.2 candidate, three parts:
- 明确硬错27→6项 / Confirmed hard errors: 27 → 6
- 纸面完整结构44→102处 / Fully expressed structures: 44 → 102 of 221
- 错绑几何对象6→3处 / Wrong source bindings: 6 → 3
- 数字穿墨5组→1组 / Number groups hit by lines: 5/284 → 1/218
- 综合分73.61→78.76 / Mean score: 73.61 → 78.76

同批 V4.0 得 85.06 分，高于该候选。上述成绩不冒充最终包新成绩。 / V4.0 scored higher (85.06) in that trial. These are not fresh scores for the final build.

### 本次耗时 · Timing
旧排字 → 统一排字，两件均值：首印 **278.27 → 234.18 s**，末印 **484.31 → 497.35 s**，含审查封存 **555.19 → 579.98 s**。首印 −15.85%，封存 +4.46%。末稿综合分 69.13→72.65，两件仅一件胜出；硬错7→6，另29项待证。两组各 0/2 通过正式门；修订内容与负载不同，不能把总差额全部归因于排字。 / Previous → unified lettering on two parts: earlier first print but longer final output and total run. First print −15.85%, through archive +4.46%. Final composite mean: 69.13→72.65; only one of two cases improved. Hard errors: 7→6; 29 unresolved items. The acceptance gate approved 0/2 drawings in either arm; revision scope and load differed.

[国标、插件及适用边界 · Standards, plugins and scope](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/v4.2.0/docs/v4.2/README.md) · [原图对照及来源 · Original drawings and provenance](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/tree/v4.2.0/docs/v4.2.0-comparison) · [轻量／报价版 · Lightweight and quotation packages](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v3.0.2)

**安装 · Install:** 下载专业版 ZIP 并解压，根据包内 README 使用对应平台安装入口。STEP/STP 为实测主路；SLDPRT 保留显式后端，本轮未测 Windows/SLDPRT。 / Extract the professional ZIP and follow its platform-specific installation instructions. STEP/STP was tested. The explicit SLDPRT routes were retained and not retested in this release.

[逐文件 SHA-256 · File manifest](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/blob/v4.2.0/docs/v4.2/FILE-SHA256SUMS.txt)

**发布资产 · Release asset:** [step-three-view-toolkit-v4.2.0-part-machining.zip](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v4.2.0/step-three-view-toolkit-v4.2.0-part-machining.zip) · 29,487,531 B · 466 files · SHA-256 `7e7c7452e625cd6bf48591b230acde0a227d0112ac664dbac3a305a222e6a0b2`.

已通过独立干净安装及38个工具入口检查；这是安装证据，不是对所有图纸能力的认证。 / Independently clean-installed; 38 tool interfaces verified. Installation evidence is not drawing certification.
