"""Rapihin tampilan template Q1 (cuma format, nggak nyentuh angka/rumus)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bikin_template import *
gc = login(); q1 = retry(lambda: gc.open_by_key(Q1), "buka Q1", n=10)
ws = {w.title: w for w in q1.worksheets()}
for w in q1.fetch_sheet_metadata()["sheets"]:
    log.info(f"  {w['properties']['index']} {w['properties']['title']} hidden={w['properties'].get('hidden', False)}")
putih, abu = {"red": 1, "green": 1, "blue": 1}, {"red": .957, "green": .965, "blue": .984}
r, s = [], ws[RW].id
bg = lambda a, b, c1, c2, w: {"repeatCell": {"range": rng(s, a, b, c1, c2), "cell": {"userEnteredFormat": {"backgroundColor": w}}, "fields": "userEnteredFormat.backgroundColor"}}
for i in range(3):
    n = 15 - 5 * i
    for jn, t0 in (("ALL", RW_ALL[i]), ("SV", RW_SV[i]), ("LS", RW_LS[i])):
        for k in range(4):
            w = abu if k % 2 else putih
            r += [bg(t0 + 2 + 4 * k, t0 + 5 + 4 * k, "A", cn(1 + n + (jn == "SV")), w), bg(t0 + 2 + 4 * k, t0 + 5 + 4 * k, "S", cn(19 + n), w)]
        if jn == "ALL" and i:
            r.append(bg(t0 + 1, t0 + 18, cn(2 + n), cn(2 + n), putih))
        if jn == "SV":   # kolom Total Video + LS sama gayanya kayak Total
            r.append({"copyPaste": {"source": rng(s, t0 + 1, t0 + 18, cn(1 + n), cn(1 + n)), "destination": rng(s, t0 + 1, t0 + 18, cn(2 + n), cn(2 + n)), "pasteType": "PASTE_FORMAT"}})
for b, _ in BRAND:
    r.append({"updateDimensionProperties": {"range": {"sheetId": ws[rbs(b)].id, "dimension": "COLUMNS", "startIndex": ci("AW"), "endIndex": ci("AW") + 1}, "properties": {"pixelSize": 336}, "fields": "pixelSize"}})
    r.append({"repeatCell": {"range": rng(ws[cs(b)].id, 12, 12, "F", "H"), "cell": {"userEnteredFormat": {"horizontalAlignment": "CENTER"}}, "fields": "userEnteredFormat.horizontalAlignment"}})
req(q1, r); log.info("rapih")
