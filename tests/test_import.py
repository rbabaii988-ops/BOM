from bom.api import *
def test_import(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'d')); pid=bom_project_add('p')['data']['id']; f=tmp_path/'a.csv'; f.write_text('Part ID,Description,Material,Grade,Type,Qty,Diameter,Length\n1,bar,steel,A,R,2,10,1000\n2,bad,steel,A,R,2,,1000\n'); r=bom_part_import(f,pid); assert r['success'] and len(r['data']['imported'])==1 and len(r['data']['invalid'])==1
