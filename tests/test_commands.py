from bom import api
from bom.commands import run_command

def test_command_sheet_and_project_settings(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('x')['data']['id']; assert api.bom_project_start(pid)['success']; assert not run_command('s,10,192,165,2')['success']; assert run_command('unit mm')['success']; res=run_command('s,10,192,165,2'); assert res['success']; p=res['data']; assert p['dimensions']=={'thickness':'10','length':'192','width':'165'} and p['quantity']==2 and p['material']=='Steel' and p['grade']=='ST37'; assert run_command('part -l')['data'][0]['part_id']=='S-001'; assert run_command('proj')['success']
 assert not run_command('s,10,192,165,2,Steel')['success']; assert run_command('s,10,192,165,2,Steel,S355')['data']['grade']=='S355'

def test_command_units_and_validation(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); assert not run_command('s,1,2,3,1')['success']; pid=api.bom_project_add('p')['data']['id']; api.bom_project_start(pid); assert run_command('unit m')['success']; r=run_command('S,0.01,1,2,1'); assert r['data']['dimensions']=={'thickness':'10','length':'1000','width':'2000'}; assert not run_command('S,-1,1,2,1')['success']; assert len(api.bom_part_list(pid)['data'])==1

def test_search_and_units_are_project_specific(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); a=api.bom_project_add('a')['data']['id']; b=api.bom_project_add('b')['data']['id']; api.bom_project_start(a); run_command('unit mm'); assert run_command('S,10,192,165,2')['success']; assert run_command('part -l ST37')['data']; assert not run_command('part -l notfound')['data']; api.bom_project_start(b); assert not run_command('S,10,192,165,2')['success']

def test_equivalent_delimiters_slashes_quotes_and_signed_rejection(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('p')['data']['id']; api.bom_project_start(pid); assert run_command('unit-mm')['success']
 for c in ['s,10,192,165,2','s 10 192 165 2','s_10_192_165_2','s-10-192-165-2','s, 10_192-165 2']:
  r=run_command(c); assert r['success'],r; assert r['data']['dimensions']=={'thickness':'10','length':'192','width':'165'} and r['data']['quantity']==2
 assert len(run_command('parts')['data'])==5; assert len(run_command('parts S-001')['data'])==1; assert len(run_command('part -l')['data'])==5; assert run_command('proj')['success']; assert run_command('help')['success']
 for c in ['s,-10,192,165,2','s -10 192 165 2','s--10-192-165-2','s,1e-3,192,165,2','s,10,,192,165,2']:
  assert not run_command(c)['success'], c
 assert len(run_command('parts')['data'])==5
 r=run_command('s,10,192,165,2,"Carbon_Steel","S-355"'); assert r['success'] and r['data']['material']=='Carbon_Steel' and r['data']['grade']=='S-355'
 assert api.bom_section_manage('add',{'code':'CUST_A','name':'custom','basis':'length','dimensions':['depth','length']})['success']; r=run_command('"CUST_A",10,1000,1'); assert r['success'] and r['data']['type']=='CUST_A'
