from bom.api import *

def test_projects_and_parts(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db'))
 a=bom_project_add('A')['data']['id']; b=bom_project_add('B')['data']['id']; assert bom_project_start(a)['success']; assert bom_project_start(b)['success']; assert sum(p['active'] for p in bom_project_list()['data'])==1
 p=dict(part_id='1',description='rod',material='steel',grade='A',type='R',quantity=2,dimensions={'diameter':10,'length':1000}); assert bom_part_add(p,a)['success']; assert not bom_part_list(b)['data']; assert not bom_project_remove(a)['success']; assert bom_project_stop(b)['success']; assert bom_project_reset(a,True)['data']['parts_removed']==1
