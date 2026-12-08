import os, json, csv, functools, sqlite3, re, io, hashlib
from pathlib import Path
from decimal import Decimal, ROUND_CEILING
from datetime import date
from .db import connect, now, dumps, audit, backup, restore, TYPES, BUILTIN_TYPES, is_area
from .model import validate_part, dimensions, profile, decimal, fmt


_SYNC_AFTER = {'bom_project_add','bom_project_update_settings','bom_project_start','bom_project_stop','bom_project_remove','bom_project_reset',
 'bom_part_add','bom_part_add_auto','bom_part_edit','bom_part_remove','bom_part_import','bom_weight_table_manage','bom_price_manage',
 'bom_stock_manage','bom_section_manage','bom_material_manage','bom_density_manage','bom_catalog_activate','bom_calculate','bom_procurement_calculate','bom_project_export','bom_restore'}

def result(fn):
    @functools.wraps(fn)
    def wrap(*args, **kw):
        try:
            data=fn(*args,**kw)
            warnings=[]
            if fn.__name__ in _SYNC_AFTER:
                try:
                    sync_project_files()
                except (OSError, sqlite3.Error, ValueError) as e:
                    warnings.append('Database change was committed, but project JSON synchronization failed: '+str(e)+'. Run bom_sync_project_json to retry.')
            return {'success':True,'data':data,'errors':[],'warnings':warnings}
        except (ValueError, KeyError, TypeError, sqlite3.Error, OSError) as e:
            return {'success':False,'data':None,'errors':[str(e)],'warnings':[]}
    return wrap

def dbpath(): return os.environ.get('BOM_DATABASE', str(Path.home()/'bom_data'/'bom.sqlite3'))
def db():
    path=Path(dbpath()); path.parent.mkdir(parents=True,exist_ok=True); return connect(path)
def project(c,pid):
    if pid is None:
        r=c.execute('SELECT * FROM projects WHERE active=1').fetchone()
    else: r=c.execute('SELECT * FROM projects WHERE id=?',(pid,)).fetchone()
    if not r: raise ValueError('Project not found or no active project')
    return r
def rows(cursor): return [dict(x) for x in cursor]
def unpack_part(r):
    r=dict(r); r['dimensions']=json.loads(r['dimensions']); return r
@result
def bom_project_add(name, settings=None):
    if not str(name).strip(): raise ValueError('Project name is required')
    with db() as c:
        t=now(); cur=c.execute('INSERT INTO projects(name,settings,created_at,updated_at) VALUES(?,?,?,?)',(name.strip(),dumps(settings or {}),t,t)); pid=cur.lastrowid
        for code in TYPES:
            if code not in BUILTIN_TYPES: continue  # Custom stock sizes must be explicitly supplied.
            sizes=[{'width':'1500','length':'3000'},{'width':'1500','length':'6000'}] if is_area(code) else [{'length':'6000'},{'length':'12000'}]
            for s in sizes: c.execute('INSERT INTO stock_sizes(project_id,type,dimensions,created_at,updated_at) VALUES(?,?,?,?,?)',(pid,code,dumps(s),t,t))
        audit(c,pid,'project_add',{'name':name}); return dict(project(c,pid))
@result
def bom_project_list():
    with db() as c: return rows(c.execute('SELECT * FROM projects ORDER BY id'))
@result
def bom_project_start(project_id):
    with db() as c:
        project(c,project_id); c.execute('UPDATE projects SET active=0,updated_at=? WHERE active=1',(now(),)); c.execute('UPDATE projects SET active=1,updated_at=? WHERE id=?',(now(),project_id)); audit(c,project_id,'project_start',{}); return dict(project(c,project_id))
@result
def bom_project_stop(project_id=None):
    with db() as c:
        p=project(c,project_id)
        if not p['active']: raise ValueError('Project is not active')
        c.execute('UPDATE projects SET active=0,updated_at=? WHERE id=?',(now(),p['id'])); audit(c,p['id'],'project_stop',{}); return dict(project(c,p['id']))
@result
def bom_project_remove(project_id, confirm=False):
    if confirm is not True: raise ValueError('Explicit confirm=True required')
    with db() as c: project(c,project_id); audit(c,project_id,'project_remove',{}); c.execute('DELETE FROM projects WHERE id=?',(project_id,)); return {'removed':project_id}
@result
def bom_project_reset(project_id=None, confirm=False):
    if confirm is not True: raise ValueError('Explicit confirm=True required')
    with db() as c:
        p=project(c,project_id); n=c.execute('DELETE FROM parts WHERE project_id=?',(p['id'],)).rowcount; c.execute('UPDATE projects SET updated_at=? WHERE id=?',(now(),p['id'])); audit(c,p['id'],'project_reset',{'parts_removed':n}); return {'parts_removed':n}

def insert_part(c,pid,p,import_id=None):
    p=validate_part(p); t=now(); cur=c.execute('INSERT INTO parts(project_id,part_id,description,material,grade,type,quantity,dimensions,unit,source,import_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(pid,p['part_id'],p['description'],p['material'],p['grade'],p['type'],p['quantity'],dumps(p['dimensions']),p['unit'],p['source'],import_id,t,t)); audit(c,pid,'part_add',p); return unpack_part(c.execute('SELECT * FROM parts WHERE id=?',(cur.lastrowid,)).fetchone())
@result
def bom_part_add(part, project_id=None):
    with db() as c: p=project(c,project_id); return insert_part(c,p['id'],part)
@result
def bom_part_add_auto(part, project_id=None):
    """Allocate a project/type-local identifier transactionally, then add the part."""
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        p=project(c,project_id); pid=p['id']; obj=dict(part)
        code=str(obj.get('type','')).strip().upper()
        if code not in TYPES: raise ValueError('Unknown material type: '+code)
        seq=c.execute('SELECT last_value FROM part_sequences WHERE project_id=? AND type=?',(pid,code)).fetchone()
        last=seq['last_value'] if seq else 0
        pattern=re.compile('^'+re.escape(code)+r'-(\d+)$')
        for row in c.execute('SELECT part_id FROM parts WHERE project_id=?',(pid,)):
            m=pattern.fullmatch(row['part_id'])
            if m: last=max(last,int(m.group(1)))
        number=last+1
        obj['part_id']=f'{code}-{number:03d}'
        result=insert_part(c,pid,obj)
        c.execute('INSERT INTO part_sequences(project_id,type,last_value) VALUES(?,?,?) ON CONFLICT(project_id,type) DO UPDATE SET last_value=excluded.last_value',(pid,code,number))
        return result
@result
def bom_part_list(project_id=None):
    with db() as c: p=project(c,project_id); return [unpack_part(x) for x in c.execute('SELECT * FROM parts WHERE project_id=? ORDER BY id',(p['id'],))]
@result
def bom_part_edit(part_id, changes, project_id=None):
    with db() as c:
        p=project(c,project_id); old=c.execute('SELECT * FROM parts WHERE project_id=? AND part_id=?',(p['id'],str(part_id))).fetchone()
        if not old: raise ValueError('Part not found')
        if set(changes)-{'part_id','description','material','grade','type','quantity','dimensions','unit','source'}: raise ValueError('Unrecognized edit fields')
        obj=unpack_part(old); obj.update(changes); obj=validate_part(obj)
        c.execute('UPDATE parts SET part_id=?,description=?,material=?,grade=?,type=?,quantity=?,dimensions=?,unit=?,source=?,updated_at=? WHERE id=?',(obj['part_id'],obj['description'],obj['material'],obj['grade'],obj['type'],obj['quantity'],dumps(obj['dimensions']),obj['unit'],obj['source'],now(),old['id'])); audit(c,p['id'],'part_edit',{'before':unpack_part(old),'after':obj}); return unpack_part(c.execute('SELECT * FROM parts WHERE id=?',(old['id'],)).fetchone())
@result
def bom_part_remove(part_id, project_id=None):
    with db() as c:
        p=project(c,project_id); old=c.execute('SELECT * FROM parts WHERE project_id=? AND part_id=?',(p['id'],str(part_id))).fetchone()
        if not old: raise ValueError('Part not found')
        audit(c,p['id'],'part_remove',unpack_part(old)); c.execute('DELETE FROM parts WHERE id=?',(old['id'],)); return {'removed':str(part_id)}
@result
def bom_material_type_list():
    with db() as c: return [{'code':r['code'],'name':r['name'],'dimensions':json.loads(r['schema_json'])} for r in c.execute('SELECT * FROM material_types ORDER BY code')]
ALIASES={'part id':'part_id','part number':'part_id','part no':'part_id','id':'part_id','description':'description','material':'material','material grade':'grade','grade':'grade','type':'type','material type':'type','quantity':'quantity','qty':'quantity','unit':'unit','units':'unit','source':'source','source reference':'source','thickness':'thickness','width':'width','length':'length','outer diameter':'outer_diameter','od':'outer_diameter','wall thickness':'wall_thickness','diameter':'diameter','leg a':'leg_a','leg b':'leg_b','height':'height','flange width':'flange_width','web thickness':'web_thickness','flange thickness':'flange_thickness'}
def header(s): return re.sub(r'\s+',' ',str(s).strip().lower().replace('_',' ').replace('-',' '))
def parse_import(file, column_map=None, expected_sha256=None):
    import pandas as pd
    path=Path(file)
    if path.suffix.lower() not in ('.csv','.xlsx'): raise ValueError('Only CSV and XLSX files are supported')
    # Read bytes once: the preview hash protects against importing changed file content.
    payload=path.read_bytes()
    if expected_sha256 and hashlib.sha256(payload).hexdigest()!=expected_sha256: raise ValueError('File changed since preview; preview it again')
    frame=pd.read_csv(io.BytesIO(payload),header=None,dtype=str,keep_default_na=False) if path.suffix.lower()=='.csv' else pd.read_excel(io.BytesIO(payload),header=None,dtype=str,keep_default_na=False,engine='openpyxl')
    if frame.empty: raise ValueError('Import file is empty')
    heads=[str(x).strip() for x in frame.iloc[0].tolist()]; mapping=[]
    with db(): pass  # Load custom section schemas before resolving dimension headers.
    dynamic={header(f):f for _,fields in TYPES.values() for f in fields}
    for h in heads: mapping.append((column_map or {}).get(h, ALIASES.get(header(h),dynamic.get(header(h)))))
    mapped=[x for x in mapping if x]
    if len(mapped)!=len(set(mapped)): raise ValueError('Ambiguous columns map to the same field; provide explicit column_map')
    allowed=set(ALIASES.values()) | {f for _,fields in TYPES.values() for f in fields};
    if set(mapped)-allowed: raise ValueError('column_map contains unsupported fields')
    missing={'part_id','description','material','grade','type','quantity'}-set(mapped)
    if missing: raise ValueError('Missing or ambiguous required columns: '+', '.join(sorted(missing))+'; provide column_map')
    originals=[list(map(str,row)) for row in frame.iloc[1:].itertuples(index=False,name=None)]
    return path, payload, heads, mapping, originals

def import_rows(c, pid, path, heads, mapping, originals, save):
    iid=None
    if save:
        iid=c.execute('INSERT INTO imports(project_id,filename,original_data,summary,created_at) VALUES(?,?,?,?,?)',(pid,str(path),dumps({'headers':heads,'rows':originals}), '{}',now())).lastrowid
    good=[]; invalid=[]; duplicates=[]; seen_ids={r['part_id'] for r in c.execute('SELECT part_id FROM parts WHERE project_id=?',(pid,))}; seen_profiles={}
    for r in c.execute('SELECT part_id,type,grade,dimensions FROM parts WHERE project_id=?',(pid,)):
        seen_profiles.setdefault((r['type'],r['grade'],r['dimensions']),[]).append(r['part_id'])
    for number,raw in enumerate(originals,2):
        obj={k:v for k,v in zip(mapping,raw) if k and str(v).strip()}; dims={k:obj.pop(k) for k in list(obj) if k in {f for _,fields in TYPES.values() for f in fields}}; obj['dimensions']=dims; obj.setdefault('source',f'{path.name}:row {number}')
        try:
            v=validate_part(obj); key=(v['type'],v['grade'],dumps(v['dimensions']))
            matches=list(seen_profiles.get(key,[]))
            if v['part_id'] in seen_ids and v['part_id'] not in matches: matches.append(v['part_id'])
            if matches: duplicates.append({'row':number,'matching_part_ids':matches})
            if v['part_id'] in seen_ids: raise ValueError('Part ID already exists in project or import')
            if save: insert_part(c,pid,obj,iid)
            good.append({'row':number,'part_id':v['part_id']}); seen_ids.add(v['part_id']); seen_profiles.setdefault(key,[]).append(v['part_id'])
        except (ValueError,sqlite3.IntegrityError) as e: invalid.append({'row':number,'reason':str(e),'data':raw})
    summary={'import_id':iid,'imported':[x['part_id'] for x in good],'valid_rows':good,'invalid':invalid,'potential_duplicates':duplicates,'row_count':len(originals),'unmapped_columns':[h for h,m in zip(heads,mapping) if not m]}
    if save:
        c.execute('UPDATE imports SET summary=? WHERE id=?',(dumps(summary),iid)); audit(c,pid,'import',summary)
    return summary

@result
def bom_part_import_preview(file, project_id=None, column_map=None):
    path,payload,heads,mapping,originals=parse_import(file,column_map)
    with db() as c:
        p=project(c,project_id); out=import_rows(c,p['id'],path,heads,mapping,originals,False); out['sha256']=hashlib.sha256(payload).hexdigest(); return out

@result
def bom_part_import(file, project_id=None, column_map=None, expected_sha256=None):
    path,payload,heads,mapping,originals=parse_import(file,column_map,expected_sha256)
    with db() as c:
        p=project(c,project_id); return import_rows(c,p['id'],path,heads,mapping,originals,True)

def stock_dimensions(code,d):
    required={'width','length'} if is_area(code) else {'length'}
    if not isinstance(d,dict) or set(d)!=required: raise ValueError('Stock dimensions required: '+', '.join(sorted(required)))
    return {k:fmt(decimal(v,k)) for k,v in d.items()}
@result
def bom_weight_table_manage(action, record=None, record_id=None):
    with db() as c:
        if action=='list': return rows(c.execute('SELECT * FROM material_weights ORDER BY id'))
        if action=='remove':
            if not c.execute('DELETE FROM material_weights WHERE id=?',(record_id,)).rowcount: raise ValueError('Weight record not found')
            audit(c,None,'weight_remove',{'id':record_id}); return {'removed':record_id}
        if action not in ('add','edit'): raise ValueError('Action must be list, add, edit, or remove')
        r=record or {}; code=str(r.get('type','')).upper(); grade=str(r.get('grade','')).strip()
        if code not in TYPES or not grade: raise ValueError('Valid type and grade required')
        unit=r.get('unit'); unit='kg/m2' if unit=='kg/m²' else unit; d=dimensions(code,r.get('dimensions'),complete=(unit=='kg/piece'))
        # Exact weight keys describe section size, not cut length or sheet width.
        if unit not in (('kg/m2','kg/piece') if is_area(code) else ('kg/m','kg/piece')): raise ValueError('Invalid weight unit for material type')
        w=fmt(decimal(r.get('unit_weight'),'unit_weight')); source=str(r.get('source','')).strip(); version=str(r.get('version','')).strip()
        if not source or not version: raise ValueError('Weight source and version are required')
        t=now()
        if action=='add': cur=c.execute('INSERT INTO material_weights(type,grade,dimensions,unit_weight,unit,source,version,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)',(code,grade,dumps(d),w,unit,source,version,t,t)); record_id=cur.lastrowid
        else:
            if not c.execute('UPDATE material_weights SET type=?,grade=?,dimensions=?,unit_weight=?,unit=?,source=?,version=?,updated_at=? WHERE id=?',(code,grade,dumps(d),w,unit,source,version,t,record_id)).rowcount: raise ValueError('Weight record not found')
        audit(c,None,'weight_'+action,{'id':record_id,'record':r}); return dict(c.execute('SELECT * FROM material_weights WHERE id=?',(record_id,)).fetchone())
@result
def bom_price_manage(action, record=None, record_id=None):
    with db() as c:
        if action=='list': return rows(c.execute('SELECT * FROM material_prices ORDER BY id'))
        if action=='remove':
            if not c.execute('DELETE FROM material_prices WHERE id=?',(record_id,)).rowcount: raise ValueError('Price record not found')
            audit(c,None,'price_remove',{'id':record_id}); return {'removed':record_id}
        if action not in ('add','edit'): raise ValueError('Action must be list, add, edit, or remove')
        r=record or {}; code=str(r.get('type','')).upper(); grade=str(r.get('grade','')).strip(); currency=str(r.get('currency','')).strip().upper()
        if code not in TYPES or not grade or not re.fullmatch('[A-Z]{3}',currency): raise ValueError('Valid type, grade and three-letter currency required')
        d=dimensions(code,r['dimensions'],complete=False) if r.get('dimensions') is not None else None
        price=fmt(decimal(r.get('price'),'price',False));
        if Decimal(price)<0: raise ValueError('Price cannot be negative')
        effective=str(r.get('effective_date','')); date.fromisoformat(effective); supplier=str(r.get('supplier','')); t=now()
        args=(code,grade,dumps(d) if d is not None else None,price,currency,effective,supplier)
        # Ensure one unambiguous price per key/effective date.
        found=c.execute('SELECT id FROM material_prices WHERE type=? AND grade=? AND dimensions IS ? AND effective_date=? AND id!=?',(code,grade,args[2],effective,record_id or -1)).fetchone()
        if found: raise ValueError('Price already exists for this key and effective date')
        if action=='add': record_id=c.execute('INSERT INTO material_prices(type,grade,dimensions,price,currency,effective_date,supplier,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)',args+(t,t)).lastrowid
        else:
            if not c.execute('UPDATE material_prices SET type=?,grade=?,dimensions=?,price=?,currency=?,effective_date=?,supplier=?,updated_at=? WHERE id=?',args+(t,record_id)).rowcount: raise ValueError('Price record not found')
        audit(c,None,'price_'+action,{'id':record_id,'record':r}); return dict(c.execute('SELECT * FROM material_prices WHERE id=?',(record_id,)).fetchone())
@result
def bom_stock_manage(action, project_id=None, record=None, record_id=None):
    with db() as c:
        p=project(c,project_id); pid=p['id']
        if action=='list': return rows(c.execute('SELECT * FROM stock_sizes WHERE project_id=? ORDER BY id',(pid,)))
        if action=='remove':
            if not c.execute('DELETE FROM stock_sizes WHERE id=? AND project_id=?',(record_id,pid)).rowcount: raise ValueError('Stock record not found')
            audit(c,pid,'stock_remove',{'id':record_id}); return {'removed':record_id}
        if action in ('enable','disable'):
            if not c.execute('UPDATE stock_sizes SET enabled=?,updated_at=? WHERE id=? AND project_id=?',(int(action=='enable'),now(),record_id,pid)).rowcount: raise ValueError('Stock record not found')
        elif action in ('add','edit'):
            r=record or {}; code=str(r.get('type','')).upper()
            if code not in TYPES: raise ValueError('Unknown material type')
            d=stock_dimensions(code,r.get('dimensions')); t=now(); enabled=int(bool(r.get('enabled',True)))
            if action=='add': record_id=c.execute('INSERT INTO stock_sizes(project_id,type,dimensions,enabled,created_at,updated_at) VALUES(?,?,?,?,?,?)',(pid,code,dumps(d),enabled,t,t)).lastrowid
            elif not c.execute('UPDATE stock_sizes SET type=?,dimensions=?,enabled=?,updated_at=? WHERE id=? AND project_id=?',(code,dumps(d),enabled,t,record_id,pid)).rowcount: raise ValueError('Stock record not found')
        else: raise ValueError('Unknown stock action')
        audit(c,pid,'stock_'+action,{'id':record_id,'record':record}); return dict(c.execute('SELECT * FROM stock_sizes WHERE id=?',(record_id,)).fetchone())

def lookup_weight(c,code,grade,d):
    # Prefer exact piece-size record; section/area records match profile only.
    for key in (d,profile(code,d)):
        w=c.execute('SELECT * FROM material_weights WHERE type=? AND grade=? AND dimensions=?',(code,grade,dumps(key))).fetchone()
        if w: return dict(w)
    return None
def lookup_price(c,code,grade,d,as_of):
    key=dumps(profile(code,d))
    row=c.execute('SELECT * FROM material_prices WHERE type=? AND grade=? AND (dimensions=? OR dimensions IS NULL) AND effective_date<=? ORDER BY (dimensions IS NOT NULL) DESC,effective_date DESC,id DESC LIMIT 1',(code,grade,key,as_of)).fetchone()
    return dict(row) if row else None
def measure(code,d,quantity):
    q=Decimal(quantity)
    if is_area(code): return Decimal(d['width'])*Decimal(d['length'])*q/Decimal(1000000)
    return Decimal(d['length'])*q/Decimal(1000)
def weight_for(w,amount,qty):
    return Decimal(w['unit_weight'])*(Decimal(qty) if w['unit']=='kg/piece' else amount)
def calculate_internal(c,pid,as_of):
    groups={}
    for row in c.execute('SELECT * FROM parts WHERE project_id=? ORDER BY id',(pid,)):
        r=unpack_part(row); key=(r['type'],r['grade'],dumps(r['dimensions']));
        if key not in groups: groups[key]={'type':r['type'],'grade':r['grade'],'dimensions':r['dimensions'],'quantity':0,'parts':[]}
        g=groups[key]; g['quantity']+=r['quantity']; g['parts'].append({'part_id':r['part_id'],'quantity':r['quantity'],'material':r['material'],'source':r['source']})
    out=[]
    for g in groups.values():
        code=g['type']; d=g['dimensions']; m=measure(code,d,g['quantity']); w=lookup_weight(c,code,g['grade'],d); price=lookup_price(c,code,g['grade'],d,as_of); errors=[]
        if not w: errors.append('MISSING_WEIGHT_DATA')
        if not price: errors.append('MISSING_PRICE_DATA')
        weight=weight_for(w,m,g['quantity']) if w else None
        g.update(required_measure=fmt(m),measure_unit='m2' if is_area(code) else 'm',required_weight_kg=fmt(weight) if weight is not None else None,weight_reference=w,price_reference=price,required_cost=fmt(weight*Decimal(price['price'])) if weight is not None and price else None,currency=price['currency'] if price else None,exceptions=errors); out.append(g)
    return out
def save_run(c,pid,kind,data):
    rid=c.execute('INSERT INTO calculation_runs(project_id,kind,created_at) VALUES(?,?,?)',(pid,kind,now())).lastrowid
    for item in data: c.execute('INSERT INTO calculation_results(run_id,result_json) VALUES(?,?)',(rid,dumps(item)))
    audit(c,pid,'calculate_'+kind,{'run_id':rid}); return rid
@result
def bom_calculate(project_id=None, as_of=None):
    day=as_of or date.today().isoformat(); date.fromisoformat(day)
    with db() as c:
        p=project(c,project_id); data=calculate_internal(c,p['id'],day); rid=save_run(c,p['id'],'required',data); return {'run_id':rid,'as_of':day,'groups':data}

def procurement_internal(c,pid,groups,choices):
    result=[]
    for g in groups:
        code=g['type']; d=g['dimensions']; candidates=[]; exceptions=list(g['exceptions'])
        for row in c.execute('SELECT * FROM stock_sizes WHERE project_id=? AND type=? AND enabled=1 ORDER BY id',(pid,code)):
            s=dict(row); sd=json.loads(s['dimensions'])
            if not is_area(code) and Decimal(sd['length'])<Decimal(d['length']): continue
            amount=(Decimal(sd['width'])*Decimal(sd['length'])/Decimal(1000000)) if is_area(code) else Decimal(sd['length'])/Decimal(1000)
            required=Decimal(g['required_measure']); n=int((required/amount).to_integral_value(rounding=ROUND_CEILING)); purchased=amount*n
            stock_d=dict(d); stock_d['length']=sd['length']
            if is_area(code): stock_d['width']=sd['width']
            w=lookup_weight(c,code,g['grade'],stock_d); price=g['price_reference']; purchase_weight=weight_for(w,purchased,n) if w else None
            candidate={'stock_id':s['id'],'stock_dimensions_mm':sd,'purchase_quantity':n,'purchased_measure':fmt(purchased),'excess_measure':fmt(purchased-required),'unit_weight':w['unit_weight'] if w else None,'unit_weight_unit':w['unit'] if w else None,'weight_reference':w,'purchase_weight_kg':fmt(purchase_weight) if purchase_weight is not None else None,'price_per_kg':price['price'] if price else None,'purchase_cost':fmt(purchase_weight*Decimal(price['price'])) if purchase_weight is not None and price else None,'currency':price['currency'] if price else None,'exceptions':([] if w else ['MISSING_PURCHASE_WEIGHT_DATA'])+([] if price else ['MISSING_PRICE_DATA'])}
            candidates.append(candidate)
        if not candidates: exceptions.append('NO_ELIGIBLE_STOCK')
        # Choices are keyed by the stable JSON group key, never silently choose among alternatives.
        key=dumps({'type':code,'grade':g['grade'],'dimensions':d}); choice=choices.get(key); selected=None
        if choice is not None:
            selected=next((x for x in candidates if x['stock_id']==choice),None)
            if selected is None: exceptions.append('INVALID_STOCK_SELECTION')
        elif len(candidates)==1: selected=candidates[0]
        elif len(candidates)>1: exceptions.append('AMBIGUOUS_STOCK_SELECTION')
        result.append({**g,'group_key':key,'alternatives':candidates,'selected':selected,'procurement_exceptions':exceptions,'limitation':'Area/length totals only; cutting feasibility and reusable excess are not guaranteed.'})
    return result
@result
def bom_procurement_calculate(project_id=None, choices=None, as_of=None):
    day=as_of or date.today().isoformat(); date.fromisoformat(day)
    with db() as c:
        p=project(c,project_id); groups=calculate_internal(c,p['id'],day); data=procurement_internal(c,p['id'],groups,choices or {}); rid=save_run(c,p['id'],'procurement',data); return {'run_id':rid,'as_of':day,'groups':data}
@result
def bom_backup(target): backup(dbpath(),target); return {'backup':str(target)}
@result
def bom_restore(source, confirm=False):
    if confirm is not True: raise ValueError('Explicit confirm=True required; restore replaces current database')
    restore(dbpath(),source); return {'restored_from':str(source)}

def report_data(c,pid,choices,day):
    p=dict(project(c,pid)); gs=calculate_internal(c,pid,day); proc=procurement_internal(c,pid,gs,choices)
    summary=[{'project_id':pid,'name':p['name'],'created_at':p['created_at'],'updated_at':p['updated_at'],'as_of':day,'group_count':len(gs),'note':'Purchasing quantities are aggregate area/length estimates only; no cutting or nesting feasibility is established.'}]
    details=[]; procurement=[]; weights={}; prices={}; exceptions=[]
    for g in proc:
        details.append({k:g[k] for k in ('type','grade','dimensions','quantity','required_measure','measure_unit','required_weight_kg','required_cost','currency','parts')})
        if g['weight_reference']: weights[g['weight_reference']['id']]=g['weight_reference']
        if g['price_reference']: prices[g['price_reference']['id']]=g['price_reference']
        for ex in g['procurement_exceptions']: exceptions.append({'type':g['type'],'grade':g['grade'],'dimensions':g['dimensions'],'exception':ex})
        for x in g['alternatives']:
            if x['weight_reference']: weights[x['weight_reference']['id']]=x['weight_reference']
            for ex in x['exceptions']: exceptions.append({'type':g['type'],'grade':g['grade'],'dimensions':g['dimensions'],'stock_id':x['stock_id'],'exception':ex})
            procurement.append({'type':g['type'],'grade':g['grade'],'dimensions':g['dimensions'],'stock_id':x['stock_id'],'stock_dimensions_mm':x['stock_dimensions_mm'],'status':'SELECTED' if g['selected'] and g['selected']['stock_id']==x['stock_id'] else 'ALTERNATIVE NOT SELECTED','required_quantity':g['quantity'],'required_measure':g['required_measure'],'measure_unit':g['measure_unit'],'purchase_quantity':x['purchase_quantity'],'purchased_measure':x['purchased_measure'],'excess_measure':x['excess_measure'],'unit_weight':x['unit_weight'],'unit_weight_unit':x['unit_weight_unit'],'total_purchase_weight_kg':x['purchase_weight_kg'],'price_per_kg':x['price_per_kg'],'total_purchase_price':x['purchase_cost'],'currency':x['currency']})
    for imported in c.execute('SELECT id,filename,summary FROM imports WHERE project_id=? ORDER BY id',(pid,)):
        summary_import=json.loads(imported['summary'])
        for item in summary_import.get('invalid',[]): exceptions.append({'exception':'IMPORT_INVALID_ROW','import_id':imported['id'],'filename':imported['filename'],'row':item['row'],'reason':item['reason'],'original_data':item['data']})
        for item in summary_import.get('potential_duplicates',[]): exceptions.append({'exception':'IMPORT_POTENTIAL_DUPLICATE','import_id':imported['id'],'filename':imported['filename'],'row':item['row'],'matching_part_ids':item['matching_part_ids']})
    return {'Project Summary':summary,'Detailed BOM':details,'Procurement List':procurement,'Part Register':[unpack_part(r) for r in c.execute('SELECT * FROM parts WHERE project_id=?',(pid,))], 'Weight Database References':list(weights.values()),'Material Pricing':list(prices.values()),'Exceptions and Validation':exceptions}
@result
def bom_report(project_id=None, choices=None, as_of=None):
    day=as_of or date.today().isoformat(); date.fromisoformat(day)
    with db() as c:
        p=project(c,project_id); return report_data(c,p['id'],choices or {},day)
@result
def bom_project_export(path, project_id=None, choices=None, as_of=None):
    import pandas as pd
    path=Path(path)
    if path.exists(): raise ValueError('Export target already exists')
    if path.suffix.lower() not in ('.xlsx','.csv'): raise ValueError('Export path must end in .xlsx or .csv')
    day=as_of or date.today().isoformat(); date.fromisoformat(day)
    with db() as c:
        p=project(c,project_id); data=report_data(c,p['id'],choices or {},day)
        def clean(rows): return [{k:dumps(v) if isinstance(v,(dict,list)) else v for k,v in row.items()} for row in rows]
        if path.suffix.lower()=='.xlsx':
            with pd.ExcelWriter(path,engine='openpyxl') as writer:
                for name, items in data.items():
                    pd.DataFrame(clean(items)).to_excel(writer,sheet_name=name,index=False)
                    ws=writer.sheets[name]; ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
        else:
            # Single CSV holds all report sections with a section discriminator.
            flattened=[{'report_section':name,**row} for name,items in data.items() for row in clean(items)]
            pd.DataFrame(flattened).to_csv(path,index=False)
        audit(c,p['id'],'export',{'path':str(path),'as_of':day}); return {'path':str(path),'sections':list(data)}

def sync_project_files():
    from .json_sync import sync
    return sync(dbpath())

@result
def bom_sync_project_json():
    """Rebuild JSON snapshots after a failed sync or direct database restore."""
    return sync_project_files()

@result
def bom_density_manage(action, record=None, record_id=None):
    """List/add/edit/remove reference-only material densities; units are kg/m3."""
    with db() as c:
        if action=='list': return rows(c.execute('SELECT * FROM material_densities ORDER BY id'))
        if action=='remove':
            old=c.execute('SELECT * FROM material_densities WHERE id=?',(record_id,)).fetchone()
            if not old: raise ValueError('Density record not found')
            c.execute('DELETE FROM material_densities WHERE id=?',(record_id,)); audit(c,None,'density_remove',dict(old)); return {'removed':record_id}
        if action not in ('add','edit'): raise ValueError('Action must be list, add, edit, or remove')
        r=record or {}; material=str(r.get('material','')).strip(); grade=str(r.get('grade','')).strip(); source=str(r.get('source','')).strip(); version=str(r.get('version','')).strip(); unit=r.get('unit','kg/m3')
        if not material or not source or not version: raise ValueError('material, source, and version are required')
        if unit not in ('kg/m3','kg/m³'): raise ValueError('Density unit must be kg/m3')
        value=fmt(decimal(r.get('density'),'density')); t=now(); args=(material,grade,value,'kg/m3',source,version)
        if action=='add': record_id=c.execute('INSERT INTO material_densities(material,grade,density,unit,source,version,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)',args+(t,t)).lastrowid
        else:
            if not c.execute('UPDATE material_densities SET material=?,grade=?,density=?,unit=?,source=?,version=?,updated_at=? WHERE id=?',args+(t,record_id)).rowcount: raise ValueError('Density record not found')
        audit(c,None,'density_'+action,{'id':record_id,'record':r}); return dict(c.execute('SELECT * FROM material_densities WHERE id=?',(record_id,)).fetchone())

@result
def bom_default_weight_catalog():
    """List historical ISO reference values; these are NOT active calculation records."""
    with db() as c: return [dict(r,dimensions=json.loads(r['dimensions'])) for r in c.execute('SELECT * FROM default_weight_catalog ORDER BY id')]

@result
def bom_catalog_activate(catalog_id, grade, confirm_historical=False):
    """Explicitly approve a historical nominal value for one grade; never overwrites."""
    if confirm_historical is not True: raise ValueError('Explicit confirm_historical=True required after confirming the historical standard and applicability')
    grade=str(grade or '').strip()
    if not grade: raise ValueError('An explicit material grade is required')
    with db() as c:
        entry=c.execute('SELECT * FROM default_weight_catalog WHERE id=?',(catalog_id,)).fetchone()
        if not entry: raise ValueError('Catalogue entry not found')
        t=now(); source=entry['source']+'; explicitly assigned grade '+grade+' by user; verify applicable geometry and edition'
        rid=c.execute('INSERT INTO material_weights(type,grade,dimensions,unit_weight,unit,source,version,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)',(entry['type'],grade,entry['dimensions'],entry['unit_weight'],entry['unit'],source,entry['version'],t,t)).lastrowid
        audit(c,None,'catalog_activate',{'catalog_id':catalog_id,'grade':grade,'weight_id':rid,'historical_confirmed':True})
        return dict(c.execute('SELECT * FROM material_weights WHERE id=?',(rid,)).fetchone())

@result
def bom_section_manage(action, record=None):
    """Add or list custom section schemas. Existing schemas cannot be changed in place."""
    with db() as c:
        if action=='list': return [{'code':r['code'],'name':r['name'],'dimensions':json.loads(r['schema_json']),'basis':'area' if is_area(r['code']) else 'length','built_in':r['code'] in BUILTIN_TYPES} for r in c.execute('SELECT * FROM material_types ORDER BY code')]
        if action!='add': raise ValueError('Action must be list or add; existing schemas cannot be changed in place')
        r=record or {}; code=str(r.get('code','')).upper().strip(); name=str(r.get('name','')).strip(); basis=r.get('basis'); fields=r.get('dimensions')
        if not re.fullmatch('[A-Z][A-Z0-9_]{0,15}',code) or not name: raise ValueError('Valid code and name required')
        if basis not in ('length','area'): raise ValueError('basis must be length or area')
        if not isinstance(fields,list) or not fields or any(not isinstance(f,str) or not re.fullmatch('[a-z][a-z0-9_]{0,39}',f) for f in fields): raise ValueError('dimensions must be a list of lowercase field names')
        if len(fields)!=len(set(fields)) or 'length' not in fields or (basis=='area' and 'width' not in fields): raise ValueError('Unique dimensions required, including length and, for area, width')
        if set(fields) & {'part_id','description','material','grade','type','quantity','unit','source'}: raise ValueError('Dimension names cannot conflict with part fields')
        if code in TYPES: raise ValueError('Section code already exists')
        c.execute('INSERT INTO custom_sections VALUES(?,?,?,?,?)',(code,name,dumps(fields),basis,now()))
        c.execute('INSERT INTO material_types VALUES(?,?,?)',(code,name,dumps(fields))); audit(c,None,'section_add',r)
        return {'code':code,'name':name,'dimensions':fields,'basis':basis}

@result
def bom_material_manage(action, record=None, record_id=None):
    """Manage a descriptive name/grade catalogue; it does not supply weights or prices."""
    with db() as c:
        if action=='list': return rows(c.execute('SELECT * FROM material_catalog ORDER BY name,grade'))
        if action=='remove':
            old=c.execute('SELECT * FROM material_catalog WHERE id=?',(record_id,)).fetchone()
            if not old: raise ValueError('Material catalogue entry not found')
            c.execute('DELETE FROM material_catalog WHERE id=?',(record_id,)); audit(c,None,'material_remove',dict(old)); return {'removed':record_id}
        if action not in ('add','edit'): raise ValueError('Action must be list, add, edit, or remove')
        r=record or {}; name=str(r.get('name','')).strip(); grade=str(r.get('grade','')).strip(); notes=str(r.get('notes','')).strip()
        if not name or not grade: raise ValueError('Material name and grade required')
        if action=='add': record_id=c.execute('INSERT INTO material_catalog(name,grade,notes) VALUES(?,?,?)',(name,grade,notes)).lastrowid
        elif not c.execute('UPDATE material_catalog SET name=?,grade=?,notes=? WHERE id=?',(name,grade,notes,record_id)).rowcount: raise ValueError('Material catalogue entry not found')
        audit(c,None,'material_'+action,{'id':record_id,'record':r}); return dict(c.execute('SELECT * FROM material_catalog WHERE id=?',(record_id,)).fetchone())


@result
def bom_project_update_settings(settings, project_id=None):
    """Merge approved project settings without changing existing values silently."""
    if not isinstance(settings,dict) or set(settings)-{'dimension_unit','section_thickness_defaults'}: raise ValueError('Unsupported project setting')
    if 'dimension_unit' in settings and settings['dimension_unit'] not in ('mm','m'): raise ValueError('dimension_unit must be mm or m')
    if 'section_thickness_defaults' in settings:
        defaults=settings['section_thickness_defaults']
        if not isinstance(defaults,dict): raise ValueError('Section defaults must be an object')
        for key,value in defaults.items():
            code,sep,size=key.partition(':')
            if not sep or code not in ('L','SHS'): raise ValueError('Invalid section default key')
            size=decimal(size,'size'); thick=decimal(value,'thickness')
            if thick >= size or (code=='SHS' and thick*2>=size): raise ValueError('Invalid thickness for section size')
    with db() as c:
        p=project(c,project_id); current=json.loads(p['settings']); current.update(settings)
        c.execute('UPDATE projects SET settings=?,updated_at=? WHERE id=?',(dumps(current),now(),p['id']))
        audit(c,p['id'],'settings_update',settings); return dict(project(c,p['id']))
