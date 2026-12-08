# CAD-style BOM workspace

This is a local terminal UI. All engineering, validation, import/export, persistence and calculations still call the existing Python services. The release does not change the SQLite schema or replace the existing database.

## Four regions

1. **Top toolbar:** click a module or use `1`–`7`. At narrow widths, the toolbar can scroll horizontally; keyboard shortcuts remain available. Active module is highlighted.
2. **Left tool panel:** shows tools for the active module. Select a table row to show its properties below the tools; the properties group can be collapsed. Drag the thin vertical divider with the mouse, or use `F8`/`F9` to narrow/widen. `F6` collapses/restores the panel; `F7` toggles the maximized workspace. Your panel width is retained while switching modules and resizing the terminal, but is not saved after exit.
3. **Central workspace:** shows the current module's table or structured result. Use the filter field to filter the displayed rows. Click a column heading to sort; click again to reverse. Click a heading to select the column, then `F3`/`F4` move it left/right and `F10`/`F11` narrow/widen it. These are display-only changes and do not alter stored values.
4. **Bottom:** the command bar remains available, with the current syntax preview, suggestions and Up/Down session command history. The status bar shows the active project, counts of records/issues, project unit and panel shortcuts.

## Parts and tables

Opening or creating a project shows its parts. Double-click a part row or use `F2` to edit in the existing validated form; edits are not written until Save. Right-click a part row for Edit/Delete (terminal mouse support required); deletion still requires confirmation. A selected row's properties are shown in the left panel. Invalid part input remains in the form; cancelling a changed part or other populated form asks before discarding it.

Press Space on a table row or Ctrl-click it to mark/unmark rows. Marked rows show a dot in the first column. `Ctrl+C` sends marked rows, or the current row if none are marked, to the terminal clipboard as tab-separated text with a header. Clipboard support depends on the terminal and its OSC 52 settings. `F5` switches between a table and the full structured response. Sorting, filtering, marking, copying and column arrangements do not change the database. XLSX/CSV import and export use the existing reviewed workflows.

## Scope and known limitations

- The sidebar is **left-docked**, collapsible and resizable; it cannot yet be detached or docked on another edge. Width and column layout do not persist across application restarts.
- There is **no direct in-cell editor or grid paste**. Use the part form and reviewed CSV/XLSX imports instead. Properties in the sidebar are read-only; use the relevant edit tool to change a record. Multi-row marking is for clipboard copy, not bulk editing/deletion.
- Reordering and resizing columns use keyboard shortcuts after clicking a column heading, not mouse dragging. Column arrangements are display-only.
- Context menus and double-click editing are implemented for parts; other record types use their existing tools/forms. Terminal mouse/clipboard capabilities vary.
- Project duplication and archival are not available; they have not been simulated with unsafe multi-step copies or schema changes. Custom section schemas remain immutable after creation.
- Invalid records are reported by the existing validation/exception views; the grid does not yet provide per-cell modified/invalid styling.
- The existing installer and this workspace have not been validated on Windows by the developer. Test locally on a backed-up database. Use `UPGRADE_EXISTING_PROJECT.md` and do not overwrite your project data.
