import asyncio
from bom import api
from bom.tui import BomApp, Form, ProjectChooser
from bom.screens import PartForm
from textual.widgets import Select, Input

def part(code='RHS'):
 return {'description':'tube','material':'steel','grade':'G','type':code,'quantity':1,'dimensions':{'width':100,'height':50,'wall_thickness':4,'length':1000}}

def test_generated_ids_persist_and_isolate(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); a=api.bom_project_add('a')['data']['id']; b=api.bom_project_add('b')['data']['id']; x=api.bom_part_add_auto(part(),a); assert x['data']['part_id']=='RHS-001'; assert api.bom_part_add_auto(part(),a)['data']['part_id']=='RHS-002'; assert api.bom_part_add_auto(part(),b)['data']['part_id']=='RHS-001'; assert api.bom_part_remove('RHS-002',a)['success']; assert api.bom_part_add_auto(part(),a)['data']['part_id']=='RHS-003'
 manual={**part(),'part_id':'RHS-010'}; assert api.bom_part_add(manual,a)['success']; assert api.bom_part_add_auto(part(),a)['data']['part_id']=='RHS-011'
 bad={**part(),'quantity':0}; assert not api.bom_part_add_auto(bad,a)['success']; assert api.bom_part_add_auto(part(),a)['data']['part_id']=='RHS-012'

def test_dropdown_and_enter(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('Existing')['data']['id']
 async def run():
  app=BomApp()
  async with app.run_test(size=(160,55)) as pilot:
   await pilot.click('#act-2'); await pilot.pause(); assert isinstance(app.screen,ProjectChooser)
   app.screen.query_one('#project-select',Select).value=pid
   await pilot.click('#open-project'); await pilot.pause(); assert app.active_project['id']==pid
   await pilot.click('#nav-1'); await pilot.pause(); assert app.category=='Parts'
   await pilot.click('#act-1'); await pilot.pause(); assert isinstance(app.screen,PartForm)
   app.screen.query_one('#type',Select).value='RHS'; await pilot.pause()
   fields=[('p-description','tube'),('p-material','steel'),('p-grade','G'),('p-quantity','1'),('p-unit','mm'),('p-source','drawing'),('dim-width','100'),('dim-height','50'),('dim-wall_thickness','4'),('dim-length','1000')]
   for i,(fid,val) in enumerate(fields):
    inp=app.screen.query_one('#'+fid,Input); inp.focus(); inp.value=val; await pilot.press('enter'); await pilot.pause()
    if i<len(fields)-1: assert app.screen.focused.id==fields[i+1][0]
   assert app.active_project['id']==pid; assert api.bom_part_list(pid)['data'][0]['part_id']=='RHS-001'
   assert api.bom_project_stop(pid)['success']; await app.show_category('Reports'); assert 'Open a project' in app.query_one('#output').text
 asyncio.run(run())
