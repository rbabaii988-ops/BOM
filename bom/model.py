from decimal import Decimal, InvalidOperation
from .db import TYPES, dumps, is_area

def decimal(x, name='value', positive=True):
    try: n=Decimal(str(x).strip())
    except (InvalidOperation, ValueError): raise ValueError(f'{name} must be a number')
    if not n.is_finite() or (positive and n<=0): raise ValueError(f'{name} must be finite and positive')
    return n
def fmt(n):
    n=Decimal(n)
    return format(n.normalize(), 'f') if n else '0'
def dimensions(code, raw, unit='mm', complete=True):
    if code not in TYPES: raise ValueError('Unknown material type: '+str(code))
    if not isinstance(raw,dict): raise ValueError('dimensions must be an object')
    fields=TYPES[code][1]; required=fields if complete else [f for f in fields if f!='length' and not (is_area(code) and f=='width')]
    if set(raw)-set(fields): raise ValueError('Unexpected dimensions: '+', '.join(sorted(set(raw)-set(fields))))
    if set(raw)!=set(required): raise ValueError('Required dimensions: '+', '.join(required))
    if unit not in ('mm','m'): raise ValueError('Dimension unit must be mm or m')
    d={k:decimal(raw[k], k)*(1000 if unit=='m' else 1) for k in required}
    if code=='P' and d['wall_thickness']*2>=d['outer_diameter']: raise ValueError('Pipe wall thickness must be less than half the outer diameter')
    if code in ('SHS','RHS') and d['wall_thickness']*2>=min(d['width'],d['height']): raise ValueError('Wall thickness must be less than half width and height')
    if code=='L' and d['thickness']>=min(d['leg_a'],d['leg_b']): raise ValueError('Thickness must be less than both legs')
    if code in ('H','CH') and (d['flange_thickness']*2>=d['height'] or d['web_thickness']>=d['flange_width']): raise ValueError('Invalid flange or web thickness')
    if code=='TS' and (d['flange_thickness']>=d['height'] or d['web_thickness']>=d['flange_width']): raise ValueError('Invalid T-section flange or web thickness')
    return {k:fmt(v) for k,v in d.items()}
def profile(code,d): return {k:v for k,v in d.items() if k!='length' and not (is_area(code) and k=='width')}
def validate_part(p):
    for f in ('part_id','description','material','grade','type','quantity','dimensions'):
        if f not in p or p[f] is None or (isinstance(p[f],str) and not p[f].strip()): raise ValueError('Missing '+f)
    code=str(p['type']).strip().upper(); q=decimal(p['quantity'],'quantity')
    if q!=q.to_integral_value(): raise ValueError('quantity must be a positive whole number')
    unit=str(p.get('unit','mm')).lower().strip(); d=dimensions(code,p['dimensions'],unit)
    return dict(part_id=str(p['part_id']).strip(),description=str(p['description']).strip(),material=str(p['material']).strip(),grade=str(p['grade']).strip(),type=code,quantity=int(q),dimensions=d,unit='mm',source=str(p.get('source','') or ''))
