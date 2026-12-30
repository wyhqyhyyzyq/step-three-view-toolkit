# Three-View Drawings from STEP Models

[中英对照 · Bilingual](README.md) · **English**

**v3.0.1 · Windows · Python 3.12**

Generate front, top, and left-side views of STEP/STP solids using first-angle projection. Add sectional views and cross sections as needed. The toolkit outputs editable DXF drawings, A3 PDFs, PNG previews, and a report detailing each geometry check. After setup, it runs offline without AI, an API key, or a desktop CAD application.

## Changes from v3.0.0 to v3.0.1

Version 3.0.0 could omit or duplicate dimensions when measurements included decimals, features overlapped in projection, or holes intersected. Version 3.0.1 checks dimensions against the solid’s faces and reopens each DXF sheet to find crossings and overlaps.

**An engineer still needs to verify hole walls, locating datums, dimension chains, and whether dimensions update when the model changes.**

| Area | v3.0.0 | v3.0.1 |
| --- | --- | --- |
| Bosses, slots, and rectangular pockets | Truncated feature data could prevent a match with the actual edge. | The toolkit uses feature data to find candidates, then measures the solid’s edges and faces. Before grouping overlapping bosses in one callout, it checks each boss’s circular end, position, and the height of its straight section. |
| Intersecting holes | The report could list a hole as unsectioned even when a section showed it. | The toolkit records each cut and verifies the hole walls before removing redundant hidden lines. If the opening width is uncertain, it keeps the lines and the warning. |
| Gears | Projection or dimensioning errors could halt drawing generation for a suspected gear. | If automatic gear recognition fails, the toolkit can revert to standard views and report why. Failures still raise an error when you specify gear parameters. |
| Dimension layout | A `passed` result could still hide line crossings. | The DXF checks identify the sheets and objects involved in leader crossings, linear dimension line crossings, and arrowhead overlaps with dimensions or outlines. Crowded diameter dimensions can move outside concentric circles or onto an enlarged detail sheet. |
| Assistant integration | Finding one item required searching the full output. | With `-Assist`, the toolkit tries to place missing dimensions and add sections, then returns a summary. Look up dimensions by feature ID or request a section for one hole. The MCP server now offers seven tools, up from five. |

## Why the D906 main sheet has one fewer dimension

On the D906 heat sink plate drawing, look at the left-side view in the upper right of the main sheet. In v3.0.0, the extension line for the 6.35 mm dimension crossed the arrowhead of the 4.27 mm vertical dimension. In v3.0.1, the 4.27 mm dimension appears at the lower left of the supplementary sheet, measured directly from the bottom edge to the hole center.

Both versions show 26 dimensions across the two sheets. The number of hidden lines printed on the main sheet fell from 99 to 87. The report flags one remaining arrowhead overlap in each of sections A–A and B–B.

| v3.0.0 | v3.0.1 default mode |
| --- | --- |
| [![D906 main sheet in v3.0.0](docs/v3.0.0/D906.png)](docs/v3.0.0/D906.png) | [![D906 main sheet in v3.0.1](docs/v3.0.1/D906.png)](docs/v3.0.1/D906.png) |
| [![D906 supplementary sheet in v3.0.0](docs/v3.0.0/D906-extra.png)](docs/v3.0.0/D906-extra.png) | [![D906 supplementary sheet in v3.0.1](docs/v3.0.1/D906-extra.png)](docs/v3.0.1/D906-extra.png) |

## Results for 18 public STEP models

All runs used the same 18 STEP files. The totals cover every sheet. The v3.0.1 checker evaluated the DXF files from both versions.

| Metric | v3.0.0 | v3.0.1 default | v3.0.1 with `-Assist` |
| --- | ---: | ---: | ---: |
| Editable dimensions | 444 | 455 | 463 |
| Dimensions identified but not placed | 3 | 2 | 0 |
| Holes verified in sections through their axes | 96 | 97 | 135 |
| Leader crossings, including crossings with extension lines (pairs) | 76 | 28 | 28 |
| Arrowhead overlaps between dimensions (pairs) | 48 | 24 | 24 |
| Outline and arrowhead conflicts (pairs) | 71 | 37 | 37 |

With `-Assist`, 189 holes still needed review. Both v3.0.1 modes produced partially dimensioned drawings for 16 models and views without dimensions for the other two. Extra sheets and checks can increase total processing time.

**Further reading in Chinese**

[Release history](docs/更新记录.md) · [Regression tests and code review](docs/回测与代码审查.md) · [Cylindrical gears and feature dimensions](docs/圆柱齿轮与特征标注.md) · [User guide](docs/使用指南.md)

## Choose a download

| Edition and use case | ZIP | tar.xz (higher compression) |
| --- | --- | --- |
| [Quoting](报价三视图/README.md) · Check net volume, holes, and slots to plan machining operations and estimate costs. | [Quoting ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.1/step-three-view-quote.zip) | [Quoting tar.xz](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.1/step-three-view-quote.tar.xz) |
| [Professional](专业三视图/README.md) · Review design requirements, drawings, and dimension associativity. | [Professional ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.1/step-three-view-professional.zip) | [Professional tar.xz](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.1/step-three-view-professional.tar.xz) |

Both editions use the same geometry engine. The linked edition guides are in Chinese. For each edition, the ZIP and tar.xz archives contain the same files. Choose one archive and verify it against the [SHA-256 checksums](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.1/step-three-view-SHA256SUMS.txt) before extracting it.

The first run requires 64-bit Python 3.12, the `py` launcher, and an internet connection to install dependencies. The command-line tool uses a geometry kernel without VTK by default. Install the Model Context Protocol (MCP) dependencies only if you plan to connect an assistant.

## Generate drawings locally

Open PowerShell 7 in the toolkit root. Create the `input` folder if needed and place a copy of your model there. Replace `零件.stp` with your file name and keep the script name `三视图.ps1` as shown.

```powershell
.\三视图.ps1 ".\input\零件.stp"
```

The full repository defaults to `quote`. Each standalone package defaults to its own edition.

To review the drawing in professional mode and try to add missing dimensions and sections, run the following command.

```powershell
.\三视图.ps1 ".\input\零件.stp" professional -Assist
```

`-Assist` runs locally and gives the assistant a shorter initial summary. Generating and checking extra sheets can take longer.

Open `sheet.pdf` and `review.json` from the current run. Check `draft_state`, `gap_count`, and `next_action`. Use `sheet_count` to make sure you review every sheet, including any listed `supplement.pdf`, `detail.pdf`, and `focus.pdf` files. If `draft_state` is `projection_only`, you still need to add dimensions to the projected views.

## From model geometry to engineering review

[Quiddity](https://github.com/pzfreo/quiddity) identifies features, and [Draftwright](https://github.com/pzfreo/draftwright) proposes dimensions. [Open CASCADE](https://github.com/CadQuery/OCP) computes projections and cuts sections through the solid. [ezdxf](https://github.com/mozman/ezdxf) writes editable dimensions to DXF.

For each run, the toolkit uses the STEP file’s hash to identify the source model. It checks annotations against the projected edges, section planes, and values read back from the drawing. Dimensions without reliable geometric references remain open for review.

**Both editions produce drafts for engineering review.** Check complex cavities, angled holes, tubing with noncircular cross sections, detail views, flat patterns, and links to the 3D model separately. Use only confirmed design specifications for tolerances, materials, surface roughness, and process requirements. The responsible engineer must review the drawings before release.
