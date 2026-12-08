import json, subprocess, sys
from bom.api import *
import bom.api as api

def test_snapshots_update_and_archive(tmp_path, monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'test.sqlite')); pid=bom_project_add('Example')['data']['id']; path=tmp_path/'test_projects'/f'project-{pid}.json'; assert path.exists(); snap=json.loads(path.read_text(encoding='utf8')); assert snap['project']['id']==pid and snap['parts']==[]
 part={'part_id':'R1','description':'Bar','material':'steel','grade':'G','type':'R','quantity':2,'dimensions':{'diameter':10,'length':1000}}
 assert bom_part_add(part,pid)['success']; assert json.loads(path.read_text())['parts'][0]['quantity']==2
 assert bom_part_edit('R1',{'quantity':3},pid)['success']; assert json.loads(path.read_text())['parts'][0]['quantity']==3
 w={'type':'R','grade':'G','dimensions':{'diameter':10},'unit_weight':'1.25','unit':'kg/m','source':'test','version':'1'}; assert bom_weight_table_manage('add',w)['success']; assert json.loads(path.read_text())['reference_data']['material_weights'][0]['unit_weight']=='1.25'
 assert bom_calculate(pid)['success']; snap=json.loads(path.read_text()); assert snap['calculation_runs'][0]['results'][0]['required_weight_kg']=='3.75'
 assert bom_project_remove(pid,True)['success']; assert not path.exists(); archived=list((path.parent/'archive').glob('*.json')); assert len(archived)==1 and json.loads(archived[0].read_text())['project']['id']==pid

def test_failure_warning_and_repair(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'test.sqlite')); monkeypatch.setenv('BOM_PROJECT_JSON_DIR',str(tmp_path/'blocked')); (tmp_path/'blocked').write_text('do not overwrite')
 r=bom_project_add('saved'); assert r['success'] and r['warnings'] and len(bom_project_list()['data'])==1
 monkeypatch.setenv('BOM_PROJECT_JSON_DIR',str(tmp_path/'fixed')); assert bom_sync_project_json()['success']; assert (tmp_path/'fixed'/'project-1.json').exists()

def test_protect_unrelated_file(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'test.sqlite')); folder=tmp_path/'test_projects'; folder.mkdir(); file=folder/'project-1.json'; file.write_text('{"important":"data"}')
 r=bom_project_add('p'); assert r['success'] and r['warnings']; assert json.loads(file.read_text())=={'important':'data'}

