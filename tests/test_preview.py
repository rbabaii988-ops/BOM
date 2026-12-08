from bom import api

def test_preview_is_read_only_and_prevents_changed_file(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('x')['data']['id']; f=tmp_path/'a.csv'; f.write_text('part id,description,material,grade,type,quantity,diameter,length\na,x,steel,G,R,1,10,1000\nb,bad,steel,G,R,1,,1000\n')
 p=api.bom_part_import_preview(f,pid); assert p['success'] and len(p['data']['valid_rows'])==1 and len(p['data']['invalid'])==1; assert not api.bom_part_list(pid)['data']; f.write_text(f.read_text()+'c,x,steel,G,R,1,10,1000\n'); assert not api.bom_part_import(f,pid,expected_sha256=p['data']['sha256'])['success']; assert not api.bom_part_list(pid)['data']
 p=api.bom_part_import_preview(f,pid); r=api.bom_part_import(f,pid,expected_sha256=p['data']['sha256']); assert r['success'] and r['data']['imported']==['a','c'] and len(r['data']['invalid'])==1
