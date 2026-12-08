from bom.db import connect, TYPES
from bom.model import validate_part
import pytest

def test_database(tmp_path):
    p=tmp_path/'x.sqlite'; c=connect(p); codes={r[0] for r in c.execute('select code from material_types')}; assert codes=={'S','P','R','L','SHS','RHS','TS','H','CH'}; c.close(); c=connect(p); assert c.execute('pragma foreign_keys').fetchone()[0]==1; c.close()
@pytest.mark.parametrize('code',list(TYPES))
def test_types(code):
    d={x:100 for x in TYPES[code][1]};
    for f in ('thickness','wall_thickness','web_thickness','flange_thickness'):
        if f in d: d[f]=5
    p=validate_part(dict(part_id='1',description='x',material='steel',grade='A',type=code,quantity=1,dimensions=d)); assert p['type']==code
