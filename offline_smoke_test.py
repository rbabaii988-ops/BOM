"""Dependency-free checks of core BOM behavior; not a replacement for pytest."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from bom import api

class OfflineCoreChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='bom-offline-check-')
        self.old_db = os.environ.get('BOM_DATABASE')
        self.old_json = os.environ.get('BOM_PROJECT_JSON_DIR')
        os.environ['BOM_DATABASE'] = str(Path(self.temp.name) / 'test.sqlite')
        os.environ['BOM_PROJECT_JSON_DIR'] = str(Path(self.temp.name) / 'snapshots')
    def tearDown(self):
        for k,old in [('BOM_DATABASE',self.old_db),('BOM_PROJECT_JSON_DIR',self.old_json)]:
            if old is None: os.environ.pop(k,None)
            else: os.environ[k]=old
        self.temp.cleanup()
    def ok(self, result):
        self.assertTrue(result['success'], result)
        self.assertEqual(result['warnings'], [], result)
        return result['data']
    def project(self): return self.ok(api.bom_project_add('Offline test'))['id']
    def part(self):
        return {'part_id':'R1','description':'test bar','material':'test steel','grade':'G','type':'R','quantity':2,'dimensions':{'diameter':10,'length':1000}}
    def test_project_persistence_and_isolation(self):
        a=self.project(); b=self.ok(api.bom_project_add('Other'))['id']; self.ok(api.bom_project_start(a)); self.ok(api.bom_part_add(self.part(),a))
        self.assertEqual(len(self.ok(api.bom_part_list(a))),1); self.assertEqual(self.ok(api.bom_part_list(b)),[])
        command=[sys.executable,'-c','import json; from bom import bom_project_list; print(json.dumps(bom_project_list()))']
        data=json.loads(subprocess.run(command,capture_output=True,text=True,check=True).stdout)
        self.assertTrue(data['success']); self.assertEqual(len(data['data']),2)
    def test_part_validation_and_json(self):
        pid=self.project(); p=self.part(); self.ok(api.bom_part_add(p,pid)); self.ok(api.bom_part_edit('R1',{'quantity':3},pid))
        file=Path(os.environ['BOM_PROJECT_JSON_DIR'])/f'project-{pid}.json'; self.assertEqual(json.loads(file.read_text(encoding='utf-8'))['parts'][0]['quantity'],3)
        p['part_id']='invalid'; p['dimensions']={'diameter':0,'length':1000}; self.assertFalse(api.bom_part_add(p,pid)['success']); self.assertEqual(len(self.ok(api.bom_part_list(pid))),1)
    def test_missing_and_exact_weight_and_decimal_cost(self):
        pid=self.project(); self.ok(api.bom_part_add(self.part(),pid)); g=self.ok(api.bom_calculate(pid))['groups'][0]
        self.assertIsNone(g['required_weight_kg']); self.assertIn('MISSING_WEIGHT_DATA',g['exceptions']); self.assertIn('MISSING_PRICE_DATA',g['exceptions'])
        self.ok(api.bom_weight_table_manage('add',{'type':'R','grade':'G','dimensions':{'diameter':10},'unit_weight':'2.5','unit':'kg/m','source':'synthetic test reference','version':'test'}))
        self.ok(api.bom_price_manage('add',{'type':'R','grade':'G','price':'1.20','currency':'GBP','effective_date':'2020-01-01'}))
        g=self.ok(api.bom_calculate(pid))['groups'][0]; self.assertEqual(g['required_weight_kg'],'5'); self.assertEqual(g['required_cost'],'6')
    def test_stock_alternatives_not_silently_selected(self):
        pid=self.project(); self.ok(api.bom_part_add(self.part(),pid))
        self.ok(api.bom_weight_table_manage('add',{'type':'R','grade':'G','dimensions':{'diameter':10},'unit_weight':'2.5','unit':'kg/m','source':'synthetic test reference','version':'test'}))
        g=self.ok(api.bom_procurement_calculate(pid))['groups'][0]; self.assertIsNone(g['selected']); self.assertIn('AMBIGUOUS_STOCK_SELECTION',g['procurement_exceptions'])
        alt=next(x for x in g['alternatives'] if x['stock_dimensions_mm']['length']=='6000'); self.assertEqual(alt['purchase_quantity'],1); self.assertEqual(alt['purchase_weight_kg'],'15')
    def test_sheet_area(self):
        pid=self.project(); p={'part_id':'S1','description':'sheet','material':'steel','grade':'G','type':'S','quantity':2,'dimensions':{'thickness':2,'width':1000,'length':2000}}
        self.ok(api.bom_part_add(p,pid)); self.ok(api.bom_weight_table_manage('add',{'type':'S','grade':'G','dimensions':{'thickness':2},'unit_weight':'10','unit':'kg/m2','source':'synthetic test reference','version':'test'}))
        g=self.ok(api.bom_procurement_calculate(pid))['groups'][0]; self.assertEqual(g['required_measure'],'4'); self.assertEqual(g['required_weight_kg'],'40')
        alt=next(x for x in g['alternatives'] if x['stock_dimensions_mm']=={'width':'1500','length':'3000'}); self.assertEqual(alt['purchased_measure'],'4.5'); self.assertEqual(alt['purchase_weight_kg'],'45')
    def test_rhs_is_separate_and_validated(self):
        pid=self.project(); dims={'width':100,'height':50,'wall_thickness':4,'length':1000}
        p={'part_id':'rhs','description':'rectangular tube','material':'steel','grade':'G','type':'RHS','quantity':1,'dimensions':dims}
        self.ok(api.bom_part_add(p,pid)); p2=dict(p,part_id='shs',type='SHS'); self.ok(api.bom_part_add(p2,pid))
        groups=self.ok(api.bom_calculate(pid))['groups']; self.assertEqual({g['type'] for g in groups},{'RHS','SHS'})
        p3=dict(p,part_id='bad',dimensions={'width':100,'height':50,'wall_thickness':25,'length':1000})
        self.assertFalse(api.bom_part_add(p3,pid)['success'])
    def test_t_section_validation_and_isolation(self):
        pid=self.project(); dims={'height':100,'flange_width':80,'web_thickness':6,'flange_thickness':8,'length':2000}
        p={'part_id':'T1','description':'tee','material':'steel','grade':'G','type':'TS','quantity':2,'dimensions':dims}
        self.ok(api.bom_part_add(p,pid)); self.ok(api.bom_part_add(dict(p,part_id='H1',type='H'),pid))
        groups=self.ok(api.bom_calculate(pid))['groups']; self.assertEqual({g['type'] for g in groups},{'TS','H'})
        self.assertFalse(api.bom_part_add(dict(p,part_id='bad',dimensions={**dims,'flange_thickness':100}),pid)['success'])
    def test_backup_restore(self):
        pid=self.project(); self.ok(api.bom_part_add(self.part(),pid)); target=Path(self.temp.name)/'backup.sqlite'; self.ok(api.bom_backup(target)); self.ok(api.bom_project_reset(pid,True)); self.assertEqual(self.ok(api.bom_part_list(pid)),[])
        self.ok(api.bom_restore(target,True)); self.assertEqual(len(self.ok(api.bom_part_list(pid))),1)

if __name__=='__main__':
    print('Offline smoke tests use temporary data and synthetic weights and prices.\n'
          'They do not test pandas, openpyxl, CSV/XLSX import/export or the full pytest suite.', flush=True)
    unittest.main(verbosity=2)
