# Approved workspace update

The module tabs are at the top; module-specific buttons are in a horizontally scrollable second toolbar. Select a part in the grid to edit its properties on the left, then choose **Save properties**. Dimensions are an editable JSON object in millimetres, as stored by the existing system; keep unit `mm` unless you intentionally supply all dimensions in another unit. Validation and saving use the existing Python API. Double-click/F2 editing remains available.

Command output appears in a compact pane below the grid. A quick-add success refreshes the part list and displays its result; errors while viewing Parts stay below the list.

## Equal-section shortcuts

Set the project dimension unit first (`unit mm` or `unit m`). Set a user-approved thickness separately for each type and outside size, in the current project unit:

```
default L 80 6
default SHS 160 5
L 80 1000 2
SHS 160 2000 3
```

The first two lines are **examples only**, not recommended standard sizes. Supply your own verified values. L 80 means both legs are 80; SHS 160 means width and height are 160. Length and quantity are always required. Defaults are project-specific, saved in project settings in canonical millimetres, and remain meaningful if the project unit changes. If no default is configured, no part is added and the command explains how to set one or enter a thickness explicitly:

```
L 80 8 1000 2
SHS 160 6 2000 3
```

These explicit-thickness shortcuts use Steel / ST37; the existing full-dimension commands and part form remain available for unequal angles, other grades and materials. A configured default is a user preference, not a claim of catalogue compliance; verify it against your selected standard and supplier. Python checks geometry, but does not certify the section against a standard. Missing weights and prices are still reported normally.

Back up your existing SQLite database before updating. Extract this release to a new directory; do not replace your database with starter.sqlite3. Reuse your established BOM_DATABASE and JSON snapshot settings. Windows terminal behavior has not been independently tested in this environment. See WORKSPACE_GUIDE.md for prior workspace limitations; direct cell editing/paste, detachable panels and project duplication/archive are not implemented.
