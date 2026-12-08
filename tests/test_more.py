import json
import pytest
from bom.api import *
from bom.model import validate_part

@pytest.fixture
def pid(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); return bom_project_add('test')['data']['id']

def part(id='p',grade='G',**changes):
 p={'part_id':id,'description':'sheet','material':'steel','grade':grade,'type':'S','quantity':2,'dimensions':{'thickness':2,'width':1000,'length':2000}}; p.update(changes); return p

def test_sheet_and_grades(pid):
 assert bom_part_add(part(),pid)['success']; assert bom_part_add(part('q','H'),pid)['success']; w={'type':'S','grade':'G','dimensions':{'thickness':2},'unit_weight':'10','unit':'kg/m2','source':'manual reference','version':'v1'}; assert bom_weight_table_manage('add',w)['success']; groups=bom_procurement_calculate(pid)['data']['groups']; assert len(groups)==2; g=groups[0]; assert g['required_measure']=='4' and g['required_weight_kg']=='40'; a=g['alternatives'][0]; assert a['purchase_quantity']==1 and a['purchased_measure']=='4.5' and a['excess_measure']=='0.5' and a['purchase_weight_kg']=='45'; assert groups[1]['required_weight_kg'] is None

def test_conversions_and_invalid():
 p=part(unit='m',dimensions={'thickness':'.002','width':'1','length':'2'}); assert validate_part(p)['dimensions']=={'thickness':'2','width':'1000','length':'2000'}
 for d in ({'thickness':0,'width':1,'length':2},{'width':1,'length':2}):
  with pytest.raises(ValueError): validate_part(part(dimensions=d))

def test_persistence_backup_and_export(pid,tmp_path):
 assert bom_part_add(part(),pid)['success']; dest=tmp_path/'backup.sqlite'; assert bom_backup(dest)['success']; assert bom_project_reset(pid,True)['success']; assert not bom_part_list(pid)['data']; assert bom_restore(dest,True)['success']; assert len(bom_part_list(pid)['data'])==1
 f=tmp_path/'report.xlsx'; assert bom_project_export(f,pid)['success']; import openpyxl; assert len(openpyxl.load_workbook(f).sheetnames)==7; assert not bom_project_export(f,pid)['success']; assert bom_project_export(tmp_path/'report.csv',pid)['success']

def test_xlsx_import(pid,tmp_path):
 import openpyxl
 p=tmp_path/'in.xlsx'; wb=openpyxl.Workbook(); w=wb.active; w.append(['Part ID','Description','Material','Grade','Type','Qty','Diameter','Length']); w.append(['a','bar','steel','G','R',1,10,1000]); wb.save(p); assert len(bom_part_import(p,pid)['data']['imported'])==1

def test_piece_weight(pid):
 assert bom_part_add(part(),pid)['success']; assert bom_weight_table_manage('add',{'type':'S','grade':'G','dimensions':{'thickness':2,'width':1000,'length':2000},'unit_weight':'3.25','unit':'kg/piece','source':'ref','version':'1'})['success']; g=bom_calculate(pid)['data']['groups'][0]; assert g['required_weight_kg']=='6.5'; assert bom_procurement_calculate(pid)['data']['groups'][0]['alternatives'][0]['purchase_weight_kg'] is None

def test_precision_price_and_match(pid):
 p=part(type='R',dimensions={'diameter':10,'length':100},quantity=3); assert bom_part_add(p,pid)['success']
 assert bom_weight_table_manage('add',{'type':'R','grade':'G','dimensions':{'diameter':11},'unit_weight':'0.1','unit':'kg/m','source':'test','version':'1'})['success']; assert bom_calculate(pid)['data']['groups'][0]['required_weight_kg'] is None
 assert bom_weight_table_manage('add',{'type':'R','grade':'G','dimensions':{'diameter':10},'unit_weight':'0.1','unit':'kg/m','source':'test','version':'1'})['success']; assert bom_price_manage('add',{'type':'R','grade':'G','price':'0.2','currency':'GBP','effective_date':'2020-01-01'})['success']; g=bom_calculate(pid)['data']['groups'][0]; assert g['required_weight_kg']=='0.03' and g['required_cost']=='0.006'

def test_import_ambiguous(pid,tmp_path):
 f=tmp_path/'x.csv'; f.write_text('Part ID,Description,Material,Grade,Type,Quantity,Qty,Diameter,Length\n1,x,steel,G,R,1,1,10,100\n'); r=bom_part_import(f,pid); assert not r['success'] and 'Ambiguous' in r['errors'][0]; assert not bom_part_list(pid)['data']

@pytest.mark.parametrize('code,d', [('P',{'outer_diameter':10,'wall_thickness':5,'length':100}),('SHS',{'width':20,'height':20,'wall_thickness':10,'length':100}),('L',{'leg_a':5,'leg_b':10,'thickness':5,'length':100}),('H',{'height':10,'flange_width':5,'web_thickness':1,'flange_thickness':5,'length':100}),('CH',{'height':10,'flange_width':5,'web_thickness':5,'flange_thickness':1,'length':100})])
def test_invalid_geometry(code,d):
 with pytest.raises(ValueError): validate_part(part(type=code,dimensions=d))
