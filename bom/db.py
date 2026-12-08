import sqlite3, json, shutil
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = '''
CREATE TABLE IF NOT EXISTS custom_sections(code TEXT PRIMARY KEY, name TEXT NOT NULL, dimensions TEXT NOT NULL, basis TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS material_catalog(id INTEGER PRIMARY KEY, name TEXT NOT NULL, grade TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '', UNIQUE(name,grade));
CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS material_densities(id INTEGER PRIMARY KEY, material TEXT NOT NULL, grade TEXT NOT NULL DEFAULT '', density TEXT NOT NULL, unit TEXT NOT NULL, source TEXT NOT NULL, version TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(material,grade));
CREATE TABLE IF NOT EXISTS default_weight_catalog(id INTEGER PRIMARY KEY, type TEXT NOT NULL, dimensions TEXT NOT NULL, unit_weight TEXT NOT NULL, unit TEXT NOT NULL, source TEXT NOT NULL, version TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY, name TEXT NOT NULL, settings TEXT NOT NULL DEFAULT '{}', active INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS one_active ON projects(active) WHERE active=1;
CREATE TABLE IF NOT EXISTS material_types(code TEXT PRIMARY KEY, name TEXT NOT NULL, schema_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS imports(id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, filename TEXT NOT NULL, original_data TEXT NOT NULL, summary TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS part_sequences(project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, type TEXT NOT NULL, last_value INTEGER NOT NULL, PRIMARY KEY(project_id,type));
CREATE TABLE IF NOT EXISTS parts(id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, part_id TEXT NOT NULL, description TEXT NOT NULL, material TEXT NOT NULL, grade TEXT NOT NULL, type TEXT NOT NULL REFERENCES material_types(code), quantity INTEGER NOT NULL, dimensions TEXT NOT NULL, unit TEXT NOT NULL, source TEXT NOT NULL, import_id INTEGER REFERENCES imports(id) ON DELETE SET NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(project_id,part_id));
CREATE TABLE IF NOT EXISTS material_weights(id INTEGER PRIMARY KEY, type TEXT NOT NULL REFERENCES material_types(code), grade TEXT NOT NULL, dimensions TEXT NOT NULL, unit_weight TEXT NOT NULL, unit TEXT NOT NULL, source TEXT NOT NULL, version TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, UNIQUE(type,grade,dimensions));
CREATE TABLE IF NOT EXISTS material_prices(id INTEGER PRIMARY KEY, type TEXT NOT NULL REFERENCES material_types(code), grade TEXT NOT NULL, dimensions TEXT, price TEXT NOT NULL, currency TEXT NOT NULL, effective_date TEXT NOT NULL, supplier TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS stock_sizes(id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, type TEXT NOT NULL REFERENCES material_types(code), dimensions TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS calculation_runs(id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE, kind TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS calculation_results(id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES calculation_runs(id) ON DELETE CASCADE, result_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit_log(id INTEGER PRIMARY KEY, project_id INTEGER, action TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL);
'''
TYPES={'S':('Sheet',['thickness','width','length']), 'P':('Pipe',['outer_diameter','wall_thickness','length']), 'R':('Round Bar',['diameter','length']), 'L':('Angle Iron',['leg_a','leg_b','thickness','length']), 'SHS':('Square Hollow Section',['width','height','wall_thickness','length']), 'RHS':('Rectangular Hollow Section',['width','height','wall_thickness','length']), 'TS':('T Section',['height','flange_width','web_thickness','flange_thickness','length']), 'H':('H-Beam',['height','flange_width','web_thickness','flange_thickness','length']), 'CH':('Channel',['height','flange_width','web_thickness','flange_thickness','length'])}
BUILTIN_TYPES = dict(TYPES)
AREA_TYPES = {'S'}
def is_area(code): return code in AREA_TYPES
def now(): return datetime.now(timezone.utc).isoformat()
def dumps(x): return json.dumps(x, ensure_ascii=False, sort_keys=True, default=str)
class ClosingConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc, tb):
        try:
            return super().__exit__(exc_type, exc, tb)
        finally:
            self.close()

def connect(path):
    c=sqlite3.connect(str(path), timeout=30, factory=ClosingConnection); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); c.executescript(SCHEMA)
    for code,(name,fields) in TYPES.items(): c.execute('INSERT OR IGNORE INTO material_types VALUES(?,?,?)',(code,name,dumps(fields)))
    TYPES.clear(); TYPES.update(BUILTIN_TYPES); AREA_TYPES.clear(); AREA_TYPES.add('S')
    for row in c.execute('SELECT * FROM custom_sections'):
        TYPES[row['code']] = (row['name'],json.loads(row['dimensions']))
        if row['basis']=='area': AREA_TYPES.add(row['code'])
    from .defaults import seed
    seed(c)
    c.commit(); return c
def audit(c, pid, action, details): c.execute('INSERT INTO audit_log(project_id,action,details,created_at) VALUES(?,?,?,?)',(pid,action,dumps(details),now()))
def backup(path, target):
    if Path(target).exists(): raise ValueError('Backup target already exists')
    with closing(connect(path)) as src, closing(sqlite3.connect(str(target))) as dst: src.backup(dst)
def restore(path, source):
    srcpath=Path(source)
    if not srcpath.is_file(): raise ValueError('Backup not found')
    with closing(sqlite3.connect(f'file:{srcpath.resolve()}?mode=ro',uri=True)) as src:
        if src.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise ValueError('Invalid backup integrity')
        tables={x[0] for x in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'projects','parts','material_types','audit_log'} <= tables: raise ValueError('Not a BOM database')
        with closing(sqlite3.connect(str(path))) as dst: src.backup(dst)
