# V4.2 统一原生排字：双盲配对实测 / Unified native typography: blinded paired evaluation

本次仅评两件新公开作者CAD、同一模型、题目和CAD基础；两个冻结程序分别为 f9ed59…（旧可读性优先）与 00b229…（新统一排字），每件首末真实原印各保留。不是裸模型或V4.0基线，不混停止的预标注实验。
Two newly held-out public authored mechanical components, same model, brief and CAD core; frozen f9ed59… readability baseline vs 00b229… unified native typography. First and last actual original prints retained. This experiment is neither the bare/V4.0 comparison nor the stopped auto-preannotation experiment.

## 结果摘要 / Results

- B型普通邻数字方向净距下限达标明显改善。 / The observed B-style directional ordinary-pair minimum-gap screen improved.
- 末稿数字实际穿线由2组减少至1组。 / Actual numeric line-ink contact in terminal prints fell from two groups to one.
- 首图平均更快；最终整图时间未缩短。 / Average first print was earlier; the final end-to-end workflow was not faster.
- 字型/字高和笔宽均另检；严格字体及全部制造放行仍不成立。 / Font identity, nominal height and pen width were assessed separately; strict typography and manufacturing admission are not established.

| 原始终图统计 / Terminal actual prints | 旧 / Previous f9 | 新 / Unified style 00b |
|---|---:|---:|
| H20 普通邻数字方向净距≥0.70 mm / H20 numeric adjacent directional minimum-gap pairs | 18/60 | 54/57 |
| H21 同项 / same for H21 | 3/29 | 34/39 |
| 合并该单项 / combined screen only | 21/89 = 23.60% | 88/96 = 91.67% |
| 全组普通邻数字均≥0.70 / numeric groups with all applicable gaps at least 0.70 | 10/57 = 17.54% | 58/64 = 90.63% |
| 实际数字被线/箭穿墨 / actual numeric line/arrow ink contacts | 2/57 | 1/65 |
| 关键语义符号穿墨 / key-symbol actual ink contacts | 1/24 | 0/21 |
| 实际原生尺寸字名义3.5 mm / native dimension nominal height pass | 54/54 | 64/64 |
| 独立完整G2-font硬项通过 / strict G2-font passes | 0/2 | 0/2 |
| 原冻结质量加权均分 Q / frozen weighted overall quality | 69.13 | 72.65 |
| 独立硬错/待证 / hard errors / pending | 7 / 29 | 6 / 29 |
| 最终独立硬门/生产正式批准 / full independent gate & manufacturing approval | 0/2 | 0/2 |

H20末普通组新34组中32达下限，另一个混排中文90°不纳入普通B型组，不补假通过。H21末26/30。字间距≥0.70是GB/T 14691-1993 B型名义h3.5、d=.35、a=.70的**下限式单项观察**，而不是每笔宽与规范间距联合完全合规。普通数字实笔干约.3314–.3431 mm，两版本相近；实际B型字距等值联合均未全部成立。中文仿宋原生映射与可读性有证，精确全组间距不全证。
One H20 mixed-role Chinese note containing 90° was excluded from the ordinary B-style group (not an assumed pass). The ≥0.70 mm threshold is a lower-bound observation for the applicable GB/T 14691-1993 B-style 3.5 mm nominal typography, not complete GB compliance. Actual straight stems approx. 0.3314–0.3431 mm in both versions; no independent net improvement in stem width. Chinese font identity/legibility is evidenced, but complete exact spacing remains unverified.

## 实际整图与时钟 / Drawing and time evidence

| 零件 / Part | 旧首/末Q / previous first-last Q | 新首/末Q / unified first-last Q |
|---|---:|---:|
| H20 | 69.52 / 58.18 | 58.06 / 67.29 |
| H21 | 73.42 / 80.08 | 64.19 / 78.01 |

末图P/V/G/E均值旧58.44/83.33/77.50/65.00，新58.49/100/66.67/80.00。新H20真实两处原生剖面避免旧末图的真几何差，但仍有漏标/符号/中心线规范问题；新H21末图题签顶线实穿2.00数字。两个版本全部终端机器拒，研究试用而非已达制造放行。
Terminal P/V/G/E means: baseline 58.44/83.33/77.50/65.00; unified 58.49/100/66.67/80.00. Unified H20 avoids the baseline terminal section geometry discrepancy, but dimensional/symbol/axis-standard deficiencies remain. Unified H21 still has real 2.00 numeric ink contact with the title-block boundary. Every software terminal gate rejected; research output, not manufacturing-approved.

| 实际均值秒 / observed mean seconds | 旧 / Previous | 新 / Unified |
|---|---:|---:|
| 首份真实完整原图 / first complete print | 278.274 | 234.178 |
| 末份真实完整原图 / last complete print | 484.311 | 497.350 |
| 封存 / end-to-seal | 555.189 | 579.975 |
| 首末图修订间隔 / first-last revision interval | 206.038 | 263.172 |
| 实际样式布局RPC累计 / actual combined style-layout RPC sum | 3.321 | 8.006 |

两件并行模型/资源负载与等待未充分分离。首印观察时间快约15.85%，末完整反慢13.04秒，封存反慢24.79秒。累计布局工具调用含排字，模型综合分析与返工不是纯字体。不可推断普遍或因果提速；两个独立自主构图之间也不证明纯字体替换的几何不变性。
Independent model/provider/resource latency was not isolated. Observed first-print mean was about 15.85% shorter, while last-print and seal times were about 13.04 s and 24.79 s longer. Combined style-layout calls and mixed revision work are not isolated font time. No causal speedup or isolated same-layout invariance is claimed.

来源 / Source: 4Pi-SMS consortium CAD-files, fixed commit 7f1fbb618037502a6aa6b5e9ba2922f3e03fb45e, GPL-3.0. 原作者STEP保持原字节，并保留署名与许可证；发行附带的是真实测试图，不是已审批制造文件。 Attribution and applicable license/source obligations apply to redistributed comparison drawings.
