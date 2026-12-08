import json
from bom.api import *

def test_historical_catalog_opt_in_and_density(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db.sqlite'))
 density=bom_density_manage('list')['data']; assert len(density)==1 and density[0]['density']=='7850' and density[0]['unit']=='kg/m3'
 cat=bom_default_weight_catalog()['data']; assert len(cat)==5 and all(x['status']=='WITHDRAWN_REFERENCE_ONLY' for x in cat)
 entry=next(x for x in cat if x['dimensions']=={'leg_a':'50','leg_b':'50','thickness':'5'}); assert entry['unit_weight']=='3.77'
 pid=bom_project_add('ISO')['data']['id']; part={'part_id':'A','description':'angle','material':'Structural steel','grade':'S235JR','type':'L','quantity':2,'dimensions':{'leg_a':50,'leg_b':50,'thickness':5,'length':1000}}; assert bom_part_add(part,pid)['success']
 assert bom_calculate(pid)['data']['groups'][0]['required_weight_kg'] is None
 assert not bom_catalog_activate(entry['id'],'S235JR')['success']; assert bom_catalog_activate(entry['id'],'S235JR',True)['success']; assert not bom_catalog_activate(entry['id'],'S235JR',True)['success']
 g=bom_calculate(pid)['data']['groups'][0]; assert g['required_weight_kg']=='7.54' and '1989' in g['weight_reference']['source']
 snap=json.loads((tmp_path/'db_projects'/'project-1.json').read_text()); assert snap['reference_data']['material_densities'][0]['density']=='7850' and len(snap['reference_data']['default_weight_catalog'])==5

def test_density_edit_persists_and_not_reseeded(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); rid=bom_density_manage('list')['data'][0]['id']
 d={'material':'Test alloy','grade':'G','density':'1234.5','unit':'kg/m3','source':'test reference','version':'test v1'}; assert bom_density_manage('edit',d,rid)['success']; assert bom_density_manage('list')['data'][0]['density']=='1234.5'
 assert bom_density_manage('remove',record_id=rid)['success']; assert bom_density_manage('list')['data']==[]
