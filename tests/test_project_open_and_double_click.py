import asyncio
from bom import api
from bom.tui import BomApp, ProjectChooser
from bom.screens import PartForm
from textual.widgets import Select, Input

def prepare(tmp_path, monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('Existing')['data']['id']; p={'part_id':'A','description':'Existing part','material':'steel','grade':'G','type':'R','quantity':2,'dimensions':{'diameter':10,'length':1000}}; assert api.bom_part_add(p,pid)['success']; return pid

def test_open_project_shows_parts_and_double_click_edits(tmp_path,monkeypatch):
 pid=prepare(tmp_path,monkeypatch)
 async def run():
  app=BomApp()
  async with app.run_test(size=(180,60)) as pilot:
   await pilot.click('#act-2'); await pilot.pause(); assert isinstance(app.screen,ProjectChooser); app.screen.query_one('#project-select',Select).value=pid
   await pilot.click('#open-project'); await pilot.pause(); assert app.category=='Parts'; assert 'Existing part' in app.query_one('#output').text
   assert await pilot.click('#table',offset=(3,2)); await pilot.pause(); assert app.selected_part_id=='A'
   # Textual 1.0's Pilot.double_click has a kwargs bug; deliver a second-click event directly.
   from textual.events import Click
   from rich.style import Style
   table=app.query_one('#table'); event=Click(table,x=3,y=2,delta_x=0,delta_y=0,button=1,shift=False,meta=False,ctrl=False,style=Style(meta={'row':0,'column':0}),chain=2)
   await table._on_click(event); await pilot.pause(); assert isinstance(app.screen,PartForm) and app.screen.part['part_id']=='A'
   app.screen.query_one('#p-quantity',Input).value='3'; await pilot.click('#save-part'); await pilot.pause(); assert api.bom_part_list(pid)['data'][0]['quantity']==3
 asyncio.run(run())

def test_command_start_shows_parts(tmp_path,monkeypatch):
 pid=prepare(tmp_path,monkeypatch)
 async def run():
  app=BomApp()
  async with app.run_test(size=(180,60)) as pilot:
   cmd=app.query_one('#command',Input); cmd.focus(); cmd.value=f'pr {pid} s'; await pilot.press('enter'); await pilot.pause(); assert app.category=='Parts'; assert 'Existing part' in app.query_one('#output').text
 asyncio.run(run())

def test_created_project_start_failure_is_reported(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db'))
 async def run():
  app=BomApp()
  async with app.run_test(size=(150,50)) as pilot:
   monkeypatch.setattr(api,'bom_project_start',lambda pid:{'success':False,'data':None,'errors':['simulated start failure'],'warnings':[]})
   app.execute('Create project','bom_project_add',{'name':'Created but not started'}); await pilot.pause()
   assert 'created but could not be opened' in app.query_one('#output').text
   assert len(api.bom_project_list()['data'])==1 and not api.bom_project_list()['data'][0]['active']
 asyncio.run(run())
