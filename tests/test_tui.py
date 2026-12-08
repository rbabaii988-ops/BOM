import asyncio
from bom.tui import BomApp

def test_tui_launch_and_navigation(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db'))
 async def run():
  app=BomApp()
  async with app.run_test(size=(140,45)) as pilot:
   assert app.category=='Projects'
   await pilot.click('#nav-1'); await pilot.pause(); assert app.category=='Projects'
   assert 'Open a project' in app.query_one('#output').text
   from bom import bom_project_add, bom_project_start
   pid=bom_project_add('test')['data']['id']; assert bom_project_start(pid)['success']
   await app.show_category('Parts'); await pilot.pause(); assert app.category=='Parts'
   app.execute('List parts','bom_part_list',{}); assert 'success' in app.query_one('#output').text
 asyncio.run(run())

def test_create_project_via_form(tmp_path,monkeypatch):
 from bom.tui import Form
 from textual.widgets import Input
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db'))
 async def run():
  app=BomApp()
  async with app.run_test(size=(160,50)) as pilot:
   await pilot.click('#act-1'); await pilot.pause(); assert isinstance(app.screen,Form)
   app.screen.query_one('#field-0',Input).value='Created through UI'
   await pilot.click('#submit'); await pilot.pause()
   assert app.category=='Parts' and app.active_project['name']=='Created through UI'; assert '"data": []' in app.query_one('#output').text
 asyncio.run(run())
