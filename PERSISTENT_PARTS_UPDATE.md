# Persistent parts list update

The Parts grid remains visible after adding, editing, removing and importing parts. The operation's success, failure, and any warnings appear in the compact feedback pane underneath. Removing a selected part still requires confirmation. The grid refreshes after changes, and the current filter is retained; if the selected part is removed, its properties are cleared and disabled. If refreshing the list fails, the feedback warns that the displayed grid may be stale.

The list remains visible when empty. The F5 key can still deliberately toggle the raw-results view; it is not invoked automatically by these part operations.

Back up your existing SQLite database before updating. Extract the release into a separate directory and keep your existing database and BOM_DATABASE / JSON snapshot settings; do not replace it with starter.sqlite3. See APPROVED_WORKSPACE_GUIDE.md for commands and earlier limitations. Windows terminal behavior was not independently tested for this update.
