"""Interactive terminal UI. All engineering and persistence is delegated to bom.api."""
import json
import csv, io
from decimal import Decimal, InvalidOperation
from textual.app import App, ComposeResult
from textual import events
from textual.message import Message
from textual.containers import Horizontal, HorizontalScroll, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.suggester import SuggestFromList
from textual.widgets import Button, Collapsible, DataTable, Footer, Input, Label, Select, Static, TextArea
from . import api
from .commands import run_command, tokenize, preview
from .screens import Confirm, PartPicker, PartForm, ImportReview, ProcurementPicker, ExportDialog, ExportReview
from .workspace import ResizeHandle, RowContext

# name, API, fields (name, type, required, hint)
F=lambda n,t='text',req=True,h='':(n,t,req,h)
ACTIONS={
 'Projects':[
  ('List projects','bom_project_list',[]),('Create project','bom_project_add',[F('name')]),('Open / continue project','bom_project_start',[]),('Stop project','bom_project_stop',[F('project_id','int',False,'blank = active project')]),('Reset project','bom_project_reset',[F('project_id','int',False)]),('Remove project','bom_project_remove',[F('project_id','int')])],
 'Parts':[
  ('List parts','bom_part_list',[]),('Add part','bom_part_add_auto',[F('description'),F('material'),F('grade'),F('type','text',True,'e.g. RHS, S, TS — ID is generated automatically'),F('quantity','int'),F('dimensions','json',True,'e.g. {"diameter":20,"length":1000}'),F('unit','text',False,'mm (default) or m'),F('source','text',False)]),('Edit part','bom_part_edit',[F('part_id'),F('changes','json',True,'e.g. {"quantity":3}')]),('Remove part','bom_part_remove',[F('part_id')]),('Import CSV / XLSX','bom_part_import',[F('file','text',True,'Full file path'),F('column_map','json',False,'Only if headers need clarification')])],
 'Materials':[
  ('List material catalogue','bom_material_manage',[F('action','fixed_list',False)]),('Add material','bom_material_manage',[F('name'),F('grade'),F('notes','text',False)]),('Edit material','bom_material_manage',[F('record_id','int'),F('name'),F('grade'),F('notes','text',False)]),('Remove material','bom_material_manage',[F('record_id','int')]),('List densities','bom_density_manage',[F('action','fixed_list',False)]),('Add density','bom_density_manage',[F('material'),F('grade','text',False),F('density'),F('unit','text',False,'kg/m3'),F('source'),F('version')]),('Edit density','bom_density_manage',[F('record_id','int'),F('material'),F('grade','text',False),F('density'),F('unit','text',False,'kg/m3'),F('source'),F('version')]),('Remove density','bom_density_manage',[F('record_id','int')])],
 'Sections':[
  ('List section types','bom_section_manage',[F('action','fixed_list',False)]),('Add custom section','bom_section_manage',[F('code','text',True,'e.g. CUSTOM'),F('name'),F('basis','text',True,'length or area'),F('dimensions','json',True,'e.g. ["width","thickness","length"]')]),('List weight records','bom_weight_table_manage',[F('action','fixed_list',False)]),('Add weight record','bom_weight_table_manage',[F('type'),F('grade'),F('dimensions','json',True,'Cross section only; kg/piece requires full size'),F('unit_weight'),F('unit','text',True,'kg/m, kg/m2 or kg/piece'),F('source'),F('version')]),('Edit weight record','bom_weight_table_manage',[F('record_id','int'),F('type'),F('grade'),F('dimensions','json'),F('unit_weight'),F('unit'),F('source'),F('version')]),('Remove weight record','bom_weight_table_manage',[F('record_id','int')]),('Historical ISO catalogue','bom_default_weight_catalog',[])],
 'Prices & stock':[
  ('List prices','bom_price_manage',[F('action','fixed_list',False)]),('Add price','bom_price_manage',[F('type'),F('grade'),F('dimensions','json',False,'Optional cross-section override'),F('price'),F('currency','text',True,'Three letters e.g. GBP'),F('effective_date','text',True,'YYYY-MM-DD'),F('supplier','text',False)]),('Edit price','bom_price_manage',[F('record_id','int'),F('type'),F('grade'),F('dimensions','json',False),F('price'),F('currency'),F('effective_date'),F('supplier','text',False)]),('Remove price','bom_price_manage',[F('record_id','int')]),('List stock sizes','bom_stock_manage',[F('action','fixed_list',False),F('project_id','int',False)]),('Add stock size','bom_stock_manage',[F('project_id','int',False),F('type'),F('dimensions','json',True,'e.g. {"length":6000}'),F('enabled','bool',False,'true / false')]),('Edit stock size','bom_stock_manage',[F('record_id','int'),F('project_id','int',False),F('type'),F('dimensions','json'),F('enabled','bool',False,'true / false')]),('Enable stock size','bom_stock_manage',[F('record_id','int'),F('project_id','int',False)]),('Disable stock size','bom_stock_manage',[F('record_id','int'),F('project_id','int',False)]),('Remove stock size','bom_stock_manage',[F('record_id','int'),F('project_id','int',False)])],
 'Reports':[
  ('Select stock alternatives','select_stock',[]),('Calculate requirements','bom_calculate',[F('project_id','int',False),F('as_of','text',False,'YYYY-MM-DD')]),('Calculate procurement','bom_procurement_calculate',[F('project_id','int',False),F('choices','json',False,'group_key to stock_id mapping'),F('as_of','text',False)]),('View report','bom_report',[F('project_id','int',False),F('choices','json',False),F('as_of','text',False)]),('Export XLSX / CSV','bom_project_export',[F('path','text',True,'New file path ending .xlsx or .csv'),F('project_id','int',False),F('choices','json',False),F('as_of','text',False)])],
 'Settings':[
  ('Set project unit','set_project_unit',[F('dimension_unit','text',True,'mm or m')]),('Backup database','bom_backup',[F('target','text',True,'New backup file path')]),('Restore backup','bom_restore',[F('source','text',True,'Existing backup path'),F('confirm','confirm',True,'Type YES to replace the current database')]),('Sync project JSON','bom_sync_project_json',[])]}

class Form(ModalScreen):
    BINDINGS=[('escape','cancel_form','Cancel')]
    def action_cancel_form(self):
        if any(inp.value for inp in self.query('#fields Input')): self.app.push_screen(Confirm('Discard unsaved form input?'),lambda yes:self.dismiss(None) if yes else None)
        else: self.dismiss(None)
    CSS='''Form { align: center middle; } #dialog { width: 85%; height: 90%; border: round $accent; background: $surface; padding: 1 2; } #fields { height: 1fr; } .field-label { margin-top: 1; } #controls { height: 3; }'''
    def __init__(self,title,fields): super().__init__(); self.title_text=title; self.fields=fields
    def compose(self)->ComposeResult:
        with Vertical(id='dialog'):
            yield Label(self.title_text,classes='title')
            with VerticalScroll(id='fields'):
                for i,(name,typ,req,hint) in enumerate(self.fields):
                    if typ=='fixed_list': continue
                    yield Label(f'{name}'+(' *' if req else ' (optional)')+(f' — {hint}' if hint else ''),classes='field-label')
                    yield Input(id=f'field-{i}')
            with Horizontal(id='controls'):
                yield Button('Run',variant='success',id='submit'); yield Button('Cancel',id='cancel')
            yield Static('',id='form-error')
    def on_mount(self):
        inputs=list(self.query('#fields Input'))
        if inputs: inputs[0].focus()
    def on_input_submitted(self,event: Input.Submitted):
        ids=[f'field-{i}' for i,(_,typ,_,_) in enumerate(self.fields) if typ!='fixed_list']
        index=ids.index(event.input.id)
        if index+1<len(ids): self.query_one('#'+ids[index+1],Input).focus()
        else: self.query_one('#submit',Button).press()
        event.stop()
    def on_button_pressed(self,event):
        if event.button.id=='cancel': self.action_cancel_form(); return
        if event.button.id!='submit': return
        out={}
        try:
            for i,(name,typ,req,hint) in enumerate(self.fields):
                if typ=='fixed_list': out[name]='list'; continue
                v=self.query_one(f'#field-{i}',Input).value.strip()
                if not v:
                    if req: raise ValueError(f'{name} is required')
                    continue
                if typ=='int': v=int(v)
                elif typ=='json': v=json.loads(v)
                elif typ=='bool':
                    if v.lower() not in ('true','false'): raise ValueError(name+' must be true or false')
                    v=v.lower()=='true'
                elif typ=='confirm':
                    if v!='YES': raise ValueError('Type YES exactly to confirm')
                    v=True
                out[name]=v
        except (ValueError,TypeError) as e: self.query_one('#form-error',Static).update(str(e)); return
        self.dismiss(out)

class ProjectChooser(ModalScreen):
    BINDINGS=[('escape','cancel_project','Cancel')]
    def action_cancel_project(self): self.dismiss(None)
    CSS = """ProjectChooser { align: center middle; } #choose-dialog { width: 70%; height: 13; border: round $accent; background: $surface; padding: 1 2; } #project-select { width: 100%; } #choose-controls { height: 3; margin-top: 1; }"""
    def __init__(self,projects): super().__init__(); self.projects=projects
    def compose(self)->ComposeResult:
        with Vertical(id='choose-dialog'):
            yield Label('Open / continue a project')
            yield Select([(f"{p['name']}  (ID {p['id']})"+(' • active' if p['active'] else ''),p['id']) for p in self.projects],prompt='Select a project',id='project-select')
            with Horizontal(id='choose-controls'):
                yield Button('Open project',variant='success',id='open-project'); yield Button('Cancel',id='cancel-project')
            yield Static('',id='choose-error')
    def on_select_changed(self,event: Select.Changed):
        if event.value is not Select.BLANK: self.query_one('#open-project',Button).focus()
    def on_button_pressed(self,event):
        if event.button.id=='cancel-project': self.dismiss(None)
        elif event.button.id=='open-project':
            val=self.query_one('#project-select',Select).value
            if val is Select.BLANK: self.query_one('#choose-error',Static).update('Choose a project first.')
            else: self.dismiss(val)

class PartTable(DataTable):
    """A DataTable that reports real double-clicks without changing single-click behavior."""
    class DoubleClicked(Message):
        def __init__(self,row_key): super().__init__(); self.row_key=row_key
    class ContextRequested(Message):
        def __init__(self,row_key): super().__init__(); self.row_key=row_key
    class MarkRequested(Message):
        def __init__(self,row_key): super().__init__(); self.row_key=row_key
    BINDINGS=DataTable.BINDINGS+[('space','mark_row','Mark row')]
    def action_mark_row(self):
        if 0<=self.cursor_row<len(self.ordered_rows): self.post_message(self.MarkRequested(self.ordered_rows[self.cursor_row].key))
    async def _on_click(self,event: events.Click):
        row=event.style.meta.get('row')
        if event.button==1 and event.ctrl and isinstance(row,int) and 0<=row<len(self.ordered_rows):
            self.post_message(self.MarkRequested(self.ordered_rows[row].key)); event.stop(); return
        if event.button==3 and isinstance(row,int) and 0<=row<len(self.ordered_rows):
            self.post_message(self.ContextRequested(self.ordered_rows[row].key)); event.stop(); return
        if event.button==1 and event.chain==2 and isinstance(row,int) and 0<=row<len(self.ordered_rows):
            self.post_message(self.DoubleClicked(self.ordered_rows[row].key))
        await super()._on_click(event)

class BomApp(App):
    TITLE='BOM  •  Materials & Procurement'
    SUB_TITLE='Local project workspace'
    CSS="""
    Screen { background: #101725; color: #dce8f8; }
    #toolbar { height: 3; background: #17243a; border-bottom: solid #314863; }
    #toolbar Button { width: auto; min-width: 0; height: 2; margin: 0; padding: 0 1; border: none; background: #17243a; color: #a7bbd2; }
    #toolbar Button.active { color: #75d8ff; background: #244870; text-style: bold; }
    #layout { height: 1fr; }
    #sidebar { width: 29; min-width: 18; max-width: 58; background: #17243a; padding: 0 1; }
    #panel-title { height: 1; color: #70d6ff; text-style: bold; }
    #actions { height: 3; background: #1b2e46; } 
    #actions Button { width: auto; min-width: 0; height: 2; min-height: 2; border: none; padding: 0 1; margin: 0; content-align: left middle; background: #17243a; color: #c8d9ed; }
    #actions Button:hover { background: #294b70; color: #ffffff; }
    #properties { height: 1fr; }
    #property-fields { height: 1fr; }
    #property-fields Input { height: 3; }
    #property-fields Label { height: 1; }
    #save-properties { width: 100%; height: 3; }
    #selected-properties { height: auto; color: #adc8e1; }
    #resize-handle { width: 1; height: 1fr; color: #38506e; background: #101725; }
    #main { width: 1fr; height: 1fr; padding: 0 1; }
    #heading { height: 1; color: #70d6ff; text-style: bold; }
    #grid-filter { height: 3; border: none; background: #17243a; }
    #output-label { height: 1; color: #f9d77e; }
    #table { height: 1fr; display: none; border: solid #314863; }
    #output { height: 6; border: solid #314863; }
    #note { height: 1; color: #9aabc1; }
    #command-help { height: 1; color: #f9d77e; padding: 0 1; }
    #command { height: 3; border: solid #4f8fba; }
    #statusbar { height: 1; background: #1b2e46; color: #b8cbe0; }
    #active-project, #dashboard { height: 0; display: none; }
    """
    BINDINGS=[('q','quit','Quit'),('1','projects','Projects'),('2','parts','Parts'),('3','materials','Materials'),('4','sections','Sections'),('5','pricing','Prices'),('6','reports','Reports'),('7','settings','Settings'),('f6','toggle_sidebar','Panel'),('f7','maximize','Maximize'),('f8','narrow_sidebar','Narrow'),('f9','widen_sidebar','Widen'),('f5','toggle_raw','Results'),('ctrl+c','copy_row','Copy row'),('f2','quick_edit','Edit'),('f3','column_left','Column ←'),('f4','column_right','Column →'),('f10','column_narrow','Col −'),('f11','column_wide','Col +')]
    def compose(self)->ComposeResult:
        with HorizontalScroll(id='toolbar'):
            for i,category in enumerate(ACTIONS):
                icons=['▣','▤','◆','◈','£','▥','⚙']; title='Prices & Procurement' if category=='Prices & stock' else category
                yield Button(f'{icons[i]} {title}',id=f'nav-{i}')
        yield HorizontalScroll(id='actions')
        with Horizontal(id='layout'):
            with Vertical(id='sidebar'):
                yield Static('PROJECTS • TOOLS',id='panel-title')
                with Collapsible(title='Selection properties',collapsed=False,id='properties'):
                    yield Static('Select a part to edit its properties.',id='selected-properties')
                    with VerticalScroll(id='property-fields'):
                        for field in ('description','material','grade','quantity','dimensions','unit','source'):
                            yield Label(field)
                            yield Input(id='prop-'+field,disabled=True)
                        yield Button('Save properties',id='save-properties',disabled=True)
            yield ResizeHandle()
            with Vertical(id='main'):
                yield Static('PROJECTS',id='heading')
                yield Input(placeholder='Filter displayed records...',id='grid-filter')
                yield Static('RESULTS • Ready',id='output-label')
                yield PartTable(id='table', zebra_stripes=True, cursor_type='row')
                yield TextArea('',id='output',read_only=True,show_line_numbers=False)
                yield Static('Procurement totals are not cutting or nesting plans.',id='note')
        yield Static('Enter a command • help | pr | pr n | pr 1 s | parts | S 10 192 165 2',id='command-help')
        yield Input(placeholder='COMMAND > help   •   pr   •   parts   •   S 10 192 165 2',id='command', suggester=SuggestFromList(['help','pr','pr n','pr open','projects','parts','part add','part edit','part del','types','unit mm','unit m','import','section list','section add','weight list','weight add','material list','material add','density list','price list','stock list','stock select','calc','proc','report','export','backup','restore','sync'],case_sensitive=False))
        yield Static('No project open  |  Ready',id='statusbar')
        yield Footer()
    async def on_mount(self):
        self.stock_choices={}
        self.selected_part_id=None
        self.sidebar_width=29; self.sidebar_hidden=False; self.command_history=[]; self.history_index=0; self._all_table_rows=[]; self._sort_key=None; self._sort_reverse=False
        self.command_types=api.bom_material_type_list()['data'] or []
        await self.show_category('Projects')
        self.refresh_active()
        self.render_result(api.bom_project_list())
    def refresh_active(self):
        result=api.bom_project_list()
        self.active_project=next((p for p in result.get('data',[]) if p['active']),None) if result['success'] else None
        label=(f"OPEN: {self.active_project['name']} (#{self.active_project['id']})" if self.active_project else 'No project open')
        self.command_projects=result['data'] if result['success'] else []
        dashboard_text='' 
        if self.active_project:
            report=api.bom_report(self.active_project['id'],choices=getattr(self,'stock_choices',{}))
            if report['success']:
                data=report['data']; ex=data['Exceptions and Validation']
                missing_weights=sum(1 for x in ex if x.get('exception') in ('MISSING_WEIGHT_DATA','MISSING_PURCHASE_WEIGHT_DATA'))
                missing_prices=sum(1 for x in ex if x.get('exception')=='MISSING_PRICE_DATA')
                unresolved=sum(1 for x in ex if x.get('exception') in ('AMBIGUOUS_STOCK_SELECTION','NO_ELIGIBLE_STOCK','INVALID_STOCK_SELECTION'))
                dashboard_text=f"Parts: {len(data['Part Register'])} | Weight issues: {missing_weights} | Price issues: {missing_prices} | Stock issues: {unresolved}"
            else: dashboard_text='Dashboard unavailable'
        unit=json.loads(self.active_project['settings']).get('dimension_unit','not set') if self.active_project else 'not set'
        self.query_one('#statusbar',Static).update(f'{label} | {dashboard_text} | Units: {unit} | F6 panel  F7 maximize')
        return self.active_project
    async def show_category(self,category):
        if category in ('Parts','Reports') and not self.refresh_active():
            self.render_result({'success':False,'data':None,'errors':['Open a project before viewing or managing parts or project reports.'],'warnings':[]})
            return
        if category!='Parts':
            self.selected_part_id=None
            for field in ('description','material','grade','quantity','dimensions','unit','source'): self.query_one('#prop-'+field,Input).disabled=True
            self.query_one('#save-properties',Button).disabled=True
        self.category=category; self.query_one('#heading',Static).update(category.upper()); self.query_one('#panel-title',Static).update('SELECTION • PROPERTIES')
        for i,name in enumerate(ACTIONS):
            button=self.query_one(f'#nav-{i}',Button); button.set_class(name==category,'active')
            if name==category: button.scroll_visible()
        box=self.query_one('#actions',HorizontalScroll)
        await box.remove_children()
        for idx,(label,_,_) in enumerate(ACTIONS[category]): await box.mount(Button(label,id=f'act-{idx}'))
        # Switching modules changes the central workspace, not only its label.
        self.query_one('#selected-properties',Static).update('Select a record to inspect its properties.')
        loaders={
            'Projects':lambda:api.bom_project_list(),
            'Parts':lambda:api.bom_part_list(),
            'Materials':lambda:api.bom_material_manage('list'),
            'Sections':lambda:api.bom_section_manage('list'),
            'Prices & stock':lambda:api.bom_price_manage('list'),
            'Reports':lambda:api.bom_report(choices=self.stock_choices),
            'Settings':lambda:{'success':True,'data':{'message':'Choose a settings tool from the left panel.'},'errors':[],'warnings':[]}}
        result=loaders[category](); self.render_result(result)
        if category=='Parts' and result['success'] and self.selected_part_id:
            selected=next((r for r in result['data'] if r['part_id']==self.selected_part_id),None)
            if selected: self.query_one('#selected-properties',Static).update('\n'.join(f'{k}: {v}' for k,v in selected.items()))
    def show_feedback(self,result):
        if not result.get('success'):
            title='FAILED'; details='; '.join(map(str,result.get('errors',[]))) or 'Operation failed.'; color='#ff7777'
        elif result.get('warnings'):
            title='SUCCESS WITH WARNINGS'; details='; '.join(map(str,result['warnings'])); color='#ffc15b'
        else:
            title='SUCCESS'; data=result.get('data'); details=''
            if isinstance(data,dict):
                if data.get('removed'): details='Removed '+str(data['removed'])
                elif data.get('part_id'): details='Saved '+str(data['part_id'])
            color='#7edfb6'
        self.query_one('#output-label',Static).update(title+' • Details below')
        self.query_one('#output-label',Static).styles.color=color
        self.query_one('#output',TextArea).text=title+(' • '+details if details else '')+'\n'+json.dumps(result,indent=2,ensure_ascii=False,default=str)

    def refresh_parts_feedback(self,result,pid):
        # Keep the last known grid on a failed refresh; never pretend stale data is current.
        listing=api.bom_part_list(pid)
        if listing['success']:
            self._all_table_rows=listing['data']
            keys=list(dict.fromkeys(k for row in self._all_table_rows for k in row))
            self._column_order=[k for k in self._column_order if k in keys]+[k for k in keys if k not in self._column_order]
            self._show_raw=False
            self.populate_table()
            if listing.get('warnings'):
                result=dict(result); result['warnings']=result.get('warnings',[])+listing['warnings']
        else:
            result=dict(result); result['warnings']=result.get('warnings',[])+['Part list refresh failed; the grid may be stale.']+listing.get('errors',[])
        self.show_feedback(result)

    def render_result(self,result):
        data=result.get('data')
        is_part_list=result.get('success') and isinstance(data,list) and all(isinstance(row,dict) and 'part_id' in row for row in data)
        if getattr(self,'category',None)=='Parts' and not is_part_list:
            self.show_feedback(result); return
        table=self.query_one('#table',DataTable); table.clear(columns=True)
        data=result.get('data')
        status=self.query_one('#output-label',Static)
        if not result.get('success'): status.update('ERROR  •  See details below'); status.styles.color='#ff7777'
        elif result.get('warnings'): status.update('WARNING  •  Review before continuing'); status.styles.color='#ffc15b'
        else: status.update('RESULTS  •  Review exceptions and warnings'); status.styles.color='#7edfb6'
        if isinstance(data,dict) and isinstance(data.get('groups'),list):
            data=[{'type':g.get('type'),'grade':g.get('grade'),'dimensions':g.get('dimensions'),'required_qty':g.get('quantity'),'required_measure':g.get('required_measure'),'unit':g.get('measure_unit'),'required_kg':g.get('required_weight_kg'),'required_cost':g.get('required_cost'),'stock':(g.get('selected') or {}).get('stock_dimensions_mm'),'buy_qty':(g.get('selected') or {}).get('purchase_quantity'),'purchased':(g.get('selected') or {}).get('purchased_measure'),'excess':(g.get('selected') or {}).get('excess_measure'),'purchase_kg':(g.get('selected') or {}).get('purchase_weight_kg'),'purchase_cost':(g.get('selected') or {}).get('purchase_cost'),'exceptions':g.get('exceptions'),'procurement_exceptions':g.get('procurement_exceptions')} for g in data['groups']]
        self._all_table_rows=data if isinstance(data,list) and all(isinstance(row,dict) for row in data) else []
        self._sort_key=None; self._sort_reverse=False; self._marked=set()
        self._column_order=list(dict.fromkeys(k for row in self._all_table_rows for k in row)); self._column_widths={}; self._selected_column=None
        self.query_one('#grid-filter',Input).value=''
        self.query_one('#output',TextArea).text=json.dumps(result,indent=2,ensure_ascii=False,default=str)
        self._show_raw=not bool(self._all_table_rows) and self.category!='Parts'
        self.populate_table()

    def populate_table(self):
        table=self.query_one('#table',DataTable); table.clear(columns=True)
        term=self.query_one('#grid-filter',Input).value.casefold().strip()
        rows=[r for r in self._all_table_rows if not term or term in json.dumps(r,ensure_ascii=False,default=str).casefold()]
        if self._sort_key:
            def sort_value(row):
                value=row.get(self._sort_key)
                if value is None: return (2,'')
                try:
                    number=Decimal(str(value))
                    if number.is_finite(): return (0,number)
                except (InvalidOperation,ValueError): pass
                return (1,str(value).casefold())
            rows.sort(key=sort_value,reverse=self._sort_reverse)
        self._table_rows=rows
        if self.category=='Parts' and self.selected_part_id and not any(r.get('part_id')==self.selected_part_id for r in rows):
            self.selected_part_id=None
            for field in ('description','material','grade','quantity','dimensions','unit','source'): self.query_one('#prop-'+field,Input).disabled=True
            self.query_one('#save-properties',Button).disabled=True
            self.query_one('#selected-properties',Static).update('Select a record to inspect its properties.')
        if self._all_table_rows:
            columns=self._column_order
            for col in columns: table.add_column(col,key=col,width=self._column_widths.get(col))
            for i,row in enumerate(rows):
                vals=[str(row.get(k,''))[:120] for k in columns]
                if vals: vals[0]=('● ' if self.row_identity(row) in self._marked else '  ')+vals[0]
                table.add_row(*vals,key=str(i))
        table.styles.display='none' if self._show_raw or (not self._all_table_rows and self.category!='Parts') else 'block'
        self.query_one('#output',TextArea).styles.display='block'

    def row_identity(self,row): return json.dumps(row,sort_keys=True,ensure_ascii=False,default=str)
    def on_part_table_mark_requested(self,event: PartTable.MarkRequested):
        try: index=int(event.row_key.value); row=self._table_rows[index]
        except (ValueError,IndexError,AttributeError): return
        key=self.row_identity(row)
        if key in self._marked: self._marked.remove(key)
        else: self._marked.add(key)
        self.populate_table(); self.query_one('#table',DataTable).move_cursor(row=index,animate=False)
        self.query_one('#output-label',Static).update(f'{len(self._marked)} row(s) marked • Space / Ctrl-click to toggle • Ctrl+C to copy')

    def action_toggle_raw(self):
        if isinstance(self.screen,ModalScreen) or not self._all_table_rows: return
        self._show_raw=not self._show_raw; self.populate_table()
    def on_data_table_header_selected(self,event: DataTable.HeaderSelected):
        if event.data_table.screen is not self.screen: return
        key=str(event.column_key.value); self._selected_column=key
        self._sort_reverse=not self._sort_reverse if self._sort_key==key else False
        self._sort_key=key; self.populate_table()

    def change_column_width(self,delta):
        if isinstance(self.screen,ModalScreen): return
        key=self._selected_column
        if not key or key not in self._column_order: return
        table=self.query_one('#table',DataTable)
        try: current=next(c.width for c in table.ordered_columns if c.key.value==key)
        except StopIteration: return
        self._column_widths[key]=max(4,min(100,self._column_widths.get(key,current)+delta)); self.populate_table()
        self.query_one('#output-label',Static).update(f'Column {key} width: {self._column_widths[key]}')
    def move_column(self,delta):
        if isinstance(self.screen,ModalScreen): return
        key=self._selected_column
        if not key or key not in self._column_order: return
        i=self._column_order.index(key); j=max(0,min(len(self._column_order)-1,i+delta))
        self._column_order[i],self._column_order[j]=self._column_order[j],self._column_order[i]; self.populate_table()
        self.query_one('#output-label',Static).update(f'Column {key}: position {j+1}')
    def action_column_left(self): self.move_column(-1)
    def action_column_right(self): self.move_column(1)
    def action_column_narrow(self): self.change_column_width(-2)
    def action_column_wide(self): self.change_column_width(2)

    def on_data_table_row_selected(self,event: DataTable.RowSelected):
        if isinstance(self.screen,ModalScreen) or event.data_table.screen is not self.screen: return
        try: row=self._table_rows[int(event.row_key.value)]
        except (ValueError,IndexError,AttributeError): return
        screen=event.data_table.screen
        screen.query_one('#selected-properties',Static).update('Selected: '+str(row.get('part_id', 'record')))
        if self.category=='Parts' and 'part_id' in row:
            self.selected_part_id=row['part_id']
            self.load_properties(row)
            screen.query_one('#output-label',Static).update('SELECTED: '+str(self.selected_part_id)+' • Double-click or right-click to edit')

    def load_properties(self,row):
        for field in ('description','material','grade','quantity','dimensions','unit','source'):
            widget=self.query_one('#prop-'+field,Input)
            value=row.get(field,''); widget.value=json.dumps(value,ensure_ascii=False) if field=='dimensions' else str(value or '')
            widget.disabled=False
        self.query_one('#save-properties',Button).disabled=False

    def save_properties(self):
        active=self.refresh_active()
        if not active or not self.selected_part_id or self.category!='Parts': return
        try:
            values={field:self.query_one('#prop-'+field,Input).value for field in ('description','material','grade','quantity','dimensions','unit','source')}
            values['dimensions']=json.loads(values['dimensions'])
            result=api.bom_part_edit(self.selected_part_id,values,active['id'])
        except (ValueError,TypeError) as e:
            result={'success':False,'data':None,'errors':[str(e)],'warnings':[]}
        if result['success']:
            self.show_saved_part(result,active['id'])
            self.load_properties(result['data'])
        else:
            self.show_feedback(result)

    def on_part_table_context_requested(self,event: PartTable.ContextRequested):
        if self.category!='Parts': return
        try: row=self._table_rows[int(event.row_key.value)]
        except (ValueError,IndexError,AttributeError): return
        active=self.refresh_active(); part_id=row.get('part_id')
        if not active or not part_id: return
        result=api.bom_part_list(active['id'])
        if not result['success']: self.render_result(result); return
        part=next((p for p in result['data'] if p['part_id']==part_id),None)
        if part:
            pid=active['id']; self.push_screen(RowContext(part),lambda action:self.part_picked('bom_part_edit' if action=='edit' else 'bom_part_remove',part,pid) if action else None)

    def action_quick_edit(self):
        if isinstance(self.screen,ModalScreen) or self.category!='Parts': return
        table=self.query_one('#table',DataTable)
        if table.styles.display=='none' or not self._table_rows: return
        i=table.cursor_row
        if i<0 or i>=len(self._table_rows): return
        part_id=self._table_rows[i].get('part_id'); active=self.refresh_active()
        if not part_id or not active: return
        result=api.bom_part_list(active['id'])
        if not result['success']: self.render_result(result); return
        part=next((r for r in result['data'] if r['part_id']==part_id),None)
        if part: self.open_part_form(part)

    def action_copy_row(self):
        if isinstance(self.screen,ModalScreen): return
        table=self.query_one('#table',DataTable)
        if table.styles.display=='none' or not self._table_rows: return
        i=table.cursor_row
        if i<0 or i>=len(self._table_rows): return
        rows=[r for r in self._all_table_rows if self.row_identity(r) in self._marked] if self._marked else [self._table_rows[i]]
        columns=[k for k in self._column_order if any(k in r for r in rows)]
        output=io.StringIO(newline=''); writer=csv.writer(output,delimiter='\t',lineterminator='\n')
        writer.writerow(columns)
        for row in rows: writer.writerow([str(row.get(c,'')) for c in columns])
        self.copy_to_clipboard(output.getvalue())
        self.query_one('#output-label',Static).update(f'{len(rows)} row(s) sent to terminal clipboard • availability depends on terminal settings')

    def on_part_table_double_clicked(self,event: PartTable.DoubleClicked):
        if self.category!='Parts': return
        try: row=self._table_rows[int(event.row_key.value)]
        except (ValueError,IndexError,AttributeError): return
        part_id=row.get('part_id'); active=self.refresh_active()
        if not part_id or not active: return
        result=api.bom_part_list(active['id'])
        if not result['success']: self.render_result(result); return
        part=next((p for p in result['data'] if p['part_id']==part_id),None)
        if not part:
            self.render_result({'success':False,'data':None,'errors':['The selected part no longer exists in this project.'],'warnings':[]}); return
        self.selected_part_id=part_id; self.open_part_form(part)

    async def show_project_parts(self,pid,warnings=None):
        active=self.refresh_active()
        if not active or active['id']!=pid:
            self.render_result({'success':False,'data':None,'errors':['The active project changed; parts were not opened.'],'warnings':warnings or []}); return
        await self.show_category('Parts')
        result=api.bom_part_list(pid)
        result['warnings']=(warnings or [])+result.get('warnings',[])
        self.render_result(result)

    async def on_button_pressed(self,event):
        bid=event.button.id or ''
        if bid.startswith('nav-'): await self.show_category(list(ACTIONS)[int(bid[4:])]); return
        if bid=='save-properties':
            self.save_properties(); return
        if not bid.startswith('act-'): return
        label,fn,fields=ACTIONS[self.category][int(bid[4:])]
        if self.category in ('Parts','Reports') and not self.refresh_active():
            self.render_result({'success':False,'data':None,'errors':['Open a project before viewing or managing parts or project reports.'],'warnings':[]}); return
        if self.category=='Reports': fields=[field for field in fields if field[0]!='project_id']
        if fn=='bom_project_start':
            result=api.bom_project_list()
            if not result['success'] or not result['data']:
                self.render_result(result if not result['success'] else {'success':False,'data':None,'errors':['No projects yet. Create a project first.'],'warnings':[]}); return
            self.push_screen(ProjectChooser(result['data']),lambda pid: self.execute(label,fn,{'project_id':pid}) if pid is not None else None)
            return
        if fn=='select_stock': self.choose_stock(); return
        if fn=='bom_project_export': self.push_screen(ExportDialog(),lambda path:self.export_preflight(path) if path is not None else None); return
        if fn=='bom_part_add_auto': self.open_part_form(); return
        if fn in ('bom_part_edit','bom_part_remove'): self.choose_part(fn); return
        if not fields: self.execute(label,fn,{}); return
        self.push_screen(Form(label,fields),lambda values: self.after_form(label,fn,values) if values is not None else None)
    def execute(self,label,fn,values):
        try:
            v=dict(values)
            if self.category=='Parts':
                active=self.refresh_active()
                if not active: raise ValueError('Open a project before viewing or managing parts.')
                v.pop('project_id',None)
                if fn=='bom_part_add_auto': result=api.bom_part_add_auto(v,active['id'])
                else: result=getattr(api,fn)(project_id=active['id'],**v)
            elif fn=='set_project_unit':
                active=self.refresh_active()
                if not active: raise ValueError('Open a project first.')
                result=api.bom_project_update_settings({'dimension_unit':v['dimension_unit'].lower()},active['id'])
            elif self.category=='Reports':
                active=self.refresh_active()
                if not active: raise ValueError('Open a project before viewing project reports.')
                v['project_id']=active['id']
                if fn in ('bom_procurement_calculate','bom_report','bom_project_export') and 'choices' not in v: v['choices']=self.stock_choices
                result=getattr(api,fn)(**v)
            elif fn in ('bom_material_manage','bom_density_manage','bom_weight_table_manage','bom_price_manage','bom_stock_manage','bom_section_manage'):
                if 'action' in v: result=getattr(api,fn)(**v)
                else:
                    prefix=label.split()[0].lower(); action={'add':'add','edit':'edit','remove':'remove','enable':'enable','disable':'disable'}[prefix]
                    project_id=v.pop('project_id',None); record_id=v.pop('record_id',None)
                    kwargs={'action':action}
                    if fn=='bom_stock_manage': kwargs['project_id']=project_id
                    if record_id is not None: kwargs['record_id']=record_id
                    if action in ('add','edit'): kwargs['record']=v
                    result=getattr(api,fn)(**kwargs)
            else: result=getattr(api,fn)(**v)
        except Exception as e: result={'success':False,'data':None,'errors':[str(e)],'warnings':[]}
        if fn=='bom_project_add' and result['success']:
            created=result; opened=api.bom_project_start(created['data']['id'])
            if opened['success']:
                result=opened; result['warnings']=created['warnings']+opened['warnings']
            else:
                result={'success':False,'data':{'created_project':created['data']},'errors':['Project was created but could not be opened.']+opened['errors'],'warnings':created['warnings']+opened['warnings']}
        before=self.active_project['id'] if self.active_project else None
        self.refresh_active()
        if before != (self.active_project['id'] if self.active_project else None): self.stock_choices={}; self.selected_part_id=None
        if fn in ('bom_project_add','bom_project_start') and result['success']:
            self.call_later(self.show_project_parts,result['data']['id'],result['warnings']); return
        if fn=='bom_section_manage' and result['success']:
            schema=api.bom_material_type_list()
            if schema['success']: self.command_types=schema['data']
        self.render_result(result)
    def on_input_changed(self,event: Input.Changed):
        if event.input.id=='grid-filter':
            if event.input.screen is self.screen and hasattr(self,'_all_table_rows'): self.populate_table()
        elif event.input.id=='command':
            event.input.screen.query_one('#command-help',Static).update(preview(event.value,self.command_types,self.active_project,getattr(self,'command_projects',[])))

    async def launch_command_tool(self,category,label):
        if category in ('Parts','Reports') and not self.refresh_active():
            self.render_result({'success':False,'data':None,'errors':['Open a project first.'],'warnings':[]}); return
        matches=[i for i,(name,_,_) in enumerate(ACTIONS.get(category,[])) if name==label]
        if not matches:
            self.render_result({'success':False,'data':None,'errors':[f'No such tool: {category} / {label}'],'warnings':[]}); return
        await self.show_category(category)
        self.query_one(f'#act-{matches[0]}',Button).press()

    def confirm_project_command(self,data):
        projects=api.bom_project_list(); target=data['project_id']
        if not projects['success']: self.render_result(projects); return
        row=next((p for p in projects['data'] if p['id']==target),None)
        if not row: self.render_result({'success':False,'data':None,'errors':['Project not found.'],'warnings':[]}); return
        verb='DELETE PROJECT' if data['operation']=='remove' else 'REMOVE ALL PARTS from'
        self.push_screen(Confirm(f"{verb} {row['name']} (#{target})? This cannot be undone without a backup."),lambda yes:self.finish_project_command(data) if yes else None)

    def finish_project_command(self,data):
        result=api.bom_project_remove(data['project_id'],True) if data['operation']=='remove' else api.bom_project_reset(data['project_id'],True)
        self.stock_choices={}; self.selected_part_id=None; self.refresh_active(); self.render_result(result)

    def on_key(self,event: events.Key):
        focused=self.screen.focused
        if isinstance(focused,Input) and focused.id=='command' and event.key in ('up','down') and self.command_history:
            self.history_index=max(0,min(len(self.command_history),self.history_index+(-1 if event.key=='up' else 1)))
            focused.value=self.command_history[self.history_index] if self.history_index<len(self.command_history) else ''
            focused.cursor_position=len(focused.value); event.prevent_default(); event.stop()

    async def on_input_submitted(self,event: Input.Submitted):
        if event.input.id!='command': return
        text=event.value
        if text.strip() and (not self.command_history or self.command_history[-1]!=text): self.command_history.append(text)
        self.history_index=len(self.command_history); event.input.value=''; old_id=self.active_project['id'] if self.active_project else None
        result=run_command(text)
        try: verb=tokenize(text)[0].lower()
        except ValueError: verb=''
        data=result.get('data') or {}
        if result['success'] and isinstance(data,dict) and data.get('action')=='open_tool':
            await self.launch_command_tool(data['category'],data['label']); event.stop(); return
        if result['success'] and isinstance(data,dict) and data.get('action')=='confirm_project':
            self.confirm_project_command(data); event.stop(); return
        if result['success'] and verb in ('pr','proj','project','projects') and isinstance(data,dict) and data.get('active')==1:
            self.stock_choices={}; self.selected_part_id=None
            await self.show_project_parts(data['id'],result.get('warnings',[])); event.stop(); return
        if result['success'] and verb in ('part','parts'): await self.show_category('Parts')
        elif result['success'] and verb in ('pr','proj','project','projects'): await self.show_category('Projects')
        self.refresh_active()
        if (self.active_project['id'] if self.active_project else None)!=old_id: self.stock_choices={}; self.selected_part_id=None
        if result['success'] and isinstance(data,dict) and data.get('part_id'):
            if self.category!='Parts': await self.show_category('Parts')
            self.refresh_parts_feedback(result,self.active_project['id'])
        elif not result['success'] and self.category=='Parts':
            self.show_feedback(result)
        else: self.render_result(result)
        event.stop()

    def open_part_form(self,part=None):
        types=api.bom_material_type_list(); materials=api.bom_material_manage('list')
        if not types['success'] or not materials['success']: self.render_result(types if not types['success'] else materials); return
        unit=json.loads(self.active_project['settings']).get('dimension_unit','mm')
        pid=self.active_project['id']
        self.push_screen(PartForm(types['data'],materials['data'],part,unit,commit=lambda value:self.commit_part(value,part,pid)),lambda result:self.show_saved_part(result,pid) if result is not None else None)

    def commit_part(self,value,part,pid):
        projects=api.bom_project_list()
        if not projects['success']: return projects
        active=next((p for p in projects['data'] if p['active']),None)
        if not active or active['id']!=pid: return {'success':False,'data':None,'errors':['Project changed; part save cancelled.'],'warnings':[]}
        return api.bom_part_edit(part['part_id'],value,pid) if part else api.bom_part_add_auto(value,pid)

    def show_saved_part(self,result,pid):
        active=self.refresh_active()
        if active and active['id']==pid: self.refresh_parts_feedback(result,pid)
        else: self.render_result(result)

    def choose_part(self,fn):
        active=self.refresh_active(); result=api.bom_part_list(active['id'])
        if not result['success'] or not result['data']:
            self.render_result(result if not result['success'] else {'success':False,'data':None,'errors':['No parts in this project.'],'warnings':[]}); return
        selected=next((p for p in result['data'] if p['part_id']==self.selected_part_id),None)
        pid=active['id']
        if selected: self.part_picked(fn,selected,pid); return
        self.push_screen(PartPicker(result['data'],'Edit' if fn=='bom_part_edit' else 'Remove'),lambda part:self.part_picked(fn,part,pid) if part else None)

    def part_picked(self,fn,part,pid):
        active=self.refresh_active()
        if not active or active['id']!=pid: self.render_result({'success':False,'data':None,'errors':['Project changed; action cancelled.'],'warnings':[]}); return
        if fn=='bom_part_edit': self.open_part_form(part); return
        name=active['name']
        self.push_screen(Confirm(f"Remove {part['part_id']} — {part['description']} from {name} (#{pid})?"),lambda yes:self.remove_picked(part,pid) if yes else None)

    def remove_picked(self,part,pid):
        active=self.refresh_active()
        if not active or active['id']!=pid: self.render_result({'success':False,'data':None,'errors':['Active project changed; removal cancelled.'],'warnings':[]}); return
        result=api.bom_part_remove(part['part_id'],pid); self.refresh_active(); self.refresh_parts_feedback(result,pid)

    def choose_stock(self):
        active=self.refresh_active(); result=api.bom_procurement_calculate(active['id'])
        if not result['success']: self.render_result(result); return
        groups=result['data']['groups']
        if not groups: self.render_result(result); return
        pid=active['id']
        self.push_screen(ProcurementPicker(groups),lambda choices:self.apply_stock(pid,choices) if choices is not None else None)

    def apply_stock(self,pid,choices):
        active=self.refresh_active()
        if not active or active['id']!=pid: self.render_result({'success':False,'data':None,'errors':['Project changed; selection cancelled.'],'warnings':[]}); return
        self.stock_choices=choices; result=api.bom_procurement_calculate(pid,choices); self.refresh_active(); self.render_result(result)

    def after_form(self,label,fn,values):
        if fn=='bom_part_import':
            active=self.refresh_active(); pid=active['id']; preview=api.bom_part_import_preview(values['file'],pid,values.get('column_map'))
            if not preview['success']: self.render_result(preview); return
            self.push_screen(ImportReview(preview['data']),lambda yes:self.apply_import(pid,values,preview['data']['sha256']) if yes else None); return
        if fn in ('bom_project_remove','bom_project_reset'):
            projects=api.bom_project_list(); target=values.get('project_id')
            row=next((p for p in projects['data'] if p['id']==target),None) if target is not None else next((p for p in projects['data'] if p['active']),None)
            if not row: self.render_result({'success':False,'data':None,'errors':['Project not found.'],'warnings':[]}); return
            verb='DELETE PROJECT' if fn=='bom_project_remove' else 'REMOVE ALL PARTS from'
            self.push_screen(Confirm(f"{verb} {row['name']} (#{row['id']})? This cannot be undone without a backup."),lambda yes:self.execute(label,fn,{'project_id':row['id'],'confirm':True}) if yes else None); return
        if fn=='bom_project_export':
            active=self.refresh_active(); report=api.bom_report(active['id'],self.stock_choices)
            if not report['success']: self.render_result(report); return
            exceptions=report['data']['Exceptions and Validation']; path=values['path']; pid=active['id']
            self.push_screen(Confirm(f"Export project {active['name']} (#{pid}) to {path}? {len(exceptions)} exception(s); inspect the report first. Existing files are never overwritten."),lambda yes:self.export_confirmed(pid,values) if yes else None); return
        self.execute(label,fn,values)

    def export_preflight(self,path):
        active=self.refresh_active()
        if not active: self.render_result({'success':False,'data':None,'errors':['Open a project first.'],'warnings':[]}); return
        report=api.bom_report(active['id'],self.stock_choices)
        if not report['success']: self.render_result(report); return
        pid=active['id']; self.push_screen(ExportReview(active,path,report['data']['Exceptions and Validation']),lambda yes:self.export_confirmed(pid,{'path':path}) if yes else None)

    def export_confirmed(self,pid,values):
        active=self.refresh_active()
        if not active or active['id']!=pid: self.render_result({'success':False,'data':None,'errors':['Project changed; export cancelled.'],'warnings':[]}); return
        self.execute('Export XLSX / CSV','bom_project_export',values)

    def apply_import(self,pid,values,digest):
        active=self.refresh_active()
        if not active or active['id']!=pid: self.render_result({'success':False,'data':None,'errors':['Project changed; import cancelled.'],'warnings':[]}); return
        result=api.bom_part_import(values['file'],pid,values.get('column_map'),expected_sha256=digest); self.refresh_active(); self.refresh_parts_feedback(result,pid)

    async def action_projects(self): await self.show_category('Projects')
    async def action_parts(self): await self.show_category('Parts')
    async def action_materials(self): await self.show_category('Materials')
    async def action_sections(self): await self.show_category('Sections')
    async def action_pricing(self): await self.show_category('Prices & stock')
    async def action_reports(self): await self.show_category('Reports')
    async def action_settings(self): await self.show_category('Settings')
    def action_toggle_sidebar(self):
        if isinstance(self.screen,ModalScreen): return
        self.sidebar_hidden=not self.sidebar_hidden
        self.query_one('#sidebar').styles.display='none' if self.sidebar_hidden else 'block'
        self.query_one('#resize-handle').styles.display='none' if self.sidebar_hidden else 'block'
    def action_maximize(self):
        if not self.sidebar_hidden: self.action_toggle_sidebar()
        else: self.action_toggle_sidebar()
    def apply_sidebar_width(self):
        # Retain the requested width across resizes but protect the central workspace.
        available=max(18,self.size.width-38)
        self.query_one('#sidebar').styles.width=min(self.sidebar_width,available)
    def on_resize(self,event: events.Resize):
        if hasattr(self,'sidebar_width') and self.query('#sidebar'): self.apply_sidebar_width()
    def resize_sidebar(self,delta):
        if isinstance(self.screen,ModalScreen): return
        self.sidebar_width=max(18,min(58,self.sidebar_width+delta)); self.apply_sidebar_width()
    def on_resize_handle_delta(self,event: ResizeHandle.Delta): self.resize_sidebar(event.amount)
    def action_narrow_sidebar(self): self.resize_sidebar(-2)
    def action_widen_sidebar(self): self.resize_sidebar(2)

def main(): BomApp().run()
if __name__=='__main__': main()
