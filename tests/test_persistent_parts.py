import asyncio
from bom import api
from bom.tui import BomApp
from textual.widgets import Input, DataTable, Button

def test_add_remove_errors_empty_and_feedback(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db'))
 pid=api.bom_project_add('P')['data']['id']; api.bom_project_start(pid); api.bom_project_update_settings({'dimension_unit':'mm'},pid)
 async def run():
  app=BomApp()
  async with app.run_test(size=(150,50)) as pilot:
   await app.show_category('Parts'); table=app.query_one('#table',DataTable)
   assert table.styles.display=='block' and table.row_count==0
   cmd=app.query_one('#command',Input); cmd.focus(); cmd.value='L 80 6 1000 2'; await pilot.press('enter'); await pilot.pause()
   assert table.styles.display=='block' and table.row_count==1 and 'SUCCESS' in app.query_one('#output').text
   row=app._table_rows[0]; app.selected_part_id=row['part_id']; app.load_properties(row)
   app.remove_picked(row,pid); await pilot.pause()
   assert table.styles.display=='block' and table.row_count==0 and 'Removed L-001' in app.query_one('#output').text
   assert app.selected_part_id is None and app.query_one('#save-properties',Button).disabled
   cmd.focus(); cmd.value='L 80 1000 2'; await pilot.press('enter'); await pilot.pause()
   assert table.styles.display=='block' and table.row_count==0 and 'FAILED' in app.query_one('#output').text
   cmd.focus(); cmd.value='unit mm'; await pilot.press('enter'); await pilot.pause()
   assert table.styles.display=='block' and 'SUCCESS' in app.query_one('#output').text
 asyncio.run(run())

def test_remove_keeps_other_rows_and_filter(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db'))
 pid=api.bom_project_add('P')['data']['id']; api.bom_project_start(pid); api.bom_project_update_settings({'dimension_unit':'mm'},pid)
 for n in (1,2): api.bom_part_add({'part_id':f'R-{n}', 'description':'bar', 'material':'Steel','grade':'G','type':'R','quantity':1,'dimensions':{'diameter':10,'length':100}},pid)
 async def run():
  app=BomApp()
  async with app.run_test(size=(150,50)) as pilot:
   await app.show_category('Parts'); app.query_one('#grid-filter',Input).value='bar'; await pilot.pause(); row=app._table_rows[0]; app.selected_part_id=row['part_id']; app.load_properties(row); app.remove_picked(row,pid); await pilot.pause()
   assert app.query_one('#grid-filter',Input).value=='bar'; assert app.query_one('#table',DataTable).row_count==1; assert app._table_rows[0]['part_id']=='R-2'
 asyncio.run(run())

def test_toolbar_remove_confirmation_refreshes_grid(tmp_path,monkeypatch):
 from bom.screens import Confirm
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db'))
 pid=api.bom_project_add('P')['data']['id']; api.bom_project_start(pid)
 for n in (1,2): api.bom_part_add({'part_id':f'R-{n}', 'description':'bar', 'material':'Steel','grade':'G','type':'R','quantity':1,'dimensions':{'diameter':10,'length':100}},pid)
 async def run():
  app=BomApp()
  async with app.run_test(size=(150,50)) as pilot:
   await app.show_category('Parts'); await pilot.pause(); app.selected_part_id='R-1'; app.load_properties(app._table_rows[0])
   await pilot.click('#act-3'); await pilot.pause(); assert isinstance(app.screen,Confirm)
   await pilot.click('#yes'); await pilot.pause()
   assert app.query_one('#table',DataTable).styles.display=='block'; assert app.query_one('#table',DataTable).row_count==1
   assert 'Removed R-1' in app.query_one('#output').text
 asyncio.run(run())
