# Upgrade while keeping your existing project

1. Stop all running BOM processes. Identify the SQLite database used by the old installation. The default is `~/bom_data/bom.sqlite3`; a `BOM_DATABASE` environment variable may select a different one. Also identify any custom `BOM_PROJECT_JSON_DIR`. If unsure, do not proceed until you locate the right database.
2. Back up the database with the **old application**, before opening it with the new code. Choose a new file path that does not exist. For example, from the old application folder in PowerShell, with the old environment settings:

```powershell
$env:BOM_BACKUP_FILE = 'D:\somewhere-safe\bom-before-update.sqlite'
py -3 -c "import os,json; from bom import bom_backup; print(json.dumps(bom_backup(os.environ['BOM_BACKUP_FILE']),indent=2))"
```

Check that the output says `success: true` and has no warnings. This example path must be changed to an existing directory and a new filename. Separately copy the JSON snapshots if you want independent copies; the database backup does not include snapshot files.
3. Extract this package to a **new separate folder**. Do not copy or overwrite your current database with the packaged `starter.sqlite3`.
4. Install the new application using `install.ps1` as described in `README.md`. The installer does not access your database. Run `py -3 offline_smoke_test.py` in the new folder; the test uses temporary data only. All checks should pass before proceeding.
5. In the PowerShell session that runs `BOM`, set `BOM_DATABASE` and `BOM_PROJECT_JSON_DIR` to the same values the old installation used, or leave them unset if you used defaults. Opening the app initializes any new tables and type records in that database. That is why step 2 is essential. Do not run old and new applications concurrently during the upgrade.
6. List projects and parts and check your existing data. Use Settings → Sync project JSON if needed and inspect warnings. Existing projects do not automatically acquire stock sizes for section types added after project creation; add verified sizes in Prices & stock. Existing parts, prices and weights should remain unchanged.

If anything fails, stop, keep the old folder and backup, and do not reset or delete projects. Restoring overwrites a database; only do it after explicitly deciding to restore, and preferably restore to a new path for inspection. The application offers Settings → Restore backup with an explicit `YES` confirmation.

## Reusing the previous runtime

After extracting the new version to a separate folder, you can run its installer with `-ExistingVenv` pointing at the earlier installation's `.bom-venv`. It checks Textual, pandas, openpyxl and Python without accessing PyPI or modifying that environment; on success it updates the `BOM` launcher to point at the new code. Keep the earlier folder because the new launcher still uses its Python environment. See the exact example in `README.md`. Back up your database **before opening it with the new version**. Existing part IDs are not changed.
