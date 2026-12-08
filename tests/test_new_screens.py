import asyncio
from bom import api
from bom.tui import BomApp
from bom.screens import ImportReview, ProcurementPicker, Confirm
from textual.widgets import Input, Select

def test_command_bar_and_review_workflow(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('P')['data']['id']; api.bom_project_start(pid)
 f=tmp_path/'a.csv'; f.write_text('part id,description,material,grade,type,quantity,diameter,length\na,x,steel,G,R,1,10,1000\nb,bad,steel,G,R,1,,1000\n')
 async def run():
  app=BomApp()
  async with app.run_test(size=(180,60)) as pilot:
   box=app.query_one('#command',Input); box.focus(); box.value='unit mm'; await pilot.press('enter'); await pilot.pause(); box.value='s,10,192,165,2'; await pilot.press('enter'); await pilot.pause(); assert api.bom_part_list(pid)['data'][0]['dimensions']['width']=='165'
   await app.show_category('Parts'); app.after_form('Import CSV / XLSX','bom_part_import',{'file':str(f)}); await pilot.pause(); assert isinstance(app.screen,ImportReview); assert len(api.bom_part_list(pid)['data'])==1
   await pilot.click('#cancel-import'); await pilot.pause(); assert len(api.bom_part_list(pid)['data'])==1
   app.after_form('Import CSV / XLSX','bom_part_import',{'file':str(f)}); await pilot.pause(); await pilot.click('#import-valid'); await pilot.pause(); assert len(api.bom_part_list(pid)['data'])==2
   await app.show_category('Reports'); app.choose_stock(); await pilot.pause(); assert isinstance(app.screen,ProcurementPicker); await pilot.click('#cancel-stock'); await pilot.pause()
 asyncio.run(run())

def test_stock_selection_and_export_review(tmp_path,monkeypatch):
 from bom.screens import ExportDialog, ExportReview
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('P')['data']['id']; api.bom_project_start(pid)
 api.bom_part_add({'part_id':'R1','description':'rod','material':'steel','grade':'G','type':'R','quantity':2,'dimensions':{'diameter':10,'length':1000}},pid)
 async def run():
  app=BomApp()
  async with app.run_test(size=(180,65)) as pilot:
   await app.show_category('Reports'); app.choose_stock(); await pilot.pause(); assert isinstance(app.screen,ProcurementPicker)
   stock=next(x for x in api.bom_stock_manage('list',pid)['data'] if x['type']=='R' and '6000' in x['dimensions'])['id']; app.screen.query_one('#stock-0',Select).value=stock
   await pilot.click('#apply-stock'); await pilot.pause(); assert list(app.stock_choices.values())==[stock]
   path=str(tmp_path/'out.xlsx'); app.export_preflight(path); await pilot.pause(); assert isinstance(app.screen,ExportReview); assert app.screen.exceptions
   await pilot.click('#confirm-export'); await pilot.pause(); assert (tmp_path/'out.xlsx').exists()
 asyncio.run(run())

def test_custom_without_stock_can_show_picker(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); assert api.bom_section_manage('add',{'code':'ZED','name':'Z','basis':'length','dimensions':['depth','length']})['success']; pid=api.bom_project_add('p')['data']['id']; api.bom_project_start(pid); api.bom_part_add({'part_id':'z','description':'z','material':'steel','grade':'G','type':'ZED','quantity':1,'dimensions':{'depth':20,'length':1000}},pid)
 async def run():
  app=BomApp()
  async with app.run_test(size=(160,55)) as pilot:
   await app.show_category('Reports'); app.choose_stock(); await pilot.pause(); assert isinstance(app.screen,ProcurementPicker)
 asyncio.run(run())

def test_slash_commands_and_export_screen(tmp_path,monkeypatch):
 from bom.screens import ExportDialog
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('P')['data']['id']; api.bom_project_start(pid)
 async def run():
  app=BomApp()
  async with app.run_test(size=(180,60)) as pilot:
   cmd=app.query_one('#command',Input); cmd.focus(); cmd.value='parts'; await pilot.press('enter'); await pilot.pause(); assert app.category=='Parts'
   cmd.focus(); cmd.value='export'; await pilot.press('enter'); await pilot.pause(); assert isinstance(app.screen,ExportDialog)
   await pilot.press('escape'); await pilot.pause()
 asyncio.run(run())
