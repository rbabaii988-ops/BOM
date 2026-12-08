from bom.api import *

def test_rhs_separate_schema_grouping_and_procurement(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'test.sqlite'))
 types=bom_material_type_list()['data']; assert next(t for t in types if t['code']=='RHS')['dimensions']==['width','height','wall_thickness','length']
 pid=bom_project_add('RHS test')['data']['id']; dims={'width':100,'height':50,'wall_thickness':4,'length':1000}; p={'part_id':'rhs','description':'tube','material':'steel','grade':'G','type':'RHS','quantity':2,'dimensions':dims}
 assert bom_part_add(p,pid)['success']; p2=dict(p,part_id='square-label',type='SHS'); assert bom_part_add(p2,pid)['success']
 bad=dict(p,part_id='bad',dimensions={'width':100,'height':50,'wall_thickness':25,'length':1000}); assert not bom_part_add(bad,pid)['success']
 w={'type':'RHS','grade':'G','dimensions':{'width':100,'height':50,'wall_thickness':4},'unit_weight':'8','unit':'kg/m','source':'synthetic test only','version':'test'}
 assert bom_weight_table_manage('add',w)['success']; groups=bom_calculate(pid)['data']['groups']; assert len(groups)==2; rhs=next(g for g in groups if g['type']=='RHS'); shs=next(g for g in groups if g['type']=='SHS'); assert rhs['required_weight_kg']=='16' and shs['required_weight_kg'] is None
 proc=next(g for g in bom_procurement_calculate(pid)['data']['groups'] if g['type']=='RHS'); assert len(proc['alternatives'])==2 and proc['selected'] is None

def test_existing_project_add_rhs_stock(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=bom_project_add('existing')['data']['id']; stock=bom_stock_manage('list',pid)['data']; ids=[x['id'] for x in stock if x['type']=='RHS'];
 for i in ids: assert bom_stock_manage('remove',pid,record_id=i)['success']
 res=bom_stock_manage('add',pid,record={'type':'RHS','dimensions':{'length':6000}}); assert res['success'] and res['data']['type']=='RHS'
