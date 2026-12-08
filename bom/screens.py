"""Interactive screens; domain operations remain in api.py."""
import json
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Label, Select, Static, TabbedContent, TabPane, TextArea

class Confirm(ModalScreen):
    CSS='''Confirm { align: center middle; } #confirm-dialog { width: 80%; height: 14; border: round $warning; background: $surface; padding: 1 2; } #confirm-buttons { height: 3; }'''
    BINDINGS=[('escape','cancel','Cancel')]
    def __init__(self,message): super().__init__(); self.message=message
    def compose(self)->ComposeResult:
        with Vertical(id='confirm-dialog'):
            yield Label(self.message)
            with Horizontal(id='confirm-buttons'):
                yield Button('Confirm',variant='error',id='yes'); yield Button('Cancel',id='no')
    def on_button_pressed(self,e): self.dismiss(e.button.id=='yes')
    def action_cancel(self): self.dismiss(False)

class PartPicker(ModalScreen):
    CSS='''PartPicker { align: center middle; } #picker { width: 80%; height: 14; border: round $accent; background: $surface; padding: 1 2; } #pick-buttons { height: 3; }'''
    BINDINGS=[('escape','cancel','Cancel')]
    def __init__(self,parts,action): super().__init__(); self.parts=parts; self.action=action
    def compose(self)->ComposeResult:
        with Vertical(id='picker'):
            yield Label(self.action+' — select a part')
            yield Select([(f"{p['part_id']} | {p['description']} | {p['type']} | {p['grade']}",p['part_id']) for p in self.parts],prompt='Select a part',id='part-select')
            with Horizontal(id='pick-buttons'):
                yield Button('Continue',variant='primary',id='pick'); yield Button('Cancel',id='cancel-pick')
            yield Static('',id='pick-error')
    def on_button_pressed(self,e):
        if e.button.id=='cancel-pick': self.dismiss(None); return
        value=self.query_one('#part-select',Select).value
        if value is Select.BLANK: self.query_one('#pick-error',Static).update('Choose a part first.'); return
        self.dismiss(next(p for p in self.parts if p['part_id']==value))
    def action_cancel(self): self.dismiss(None)

class PartForm(ModalScreen):
    CSS='''PartForm { align: center middle; } #part-dialog { width: 85%; height: 95%; border: round $accent; background: $surface; padding: 1 2; } #part-fields { height: 1fr; } .part-label { margin-top: 1; } #part-buttons { height: 3; }'''
    BINDINGS=[('escape','cancel','Cancel')]
    def __init__(self,types,materials,part=None,default_unit='mm',commit=None): super().__init__(); self.types=types; self.materials=materials; self.part=part; self.default_unit=default_unit; self.commit=commit; self.code=None; self.dimensions={}; self.cached_dimensions={}
    def compose(self)->ComposeResult:
        with Vertical(id='part-dialog'):
            yield Label('Edit part: '+self.part['part_id'] if self.part else 'Add part • ID assigned automatically')
            with VerticalScroll(id='part-fields'):
                yield Label('Section type *',classes='part-label')
                yield Select([(f"{t['code']} — {t['name']}",t['code']) for t in self.types],prompt='Choose section type',id='type')
                yield Label('Material / grade from catalogue (optional)',classes='part-label')
                yield Select([(f"{m['name']} / {m['grade']}",str(m['id'])) for m in self.materials],prompt='Or enter manually below',id='material-select')
                for name in ('description','material','grade','quantity','unit','source'):
                    yield Label(name+(' *' if name in ('description','material','grade','quantity') else ' (optional)'),classes='part-label')
                    yield Input(value=str(self.part.get(name,'') if self.part else (self.default_unit if name=='unit' else '')),id='p-'+name)
                yield Label('Dimensions (all in selected unit)',classes='part-label')
                yield Vertical(id='dimension-fields')
            with Horizontal(id='part-buttons'):
                yield Button('Save',variant='success',id='save-part'); yield Button('Cancel',id='cancel-part')
            yield Static('',id='part-error')
    def on_mount(self):
        if self.part:
            selector=self.query_one('#type',Select); selector.value=self.part['type']; selector.disabled=True
    async def on_select_changed(self,e: Select.Changed):
        if e.select.id=='material-select' and e.value is not Select.BLANK:
            m=next(x for x in self.materials if str(x['id'])==e.value); self.query_one('#p-material',Input).value=m['name']; self.query_one('#p-grade',Input).value=m['grade']; return
        if e.select.id!='type' or e.value is Select.BLANK: return
        if self.code and self.dimensions:
            self.cached_dimensions[self.code]={field:self.query_one('#'+wid,Input).value for field,wid in self.dimensions.items()}
        self.code=e.value; entry=next(t for t in self.types if t['code']==self.code); box=self.query_one('#dimension-fields',Vertical); await box.remove_children(); self.dimensions={}
        for field in entry['dimensions']:
            initial=self.cached_dimensions.get(self.code,{}).get(field,self.part['dimensions'].get(field,'') if self.part and self.part['type']==self.code else '')
            await box.mount(Label(field+' *',classes='part-label')); await box.mount(Input(value=str(initial),id='dim-'+field)); self.dimensions[field]='dim-'+field
    def on_input_submitted(self,e: Input.Submitted):
        inputs=list(self.query('#part-fields Input')); index=inputs.index(e.input)
        if index<len(inputs)-1: inputs[index+1].focus()
        else: self.query_one('#save-part',Button).press()
        e.stop()
    def on_button_pressed(self,e):
        if e.button.id=='cancel-part': self.action_cancel(); return
        if e.button.id!='save-part': return
        if not self.code: self.query_one('#part-error',Static).update('Select a section type.'); return
        obj={k:self.query_one('#p-'+k,Input).value.strip() for k in ('description','material','grade','quantity','unit','source')}
        if not obj['unit']: obj['unit']='mm'
        obj.update(type=self.code,dimensions={k:self.query_one('#'+wid,Input).value.strip() for k,wid in self.dimensions.items()})
        if not all(obj[k] for k in ('description','material','grade','quantity')) or not obj['dimensions'] or not all(obj['dimensions'].values()): self.query_one('#part-error',Static).update('Complete all required fields.'); return
        if self.commit:
            result=self.commit(obj)
            if not result.get('success'):
                self.query_one('#part-error',Static).update(' • '.join(result.get('errors',[]) or ['Could not save part.']))
                return
            self.dismiss(result)
        else: self.dismiss(obj)
    def action_cancel(self):
        changed=False
        for name in ('description','material','grade','quantity','unit','source'):
            original=str(self.part.get(name,'') if self.part else (self.default_unit if name=='unit' else ''))
            if self.query_one('#p-'+name,Input).value!=original: changed=True
        if self.part:
            changed=changed or any(self.query_one('#'+wid,Input).value!=str(self.part['dimensions'].get(field,'')) for field,wid in self.dimensions.items())
        else: changed=changed or bool(self.code) or any(self.query_one('#'+wid,Input).value for wid in self.dimensions.values())
        if changed: self.app.push_screen(Confirm('Discard unsaved part edits?'),lambda yes:self.dismiss(None) if yes else None)
        else: self.dismiss(None)

class ImportReview(ModalScreen):
    CSS='''ImportReview { align: center middle; } #review { width: 95%; height: 90%; border: round $accent; background: $surface; padding: 1; } TabbedContent { height: 1fr; } .review-text { height: 1fr; } #review-controls { height: 3; }'''
    BINDINGS=[('escape','cancel','Cancel')]
    def __init__(self,summary): super().__init__(); self.summary=summary
    def compose(self)->ComposeResult:
        s=self.summary
        with Vertical(id='review'):
            yield Label(f"Import preview — {len(s['valid_rows'])} valid, {len(s['invalid'])} invalid, {len(s['potential_duplicates'])} potential duplicates. No rows have been imported.")
            with TabbedContent():
                with TabPane('Valid rows'): yield TextArea(json.dumps(s['valid_rows'],indent=2,ensure_ascii=False),read_only=True,classes='review-text')
                with TabPane('Invalid rows'): yield TextArea(json.dumps(s['invalid'],indent=2,ensure_ascii=False),read_only=True,classes='review-text')
                with TabPane('Duplicates'): yield TextArea(json.dumps(s['potential_duplicates'],indent=2,ensure_ascii=False),read_only=True,classes='review-text')
                with TabPane('Unmapped columns'): yield TextArea(json.dumps(s['unmapped_columns'],indent=2,ensure_ascii=False),read_only=True,classes='review-text')
            with Horizontal(id='review-controls'):
                yield Button('Import valid rows',variant='success',id='import-valid'); yield Button('Cancel',id='cancel-import')
    def on_button_pressed(self,e): self.dismiss(e.button.id=='import-valid')
    def action_cancel(self): self.dismiss(False)

class ProcurementPicker(ModalScreen):
    CSS='''ProcurementPicker { align: center middle; } #proc { width: 95%; height: 92%; border: round $accent; background: $surface; padding: 1 2; } #proc-list { height: 1fr; } .proc-label { margin-top: 1; } #proc-buttons { height: 3; }'''
    BINDINGS=[('escape','cancel','Cancel')]
    def __init__(self,groups): super().__init__(); self.groups=groups
    def compose(self)->ComposeResult:
        with Vertical(id='proc'):
            yield Label('Select stock for each group; blank means unresolved. Totals are NOT a cutting/nesting plan.')
            with VerticalScroll(id='proc-list'):
                for i,g in enumerate(self.groups):
                    yield Label(f"{g['type']} / {g['grade']} / {g['dimensions']} | required: {g['required_measure']} {g['measure_unit']}",classes='proc-label')
                    yield Select([(f"{a['stock_dimensions_mm']} | buy {a['purchase_quantity']} | purchased {a['purchased_measure']} {g['measure_unit']} | kg {a['purchase_weight_kg']} | cost {a['purchase_cost']} {a['currency']}",a['stock_id']) for a in g['alternatives']],prompt='No selection',id=f'stock-{i}')
            with Horizontal(id='proc-buttons'):
                yield Button('Apply selections',variant='success',id='apply-stock'); yield Button('Cancel',id='cancel-stock')
    def on_button_pressed(self,e):
        if e.button.id=='cancel-stock': self.dismiss(None); return
        choices={}
        for i,g in enumerate(self.groups):
            val=self.query_one(f'#stock-{i}',Select).value
            if val is not Select.BLANK: choices[g['group_key']]=val
        self.dismiss(choices)
    def action_cancel(self): self.dismiss(None)

class ExportDialog(ModalScreen):
    CSS='''ExportDialog { align: center middle; } #export-dialog { width: 80%; height: 17; border: round $accent; background: $surface; padding: 1 2; } #export-buttons { height: 3; }'''
    BINDINGS=[('escape','cancel','Cancel')]
    def compose(self)->ComposeResult:
        with Vertical(id='export-dialog'):
            yield Label('Export project • existing files are never overwritten')
            yield Select([('Excel workbook (.xlsx)','xlsx'),('CSV (.csv)','csv')],prompt='Choose a format',id='export-format')
            yield Input(placeholder='Full new file path, including extension',id='export-path')
            with Horizontal(id='export-buttons'):
                yield Button('Review',variant='success',id='review-export'); yield Button('Cancel',id='cancel-export')
            yield Static('',id='export-error')
    def on_input_submitted(self,e:Input.Submitted): self.query_one('#review-export',Button).press(); e.stop()
    def on_button_pressed(self,e):
        if e.button.id=='cancel-export': self.dismiss(None); return
        fmt=self.query_one('#export-format',Select).value; path=self.query_one('#export-path',Input).value.strip()
        if fmt is Select.BLANK or not path: self.query_one('#export-error',Static).update('Choose a format and enter a path.'); return
        if not path.lower().endswith('.'+fmt): self.query_one('#export-error',Static).update('File extension must match chosen format.'); return
        self.dismiss(path)
    def action_cancel(self): self.dismiss(None)

class ExportReview(ModalScreen):
    CSS='''ExportReview { align: center middle; } #export-review { width: 90%; height: 85%; border: round $warning; background: $surface; padding: 1 2; } #export-exceptions { height: 1fr; } #export-review-buttons { height: 3; }'''
    BINDINGS=[('escape','cancel','Cancel')]
    def __init__(self,project,path,exceptions): super().__init__(); self.project=project; self.path=path; self.exceptions=exceptions
    def compose(self)->ComposeResult:
        with Vertical(id='export-review'):
            yield Label(f"Export {self.project['name']} (#{self.project['id']}) → {self.path}")
            yield Label(f"Unresolved exceptions: {len(self.exceptions)}. Review before exporting.")
            yield TextArea(json.dumps(self.exceptions,indent=2,ensure_ascii=False) if self.exceptions else 'No exceptions reported.',read_only=True,id='export-exceptions')
            with Horizontal(id='export-review-buttons'):
                yield Button('Export',variant='warning',id='confirm-export'); yield Button('Cancel',id='no-export')
    def on_button_pressed(self,e): self.dismiss(e.button.id=='confirm-export')
    def action_cancel(self): self.dismiss(False)
