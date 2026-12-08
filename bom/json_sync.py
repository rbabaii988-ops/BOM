"""SQLite-derived per-project snapshots, written atomically for local consumers."""
import json, os, re, tempfile, uuid
from pathlib import Path
from .db import connect, now

FORMAT = 'bom-project-snapshot-v1'

def directory(dbpath):
    return Path(os.environ.get('BOM_PROJECT_JSON_DIR') or str(Path(dbpath).parent / (Path(dbpath).stem + '_projects')))

def decoded(row, fields):
    obj=dict(row)
    for field in fields:
        if obj.get(field) is not None:
            obj[field]=json.loads(obj[field])
    return obj

def owned(path):
    try:
        with path.open('r',encoding='utf-8') as f: return json.load(f).get('format') == FORMAT
    except (OSError,ValueError,AttributeError): return False

def atomic_write(path, obj):
    # Never overwrite a file that is not a snapshot produced by this application.
    if path.exists() and not owned(path): raise ValueError(f'Refusing to overwrite non-BOM JSON file: {path}')
    tmp=None
    try:
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=path.parent,prefix='.bom-',suffix='.tmp',delete=False) as f:
            tmp=Path(f.name); json.dump(obj,f,ensure_ascii=False,indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path); tmp=None
    finally:
        if tmp is not None: tmp.unlink(missing_ok=True)

def sync(dbpath):
    folder=directory(dbpath); folder.mkdir(parents=True,exist_ok=True)
    c=connect(dbpath)
    written=[]; archived=[]
    try:
        # Serialize the snapshot writers against SQLite writers across processes.
        c.execute('BEGIN IMMEDIATE')
        projects=list(c.execute('SELECT * FROM projects ORDER BY id'))
        common={
            'custom_sections':[decoded(r,['dimensions']) for r in c.execute('SELECT * FROM custom_sections ORDER BY code')],
            'material_catalog':[dict(r) for r in c.execute('SELECT * FROM material_catalog ORDER BY id')],
            'material_densities':[dict(r) for r in c.execute('SELECT * FROM material_densities ORDER BY id')],
            'default_weight_catalog':[decoded(r,['dimensions']) for r in c.execute('SELECT * FROM default_weight_catalog ORDER BY id')],
            'material_types':[decoded(r,['schema_json']) for r in c.execute('SELECT * FROM material_types ORDER BY code')],
            'material_weights':[decoded(r,['dimensions']) for r in c.execute('SELECT * FROM material_weights ORDER BY id')],
            'material_prices':[decoded(r,['dimensions']) for r in c.execute('SELECT * FROM material_prices ORDER BY id')],
        }
        for p in projects:
            pid=p['id']; runs=[]
            for run in c.execute('SELECT * FROM calculation_runs WHERE project_id=? ORDER BY id',(pid,)):
                entry=dict(run); entry['results']=[json.loads(x['result_json']) for x in c.execute('SELECT result_json FROM calculation_results WHERE run_id=? ORDER BY id',(run['id'],))]; runs.append(entry)
            obj={'format':FORMAT,'generated_at':now(),'project':decoded(p,['settings']),
                'parts':[decoded(r,['dimensions']) for r in c.execute('SELECT * FROM parts WHERE project_id=? ORDER BY id',(pid,))],
                'stock_sizes':[decoded(r,['dimensions']) for r in c.execute('SELECT * FROM stock_sizes WHERE project_id=? ORDER BY id',(pid,))],
                'imports':[decoded(r,['original_data','summary']) for r in c.execute('SELECT * FROM imports WHERE project_id=? ORDER BY id',(pid,))],
                'calculation_runs':runs,'part_sequences':[dict(r) for r in c.execute('SELECT type,last_value FROM part_sequences WHERE project_id=? ORDER BY type',(pid,))],'reference_data':common,
                'audit_log':[decoded(r,['details']) for r in c.execute('SELECT * FROM audit_log WHERE project_id=? OR project_id IS NULL ORDER BY id',(pid,))]}
            path=folder/f'project-{pid}.json'; atomic_write(path,obj); written.append(str(path))
        ids={p['id'] for p in projects}
        # Keep removed projects as archived snapshots rather than silently deleting files.
        for path in folder.glob('project-*.json'):
            match=re.fullmatch(r'project-(\d+)\.json',path.name)
            if match and int(match.group(1)) not in ids and owned(path):
                archive=folder/'archive'; archive.mkdir(exist_ok=True)
                dest=archive/(path.stem+'-'+uuid.uuid4().hex+'.json'); os.replace(path,dest); archived.append(str(dest))
        c.commit()
        return {'directory':str(folder),'files':written,'archived':archived}
    finally:
        c.close()
