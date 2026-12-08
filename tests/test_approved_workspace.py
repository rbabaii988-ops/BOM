import asyncio
from bom import api
from bom.commands import run_command
from bom.tui import BomApp
from textual.widgets import Input,DataTable

def test_equal_defaults_and_override(tmp_path, monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db'))
 pid=api.bom_project_add('P')['data']['id']; api.bom_project_start(pid); api.bom_project_update_settings({'dimension_unit':'mm'},pid)
 assert not run_command('L 80 1000 2')['success']
 assert run_command('default L 80 6')['success']
 assert run_command('L 80 1000 2')['success']
 assert run_command('L 80 8 1200 1')['success']
 assert run_command('SHS 160 5 2000 1')['success']
 rows=api.bom_part_list(pid)['data']; assert rows[0]['dimensions']=={'leg_a':'80','leg_b':'80','thickness':'6','length':'1000'}
 assert rows[1]['dimensions']['thickness']=='8'; assert rows[2]['dimensions']['height']=='160'
 assert not run_command('default SHS 160 90')['success']
 assert run_command('unit m')['success']; assert run_command('L 0.08 1 2')['success']; assert api.bom_part_list(pid)['data'][-1]['dimensions']['thickness']=='6'

def test_quick_add_keeps_grid_and_property_save(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db'))
 pid=api.bom_project_add('P')['data']['id']; api.bom_project_start(pid); api.bom_project_update_settings({'dimension_unit':'mm'},pid)
 async def run():
  app=BomApp()
  async with app.run_test(size=(160,55)) as pilot:
   await app.show_category('Parts'); cmd=app.query_one('#command',Input); cmd.focus(); cmd.value='L 80 6 1000 2'; await pilot.press('enter'); await pilot.pause()
   assert app.query_one('#table',DataTable).styles.display=='block'; assert 'L-001' in app.query_one('#output').text
   row=app._table_rows[0]; app.selected_part_id=row['part_id']; app.load_properties(row); app.query_one('#prop-quantity',Input).value='4'; app.save_properties(); assert api.bom_part_list(pid)['data'][0]['quantity']==4
   app.query_one('#prop-quantity',Input).value='-3'; app.save_properties(); assert api.bom_part_list(pid)['data'][0]['quantity']==4
 asyncio.run(run())
