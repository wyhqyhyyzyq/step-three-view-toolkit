# Three-View Drawing Toolkit

[中英对照 · Bilingual](README.md) · **English**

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
