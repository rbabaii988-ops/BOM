from bom.api import *

def test_ts_separate_and_geometry(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); types=bom_material_type_list()['data']; assert next(t for t in types if t['code']=='TS')['dimensions']==['height','flange_width','web_thickness','flange_thickness','length']
 pid=bom_project_add('T sections')['data']['id']; d={'height':100,'flange_width':80,'web_thickness':6,'flange_thickness':8,'length':2000}; p={'part_id':'T1','description':'tee','material':'steel','grade':'G','type':'TS','quantity':2,'dimensions':d}
 assert bom_part_add(p,pid)['success']; assert bom_part_add(dict(p,part_id='H1',type='H'),pid)['success']; assert not bom_part_add(dict(p,part_id='bad',dimensions={**d,'flange_thickness':100}),pid)['success']
 assert bom_weight_table_manage('add',{'type':'TS','grade':'G','dimensions':{k:v for k,v in d.items() if k!='length'},'unit_weight':'10','unit':'kg/m','source':'synthetic test','version':'1'})['success']; groups=bom_calculate(pid)['data']['groups']; assert len(groups)==2; assert next(x for x in groups if x['type']=='TS')['required_weight_kg']=='40'; assert next(x for x in groups if x['type']=='H')['required_weight_kg'] is None
 assert len(next(x for x in bom_procurement_calculate(pid)['data']['groups'] if x['type']=='TS')['alternatives'])==2
