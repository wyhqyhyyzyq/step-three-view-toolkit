# Three-View Drawing Toolkit

[Bilingual edition](README.md) · **English**

**v4.1.0-preview.1 · Professional Part Drawings Preview**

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

[Download V4.1 preview](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v4.1.0-preview.1)

> Earlier four-way trial. A separate, untimed recheck follows. Engineering review required.

The QX17 sheet shows nine depth symbols and five counterbore symbols. All four drawings conveyed 55 geometric items. The final V4.1 PDF took 18.80 seconds longer than V4 and 29.00 seconds longer than the bare control. The gains are in annotation clarity and verification.

## QX17 drawing comparison

|Metric | V4 1.5.15 | V4.1 before | V4.1 after | Control |
|---|---:|---:|---:|---:|
|Explicit / inferred | 46 / 9 | 47 / 8 | 47 / 8 | 48 / 7 |
|Items covered | 55/55 | 55/55 | 55/55 | 55/55 |
|Editable dimensions | 45 | 45 | 48 | 45 |
|Depth / counterbore symbols | 0 / 0 | 0 / 0 | 9 / 5 | 0 / 0 |
|Base / section views | 1 / 4 | 1 / 5 | 3 / 4 | 3 / 4 |
|Hidden outlines | 0 | 0 | 0 | 0 |
|Hatch stroke (mm) | 0.25 | 0.25 | 0.25 | 0.18 |
|Hatch pitch (mm) | 3.75 | 2.54 | 3.65 | 2.69 |
|Arrowhead crossings | 0 | 3 | 2 | 0 |
|Volume (mm³) | 817092.38 | 817092.38 | 817092.38 | 817092.22 |
|First PDF (s) | 356.7 | 407.8 | 381.5 | 363.4 |
|Final PDF (s) | 820.2 | 854.6 | 839.0 | 810.0 |
|Including self-checks (s) | 998.7 | 1023.1 | 1030.8 | 894.4 |

### V4.1 crossing checks

On a single PDF sheet, `print_clearance` checks straight strokes through filled arrowheads. For strokes parallel to an arrow, it checks attachment to that dimension. It also matches straight segments of linear and aligned DXF dimensions to the print and checks for crossings through unrelated circular openings, including oblique lines, connected segments and depth extensions.

Using the same expanded checks on all three QX17 drawings, we found five crossings in the original trial and two extension lines crossing holes after the first revision. One extension from the 54.00 mm location dimension crossed a Ø16.00 mm counterbore. After a second adjustment, the checks detected neither type of crossing. The four-way comparison still counts arrowhead crossings only.

These results apply only to the sheets checked. Zoom in on the final print to review hole-centre locations, tangent or obscured outlines, curves, unmatched segments and other annotation types. Check each hole's two ends, entry direction and section walls against the source model.

This round tested explicit offline import on Windows. The native SLDPRT backend, other operating systems and the optional FreeCAD runtime remain untested. The included gear contour test requires `pytest` separately from the main runtime dependencies.

## What changed in V4.1

### From a part to a drawing

V4.1 builds on V4’s single-part workflow. STEP and STP files go straight to the geometry engine. Only an identified SLDPRT part activates the dedicated importer. It checks the configuration, units, solid scope and exported geometry. The native route requires Windows and a licensed installation of SOLIDWORKS. The explicitly selected offline route covers supported single-configuration parts. A failed check stops that route without switching backends.

V4 already supported sections and dimension checks. The new `pro_insert_axonometric` tool exports a separate isometric DXF from the same solid, reads it back and places it in the lower-right corner clear of the frame, title block, views and dimensions. The QX17 inset uses a 1:2 scale, with 81 entities checked against the export. All four runs included an isometric view as requested. V4.1 brings the export, placement and verification into the toolkit.

### What the operator sees

Section C-C shows two Ø6.00 mm blind holes with separate depths of ↧12.00 and ↧18.00. The top view gives the slot width of 12.00 mm between its walls and the overall length of 48.00 mm. Section A-A shows the depth of ↧8.00 mm. An intersecting passage has no separate bottom, so its cylindrical wall length is never treated as a blind depth.

The first QX17 DXF contained all 14 symbols. Only ten could be fully verified in the first PDF. After repositioning dimensions and printing again from the DXF, all nine depth symbols and five counterbore symbols were verified in the PDF. The workflow retains the native DXF, its direct PDF and PNG outputs and the independent isometric DXF. Corrections happen in the drawing process before reprinting.

### How the rules guide view selection

The 45 existing rules remain in place. Four new entries cover hole and slot symbols, hatching, offset-section selection and direct output. The workflow reads the relevant entries before selecting views and checks them against the actual solid.

Before combining sections, the workflow checks depths, positions, rear edges and connected passages. The proposed offset on QX17 crossed a rear blind hole and cut through the transverse passage. Four separate sections were retained. Separate geometry tests accepted one two-plane and one three-plane through-hole example. They rejected missing holes, double counting, noncoplanar groups and turns without a solid corridor.

Hatching is checked at print scale. QX17 uses a 45° angle, a 0.25 mm stroke and approximately 3.65 mm perpendicular spacing. The spacing is a design choice for this specific layout. Other fixes address false rejections of outside diameters in axial sections, shared slot datum vertices and mixed-text widths, plus Windows long paths and font-probe encoding.

### Compared with V4 and the bare model

V4.1 keeps front, top and left views on the same A2 sheet. The front bore’s 30.00 mm axis height is directly dimensioned. V4 requires the reader to relate it to the horizontal section. Compared with the bare model, V4.1 supplies the same 14 additional symbols and matches the higher-precision volume calculation. The bare model expressed one more geometric item directly.

All four drawings convey the same 55 items either directly or by unique inference. Three extra editable dimensions do not increase the number of geometric items covered. The final V4.1 PDF took 18.80 seconds longer than V4 and 29.00 seconds longer than the bare control.

### Test scope

The same model received an identical prompt and QX17 STEP file in four separate sessions. Each produced one A2 sheet at a main scale of 1:1. The bare control had general-purpose Python libraries with no project skills, drawing package or templates. The first three sessions ran concurrently. The control was timed separately afterward. One reviewer examined the anonymized originals before checking 55 geometric items. Symbols, line weights, volume and time were assessed separately. This was a single run per configuration on one part.

“Before” denotes the original V4.1 recovery package. “After” denotes the tested V4.1 candidate with 49 rules, before the separate fixes below. The V4 baseline was the public 1.5.15 preview. The table excludes results for other parts from the previous release.

The bare control displayed a volume 0.16 mm³ below the reference. The default integration settings reproduced this difference on the same STEP file. Tighter integration settings converged to 817092.38 mm³.

SLDPRT was excluded from the four-way comparison. In an earlier, separate set of 21 import tests, nine parts passed geometry checks through the native route, twelve through the offline route and eight through both. These checks covered import geometry. The current candidate did not repeat all 21 complete drawings. Configuration and feature intent still need review on both routes.

### Limitations of the original trial

All 14 symbols were verified in the final V4.1 PDF. Full-sheet admission still failed because the validator applied a planar chamfer check to the conical chamfer on the boss. Feature-group and compound-symbol evidence and some line-weight checks were still pending at that point. In section A-A two extension lines cross arrowheads at 4×Ø5.00. In B-B the front counterbore depth extension line crosses the front-left mounting hole. Neither V4 nor the control showed straight lines crossing dimension arrowheads. None of the drawings was approved for production. Regeneration in external CAD, dynamic STEP associations and physical printing remain unverified.

### Separate verification after the fixes

A fresh QX17 drawing retained three basic views, four sections, 48 editable dimensions and 14 depth or counterbore symbols. The chamfer check uses circular rims, axial height, change in radius and projected anchors. Recesses and blind holes require evidence of an actual mouth, annular shoulder or floor.

The expanded checks found two strokes through arrowheads and three dimension extensions through unrelated holes in the original V4.1 trial. After adjusting the starts and breaks of native extension lines, a recheck of all 95 dimension arrows and the linear and aligned dimensions found none of these five crossings. The other three groups were not rescored for hole crossings. The arrowhead row in the table retains its original definition.

The validator rejected the original 15 deliberately incorrect cases. It also compares opening directions, closed floors and coaxial steps on bore segments with the same diameter and span. It accepted three equivalent groups and rejected six dissimilar groups. It detected the defects in all six clearance fixtures, including a stroke parallel to the arrow axis and a jogged extension. Separate preview package checks cover file lists, checksums and documentation links.

This untimed check retains the original four-way results. The drawing was admitted for independent review. Slot location, the tangent boundary in C-C, Chinese caption typography and reconstruction from the drawing still require review before any manufacturing decision.

[V4.1 guide and checks](docs/v4.1/README.md) · [V4 1.5.15](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v4.0.0-preview.1) · [V3.0.2](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/tag/v3.0.2)

---

## Previous offline release

**v3.0.2 · Windows · Python 3.12**

Generate first-angle front, top and left-side views from STEP/STP solids, with sections or details where needed. Outputs include editable DXF, A3 PDF, PNG previews and review reports. The Professional edition also accepts supported SLDPRT parts. After setup, the toolkit runs offline without AI, an API key or desktop CAD software.

## Changes since v3.0.1

### Highlights (`v3.0.2`)

1. **Offline SLDPRT import**: Professional reads supported single-configuration `.SLDPRT` parts directly without SolidWorks
2. **Conflict split to same-view sheet**: Colliding SLDPRT dimensions move to a same-view extra sheet with DXF readback; unresolved conflicts block delivery
3. **Complete section rim edges**: Pocket and gear sections now project visible opening edges and true intersection curves of the remaining solid
4. **Solid-only overall measurements**: Single-solid `STEP` files without extra faces exclude stray points and wires before measuring
5. **Complete bilingual docs**: `SLDPRT.md`, User Guide, Release notes, and both edition guides now match in Chinese and English

Core improvements in `v3.0.2` over `v3.0.1`:

- **Dual-converter cross-check**: Two local converters verify solids, volume, area, and holes/slots (`12` of `21` public parts passed, `9` safely stopped)
- **Zero-conflict SLDPRT layout**: `CTC03` / `FTC08` / `FTC09` retained `259` dimensions and resolved `24` layout conflicts
- **Public STEP gains**: Across 18 `STEP` fixtures, dimensions rose `455 → 461`, axial bores `97 → 99`, and leader crossings fell `28 → 23` pairs
- **Cancellation & hash guards**: `MCP` cancellation/timeouts clean temporary drafts; review checks enforce source, report, and `STEP` SHA-256 hashes
- **Solid-only span fixes**: `CTC01` `1170.00×650.00 → 800.00×450.00`, `CTC03` `550.21×419.10 → 485.44×302.96`, `FTC06` `106.68 → 97.79` mm

---

**With v3.0.1, you needed a STEP export before drafting from a `.SLDPRT` part.** The Professional edition now reads the original part with two converters and checks its configuration, solid count, volume, holes, slots and geometry. After the checks pass, it saves the intermediate STEP and runs the existing drawing workflow. No SolidWorks installation is required.

| Input | v3.0.1 | v3.0.2 |
| --- | --- | --- |
| STEP / STP | Both editions | Both editions keep the existing workflow. Node.js is not required. |
| SLDPRT | Export STEP first | Professional automatic drawings only. Node.js is required. |
| Ambiguous or multi-configuration SLDPRT | STEP required | Stops with a reason. Supply a STEP export of the intended configuration. |

After conversion, verify the revision, critical measurements and drawing layout. The importer does not accept SLDASM or SLDDRW files, write SLDPRT files or reconstruct sketch constraints and feature history.

### When dimensions compete for space

When an imported SLDPRT drawing has a leader or arrow conflict, the toolkit can move eligible diameter, radius or slot dimensions to a supplementary sheet of the same view. It rechecks the source edges, measurements and attachment points, then reads back each DXF. If a detected conflict remains, it saves a conflict report and withholds that drawing.

For FTC09, moving the 9.53 mm slot width, 4×R3.18 and 2×Ø8.00 to a separate sheet of the same view resolved all four detected conflicts. The standard and assisted drawings retained 60 and 61 dimensions respectively. The standard drawing remains `partial` with 45 review items.

### What closes a hole in section

On the [slotted plate](docs/v3.0.2/plate.png), sections A–A and B–B each pass through a row of holes. Both ends have visible edges and each opening stays clear. Version 3.0.1 already handled this plate, but some pocket and gear sections showed only the cut material. Version 3.0.2 also projects visible edges of the remaining solid. Intersecting bores retain their true intersection curves. A failed projection or DXF check cannot pass as a complete section view.

In the [D906 main view](docs/v3.0.1/D906.png), A–A misses the upper-left bore wall by about 0.45 mm and cuts solid material. [C–C on the second sheet](docs/v3.0.1/D906-extra.png) goes through the bore axis and shows the opening without hatching. Both images matched v3.0.1 in this test. Two arrowhead overlaps on the main sheet still require review.

### Overall sizes and datums

Some STEP files include wire geometry or isolated points outside the part. For a single solid without extra faces, both editions now use the solid for measurements, projections and datums and report the excluded geometry. **Recheck overall sizes and hole and slot locations on older drawings made from such files.** The table shows only the affected dimensions in mm.

| Part | v3.0.1 Including extra geometry | v3.0.2 Solid |
| --- | ---: | ---: |
| CTC01 | 1170.00 × 650.00 | 800.00 × 450.00 |
| CTC03 | 550.21 × 419.10 | 485.44 × 302.96 |
| FTC06 | 106.68 | 97.79 |

On the same 18 public STEP files, Professional in standard mode retained the existing annotations and added six dimensions (455 → 461). Sections passed through the axes of 99 bores, up from 97. Leader crossings fell from 28 pairs to 23. Two dimensions still could not be placed. The affected drawings need review.

## One part, two inputs

The drawings use [NIST sample FTC11](https://www.nist.gov/ctl/smart-connected-systems-division/smart-connected-manufacturing-systems-group/mbe-pmi-0). On the left, v3.0.1 reads the reference STEP. On the right, v3.0.2 Professional reads the SLDPRT part directly. Both drawings show an outside diameter of 63.00 mm, a 32.00 mm bore and a thickness of 3.00 mm. Both volumes round to 5129.39 mm³.

| v3.0.1 · STEP | v3.0.2 · SLDPRT |
| --- | --- |
| [![FTC11 STEP reference](docs/v3.0.2/FTC11-step.png)](docs/v3.0.2/FTC11-step.png) | [![FTC11 SLDPRT part](docs/v3.0.2/FTC11-sldprt.png)](docs/v3.0.2/FTC11-sldprt.png) |

We also ran v3.0.2 on the exact STEP file shown on the left. Its PNG was byte-for-byte identical to the v3.0.1 output.

Both drawings remain `partial` drafts. The 1.93 mm measurement is at a rounding boundary. Review the boss profile and the axial sections for both diameters.

**Conversion and drawing review are separate checks.** Of 21 distinct public SLDPRT files, 12 passed the import checks and 9 were rejected. In standard mode, 4 drafts were ready for review, 7 had gaps and one two-solid part received projections only. For FTC07, the two conversions produced similar overall dimensions but differed in volume by 955.48 mm³. The toolkit stopped before drafting and kept the diagnostic report. These results describe this sample set only.

[Per-part results](docs/v3.0.2/results.md) · [Release history](docs/更新记录.md) · [Import guide](专业三视图/SLDPRT.md)

## Choose a download

| Edition and use case | ZIP | tar.xz (higher compression) |
| --- | --- | --- |
| [Quoting](报价三视图/README.md) · Check net volume, holes, and slots to plan machining operations and estimate costs. | [Quoting ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-quote.zip) | [Quoting tar.xz](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-quote.tar.xz) |
| [Professional](专业三视图/README.md) · Import supported SLDPRT parts and review drawings and associativity. | [Professional ZIP](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-professional.zip) | [Professional tar.xz](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-professional.tar.xz) |

Both editions use the same geometry engine. Each edition includes a bilingual quick start. For each edition, the ZIP and tar.xz archives contain the same files. Choose one archive and verify it against the [SHA-256 checksums](https://github.com/wyhqyhyyzyq/step-three-view-toolkit/releases/download/v3.0.2/step-three-view-SHA256SUMS.txt) before extracting it.

Use PowerShell 7, 64-bit Python 3.12 and the `py` launcher. Install dependencies online on the first run or prepare an offline environment in advance. The command-line tool uses a geometry kernel without VTK by default. Install the Model Context Protocol (MCP) dependencies only if you plan to connect an assistant.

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

### Professional SLDPRT import

Only this import path requires Node.js 18 or later. Put a trusted `node.exe` on PATH or set `CAD_SLDPRT_NODE` to its absolute path. Both converters ship with the Professional edition. Place a copy of the part in `input` and open PowerShell 7 at the toolkit root.

```powershell
.\三视图.ps1 ".\input\part.SLDPRT" professional
```

Read the current run’s `output/import-*/conversion/report.json`. On success, keep `part.step` and check the drawing results in the current `review.json`. If verification fails, follow the report, keep the original file and discard any earlier drawing as evidence for this run.

## From model geometry to engineering review

[Quiddity](https://github.com/pzfreo/quiddity) identifies features, and [Draftwright](https://github.com/pzfreo/draftwright) proposes dimensions. [Open CASCADE](https://github.com/CadQuery/OCP) computes projections and cuts sections through the solid. [ezdxf](https://github.com/mozman/ezdxf) writes editable dimensions to DXF.

For each run, the toolkit uses the STEP file’s hash to identify the source model. It checks annotations against the projected edges, section planes, and values read back from the drawing. Dimensions without reliable geometric references remain open for review.

**Both editions produce drafts for engineering review.** Check complex cavities, angled holes, tubing with noncircular cross sections, detail views, flat patterns, and links to the 3D model separately. Use only confirmed design specifications for tolerances, materials, surface roughness, and process requirements. The responsible engineer must review the drawings before release.

**Further reading in Chinese**

[Release history](docs/更新记录.md) · [Regression tests and code review](docs/回测与代码审查.md) · [Cylindrical gears and feature dimensions](docs/圆柱齿轮与特征标注.md) · [User guide](docs/使用指南.md)

<details>
<summary>Earlier release · v3.0.1 versus v3.0.0</summary>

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

## Historical STEP results for v3.0.0 and v3.0.1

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

</details>