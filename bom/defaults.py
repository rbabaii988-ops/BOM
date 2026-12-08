"""Small, explicitly versioned historical reference set, not a complete ISO catalogue."""
from .db import dumps, now

ISO_SOURCE='ISO 657-1:1989 Table 1 (withdrawn; verify against current ISO 657-1:2026): https://cdn.standards.iteh.ai/samples/4791/8d2ff87455334adab701e0f67759aa14/ISO-657-1-1989.pdf'
ISO_STATUS='https://www.iso.org/standard/4791.html'
# Direct transcription of five nominal hot-rolled angle masses from Table 1.
ANGLES=[('45','4','2.74'),('45','5','3.38'),('50','4','3.06'),('50','5','3.77'),('50','6','4.47')]
def seed(c):
    if c.execute("SELECT 1 FROM metadata WHERE key='historic_iso_reference_v1'").fetchone(): return
    t=now()
    c.execute('INSERT OR IGNORE INTO material_densities(material,grade,density,unit,source,version,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)',('Structural steel','', '7850','kg/m3','ISO 657-1:1989 Table 1 note 3 (nominal steel density); '+ISO_STATUS,'ISO 657-1:1989 withdrawn; reference only',t,t))
    for leg,thick,weight in ANGLES:
        d={'leg_a':leg,'leg_b':leg,'thickness':thick}
        c.execute('INSERT INTO default_weight_catalog(type,dimensions,unit_weight,unit,source,version,status) VALUES(?,?,?,?,?,?,?)',('L',dumps(d),weight,'kg/m',ISO_SOURCE,'ISO 657-1:1989','WITHDRAWN_REFERENCE_ONLY'))
    c.execute("INSERT INTO metadata(key,value) VALUES('historic_iso_reference_v1',?)",(t,))
