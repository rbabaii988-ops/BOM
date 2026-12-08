# BOM — local terminal app

A standalone, colourful terminal interface for BOM, references and procurement. Python performs validation, calculations and persistence. There is no AI in the interface. SQLite is authoritative; project JSON snapshots are updated after changes.

## Upgrade an existing installation

**Back up your database first** using the old application's Settings → Backup database. Close BOM. Follow `UPGRADE_EXISTING_PROJECT.md`; do not replace the existing database with `starter.sqlite3`.

Keep an existing installation and its database separate. Back up your database first, then install from this source folder. If using an existing virtual environment, pass its actual path with `-ExistingVenv`. Preserve your existing `BOM_DATABASE` and `BOM_PROJECT_JSON_DIR` settings. See `UPGRADE_EXISTING_PROJECT.md`. Never replace an existing database.

## First-time install

Install Python 3.12 or 3.13 and the Windows `py` launcher, extract the ZIP, open PowerShell in the folder, then:

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1
```

It creates an isolated `.bom-venv`, installs runtime dependencies from PyPI, and registers `BOM` in your user PATH after verification. To use local wheels instead: `powershell -ExecutionPolicy Bypass -File .\install.ps1 -Wheelhouse 'D:\wheelhouse'`. The installer does not install Python. Open a new PowerShell and enter `BOM`. If installation fails, the launcher is not registered or changed. It refuses to overwrite an unrelated launcher at its destination.

## CAD-style workspace

The UI uses a module toolbar, a second contextual toolbar, an editable selection-properties panel, a central table and a compact feedback pane. For mouse controls, resizing, grid sorting/filtering, keyboard shortcuts, clipboard behavior and limitations, see `WORKSPACE_GUIDE.md`. The left panel can be collapsed (`F6`) or resized (`F8`/`F9` or drag its divider); `F7` maximizes/restores the central workspace. On a table, click a heading to sort; double-click a part to edit. `F5` switches between table and full response. Section-thickness defaults are saved in project settings; see `APPROVED_WORKSPACE_GUIDE.md`.

## Project and part workflow

Use Projects → Open / continue project and choose a project. Creating a project also opens it. After either action the app automatically displays the project parts list. Double-click a part row to edit it; single-click selects it. The active project is in the sidebar; Parts and Reports require one. The dashboard counts part records and unresolved reference/stock issues. Use Add part to pick a section type, enter its specific dimensions individually and choose a catalogue material or enter a material and grade. Enter advances through fields; Escape cancels dialogs. List parts, select a row and use Edit or Remove, or choose a part in the picker. Existing IDs remain unchanged; newly added parts receive per-project, per-type IDs such as `RHS-001`. Imports retain their own IDs.

The section schema validates positive dimensions and built-in geometry rules. All fields are required where marked. Set a project unit using Settings → Set project unit or `unit mm` / `unit m`. The Add Part form uses that unit if set, otherwise defaults to mm; changing a unit changes how entered dimensions are interpreted, not the already-stored mm dimensions. Custom section schemas can be added but are immutable once created. The material catalogue is descriptive: editing it does not alter existing parts or supply a weight, density or price.

## Command bar

Commands are entered **without `/`**, like a CAD command line. The line above the input shows instructions and previews the target or dimensions as you type. For example:

```text
pr             list projects
pr n           create a project
pr 1 s         start project 1
pr 1 del       request deletion of project 1 (confirmation required)
parts          list parts in the active project
unit mm        set its dimension unit
S 10 192 165 2 add a sheet
export         open the export screen
help           list commands
```

Replace the example ID with the actual project ID. For the sheet, dimensions are thickness, length, width, then quantity. Project units must be set before command-based part entry. Defaults are material `Steel` and grade `ST37`; provide both after quantity to override. The text preview is not a calculation and does not change data. Commas, spaces, underscores and hyphens are separators outside quoted values. See `COMMANDS.md` for all commands, type-specific dimension order, quoting and safety rules.

## Imports and exports

Import CSV/XLSX from the Parts screen. The preview shows valid rows, invalid rows with reasons, possible duplicates and unmapped columns; nothing is imported until confirmed. The file is checked against its preview hash before import. If the project changes or file content changes, the operation is cancelled. If database records change meanwhile, rows are validated again; inspect the final summary. The original rows are retained for audit.

Reports → Select stock alternatives shows choices for each group. Selections apply for the current application session and are included in subsequent calculations and exports; reselect after restart or project change. Export lets you choose XLSX or CSV, enter a new file path and review exceptions before confirming. Existing files are not overwritten.

## Engineering limitations

Reference weights and prices must be sourced and entered by the user. The included ISO 1989 catalogue is historical and not automatically active. Density is reference-only. The exact type/grade/profile dimension matching is not sufficient to identify different fillet radii, manufacturing standards or supplier series: verify applicability before entering a reference weight. Missing data is flagged, not estimated.

Procurement calculations are aggregate **length/area estimates, not cutting or nesting plans**. They may underestimate the physical number of stock pieces; excess is theoretical and not guaranteed reusable. A human engineering review is required before purchasing. Currencies are not silently combined and Decimal costs are not rounded to minor units.

Custom section stock sizes are not invented; add verified stock sizes. Existing projects also need stock entries for section types added since their creation. Project JSON snapshots contain imports and audit data; protect them. If a JSON sync warning occurs after a successful database change, do not repeat the operation—fix the filesystem issue and choose Settings → Sync project JSON.

## Testing

`python offline_smoke_test.py` runs core checks with temporary data and no third-party testing package; it does not test XLSX/CSV or replace the full suite. With pytest installed, run `python -m pytest -q`. Some advanced reference-management forms still accept JSON objects and the full structured result remains available beneath the tables.

Quote complete names or grade/type codes containing separator characters, such as `"S-355"`. Explicit negative numbers are rejected; hyphens between values are treated as separators. See `COMMANDS.md` for the grammar.
