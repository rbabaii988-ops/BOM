"""Explicit, deterministic command grammar; no LLM or implicit dimension conversion."""
import shlex, json, re
from . import api
from .model import decimal, fmt

def error(message): return {'success':False,'data':None,'errors':[message],'warnings':[]}
def intent(category,label): return {'success':True,'data':{'action':'open_tool','category':category,'label':label},'errors':[],'warnings':[]}

def tokenize(text):
    """Commas, whitespace, underscores and hyphens are delimiters outside quotes."""
    text=text.strip()
    if text.startswith('/'): raise ValueError('Commands do not use /; type help for examples.')
    if not text: raise ValueError('Enter a command; type help for examples.')
    # Reject clearly signed inputs; interpreting these as positive would change dimensions.
    outside=[]; quote=None; escaped=False
    for char in text:
        if escaped: escaped=False; outside.append('X'); continue
        if char=='\\' and quote=='"': escaped=True; outside.append('X'); continue
        if quote:
            if char==quote: quote=None
            outside.append('X'); continue
        if char in ("'",'"'): quote=char; outside.append('X')
        else: outside.append(char)
    if re.search(r'\d[eE]-\d', ''.join(outside)): raise ValueError('Scientific notation with a negative exponent is not supported; use a decimal value.')
    if re.search(r'(?:^|[\s,_-])-\d', ''.join(outside)):
        raise ValueError('Negative numbers are invalid; use positive dimensions and quantities.')
    # Repeated or trailing commas usually indicate a missing value, never silently omit it.
    if re.search(r',\s*,|,\s*$', ''.join(outside)): raise ValueError('Empty comma-separated field is not allowed.')
    lexer=shlex.shlex(text,posix=True); lexer.whitespace+=',_-'; lexer.whitespace_split=True; lexer.commenters=''
    tokens=list(lexer)
    if not tokens or not all(tokens): raise ValueError('Empty command fields are not allowed.')
    return tokens

def run_command(text):
    try: tokens=tokenize(text)
    except ValueError as e: return error('Command syntax error: '+str(e))
    name=tokens[0].lower()
    args=[x.lower() for x in tokens[1:]]
    if name=='help' and not args:
        return {'success':True,'data':{'projects':'pr | pr n | pr ID s | pr ID del | pr ID reset | pr ID stop', 'parts':'parts [search] | part add | part edit | part del | import', 'engineering':'types | section | weight | material | density | price | stock | calc | proc | report | export', 'system':'unit mm | unit m | backup | restore | sync', 'sheet':'S thickness length width quantity [material grade]', 'defaults':'Steel / ST37; set project unit before command entry; no weights or prices are assumed.'},'errors':[],'warnings':[]}
    if name in ('pr','proj','project','projects'):
        if not args or args==['l']: return api.bom_project_list()
        if args in (['n'],['new']): return intent('Projects','Create project')
        if args in (['open'],['s']): return intent('Projects','Open / continue project')
        if len(args)==2 and args[0].isdigit():
            pid=int(args[0]); action=args[1]
            if action in ('s','start','open'): return api.bom_project_start(pid)
            if action in ('stop',): return api.bom_project_stop(pid)
            if action in ('del','delete','remove','reset'): return {'success':True,'data':{'action':'confirm_project','project_id':pid,'operation':'reset' if action=='reset' else 'remove'},'errors':[],'warnings':[]}
        return error('Project syntax: pr | pr n | pr ID s | pr ID del | pr ID reset | pr ID stop')
    if name=='types' and not args: return api.bom_material_type_list()
    if name in ('part','parts'):
        if args in (['add'],['new'],['n']): return intent('Parts','Add part')
        if args in (['edit'],['e']): return intent('Parts','Edit part')
        if args in (['del'],['delete'],['remove']): return intent('Parts','Remove part')
        if args in (['import'],): return intent('Parts','Import CSV / XLSX')
        search=tokens[1:]
        if search and search[0].lower()=='l': search=search[1:]
        result=api.bom_part_list()
        if result['success'] and search:
            normal=lambda x:re.sub(r'[\s,_-]+',' ',x.casefold())
            term=normal(' '.join(search)); result['data']=[p for p in result['data'] if term in normal(json.dumps(p,ensure_ascii=False))]
        return result
    if name=='unit' and len(args)==1: return api.bom_project_update_settings({'dimension_unit':args[0]})
    if name=='default':
        if len(tokens)!=4 or tokens[1].upper() not in ('L','SHS'): return error('Syntax: default L|SHS size thickness, in project units.')
        projects=api.bom_project_list()
        if not projects['success']: return projects
        active=next ( (p for p in projects['data'] if p['active']), None)
        if not active: return error('Open a project first.')
        settings=json.loads(active['settings']); unit=settings.get('dimension_unit')
        if unit not in ('mm','m'): return error('Set project unit first.')
        try:
            scale=1000 if unit=='m' else 1; size=decimal(tokens[2],'size')*scale; thickness=decimal(tokens[3],'thickness')*scale
            code=tokens[1].upper()
            if thickness>=size or (code=='SHS' and thickness*2>=size): raise ValueError('Invalid thickness for section size')
            defaults=dict(settings.get('section_thickness_defaults',{})); defaults[code+':'+fmt(size)]=fmt(thickness)
            return api.bom_project_update_settings({'section_thickness_defaults':defaults},active['id'])
        except (ValueError,TypeError) as e: return error(str(e))
    if name in ('mat','material','materials','density','section','weight','price','stock'):
        group={'mat':'Materials','material':'Materials','materials':'Materials','density':'Materials','section':'Sections','weight':'Sections','price':'Prices & stock','stock':'Prices & stock'}[name]
        what={'mat':'material','material':'material','materials':'material','density':'density','section':'section','weight':'weight record','price':'price','stock':'stock size'}[name]
        action=args[0] if args else 'list'
        verb={'l':'List','list':'List','n':'Add','new':'Add','add':'Add','e':'Edit','edit':'Edit','del':'Remove','delete':'Remove','remove':'Remove','enable':'Enable','disable':'Disable'}.get(action)
        if name=='stock' and action=='select' and len(args)==1: return intent('Reports','Select stock alternatives')
        if len(args)>1 or not verb: return error('Syntax: '+name+' list | add | edit | del')
        label=verb+' '+what
        overrides={('section','List'):'List section types',('section','Add'):'Add custom section',('weight','List'):'List weight records',('density','List'):'List densities',('price','List'):'List prices',('stock','List'):'List stock sizes',('mat','List'):'List material catalogue',('material','List'):'List material catalogue',('materials','List'):'List material catalogue'}
        return intent(group,overrides.get((name,verb),label))
    quick={'iso':('Sections','Historical ISO catalogue'),'import':('Parts','Import CSV / XLSX'),'calc':('Reports','Calculate requirements'),'proc':('Reports','Calculate procurement'),'report':('Reports','View report'),'export':('Reports','Export XLSX / CSV'),'backup':('Settings','Backup database'),'restore':('Settings','Restore backup'),'sync':('Settings','Sync project JSON')}
    if name in quick and not args: return intent(*quick[name])
    r=api.bom_material_type_list()
    if not r['success']: return r
    code=tokens[0].upper(); entry=next((x for x in r['data'] if x['code']==code),None)
    if not entry: return error('Unknown command or type. Type help or types.')
    projects=api.bom_project_list()
    if not projects['success']: return projects
    active=next((p for p in projects['data'] if p['active']),None)
    if not active: return error('Open a project before adding parts.')
    unit=json.loads(active['settings']).get('dimension_unit')
    if unit not in ('mm','m'): return error('Project dimension unit is not set. Enter unit mm or unit m first.')
    if code in ('L','SHS') and len(tokens) in (4,5):
        try:
            size=decimal(tokens[1],'size'); scale=1000 if unit=='m' else 1
            if len(tokens)==4:
                key=code+':'+fmt(size*scale); defaults=json.loads(active['settings']).get('section_thickness_defaults',{})
                if key not in defaults: return error(f'No project thickness default for {code} {tokens[1]}. Set default {code} {tokens[1]} THICKNESS, or enter {code} size thickness length quantity.')
                thickness=fmt(decimal(defaults[key],'default thickness')/scale); length,qty=tokens[2:4]
            else: thickness,length,qty=tokens[2:5]
            dims={'leg_a':tokens[1],'leg_b':tokens[1],'thickness':thickness,'length':length} if code=='L' else {'width':tokens[1],'height':tokens[1],'wall_thickness':thickness,'length':length}
            return api.bom_part_add_auto({'description':entry['name'],'material':'Steel','grade':'ST37','type':code,'quantity':qty,'dimensions':dims,'unit':unit,'source':'command bar'},active['id'])
        except (ValueError,TypeError) as e: return error(str(e))
    fields=entry['dimensions']; fields=['thickness','length','width'] if code=='S' else fields
    n=len(fields)
    if len(tokens) not in (n+2,n+4): return error(f'{code} expects: '+', '.join(fields)+', quantity, optionally material and grade; type types to see all schemas.')
    dimensions=dict(zip(fields,tokens[1:1+n])); qty=tokens[1+n]
    material,grade=(tokens[n+2:n+4] if len(tokens)==n+4 else ('Steel','ST37'))
    part={'description':entry['name'],'material':material,'grade':grade,'type':code,'quantity':qty,'dimensions':dimensions,'unit':unit,'source':'command bar'}
    return api.bom_part_add_auto(part,active['id'])


def preview(text, types, active=None, projects=None):
    """Describe command grammar and typed parameters without executing anything."""
    if not text.strip(): return 'Enter a command • help | pr | pr n | pr 1 s | parts | S 10 192 165 2'
    try: tokens=tokenize(text)
    except ValueError as e: return str(e)
    name=tokens[0].lower()
    if name in ('pr','proj','project','projects'):
        syntax='PROJECTS: pr = list | pr n = new | pr ID s = open | pr ID del = delete (confirmation) | pr ID reset | pr ID stop'
        if len(tokens)>1 and tokens[1].isdigit():
            row=next((p for p in projects or [] if p['id']==int(tokens[1])),None)
            syntax+=' • Target: '+(f"{row['name']} (#{row['id']})" if row else 'project ID not found')
        return syntax
    if name in ('part','parts'): return 'PARTS: parts [search] | part add | part edit | part del | import'
    if name=='default': return 'DEFAULT: default L|SHS size thickness — configure per-project thickness in project units.'
    if name=='unit': return 'UNIT: unit mm or unit m — sets the active project dimension unit.'
    if name in ('mat','material','materials','density','section','weight','price','stock'): return name.upper()+': list | add | edit | del (stock also supports enable, disable, select)'
    entry=next((e for e in types if e['code'].lower()==name),None)
    if entry:
        fields=['thickness','length','width'] if entry['code']=='S' else entry['dimensions']
        syntax=(entry['code']+' size [thickness] length quantity • or full dimensions') if entry['code'] in ('L','SHS') else entry['code']+' '+ ' '.join(fields)+' quantity [material grade]'
        values=tokens[1:]; labels=fields+['quantity','material','grade']; entered=' | '.join(f'{k}={v}' for k,v in zip(labels,values))
        unit=json.loads(active['settings']).get('dimension_unit','NOT SET') if active else 'NO PROJECT'
        optional=values[len(fields)+1:]
        material=f'{optional[0]} / {optional[1]}' if len(optional)>=2 else ('material/grade incomplete' if optional else 'default Steel / ST37')
        return f'{syntax} • {entered} • unit={unit} • {material} • review values before Enter'
    return 'Commands: help | pr | parts | types | calc | proc | stock select | report | export | backup'
