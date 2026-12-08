import asyncio
from bom import api
from bom.commands import run_command, preview
from bom.tui import BomApp, Form
from bom.screens import Confirm, PartForm
from textual.widgets import Input

def test_project_command_interpretation(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('Workshop')['data']['id']; assert run_command('pr')['data'][0]['id']==pid
 assert run_command(f'pr {pid} s')['data']['active']==1
 r=run_command(f'pr {pid} del'); assert r['data']['action']=='confirm_project' and len(api.bom_project_list()['data'])==1
 assert run_command('pr n')['data']['label']=='Create project'; assert not run_command('/help')['success']; assert 'Workshop' in preview(f'pr {pid} del',[],None,api.bom_project_list()['data'])
 assert run_command('stock select')['data']['label']=='Select stock alternatives'; assert run_command('part add')['data']['label']=='Add part'

def test_command_preview_and_project_confirmation(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('Workshop')['data']['id']
 async def run():
  app=BomApp()
  async with app.run_test(size=(180,60)) as pilot:
   cmd=app.query_one('#command',Input); cmd.focus(); cmd.value=f'pr {pid} s'; await pilot.pause(); assert 'Workshop' in str(app.query_one('#command-help').render())
   await pilot.press('enter'); await pilot.pause(); assert app.active_project['id']==pid
   cmd.focus(); cmd.value=f'pr {pid} del'; await pilot.press('enter'); await pilot.pause(); assert isinstance(app.screen,Confirm)
   await pilot.click('#no'); await pilot.pause(); assert len(api.bom_project_list()['data'])==1
   cmd.focus(); cmd.value='part add'; await pilot.press('enter'); await pilot.pause(); assert isinstance(app.screen,PartForm); await pilot.press('escape'); await pilot.pause()
   cmd.focus(); cmd.value=f'pr {pid} del'; await pilot.press('enter'); await pilot.pause(); await pilot.click('#yes'); await pilot.pause(); assert not api.bom_project_list()['data']
 asyncio.run(run())

def test_sheet_preview_is_read_only(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('p')['data']['id']; api.bom_project_start(pid); api.bom_project_update_settings({'dimension_unit':'mm'},pid)
 types=api.bom_material_type_list()['data']; active=api.bom_project_list()['data'][0]; out=preview('S 10 192 165 2 Steel S355',types,active); assert 'thickness=10' in out and 'length=192' in out and 'width=165' in out and 'Steel / S355' in out; assert not api.bom_part_list(pid)['data']

def test_new_project_tool_from_command(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db'))
 async def run():
  app=BomApp()
  async with app.run_test(size=(180,60)) as pilot:
   cmd=app.query_one('#command',Input); cmd.focus(); cmd.value='pr n'; await pilot.press('enter'); await pilot.pause(); assert isinstance(app.screen,Form)
   app.screen.query_one('#field-0',Input).value='New via command'; await pilot.press('enter'); await pilot.pause()
   assert api.bom_project_list()['data'][0]['name']=='New via command'
 asyncio.run(run())
