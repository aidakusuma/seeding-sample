"""Ngecek pengaruh listing yang ganti nama: total konten kalau nama listing dibatasi s/d 19 Des vs semua (cuma baca)."""
import os
import mesin_sv as m
from tombol_update import login, log
gc = login(); src = m.Sumber(gc)
asli = src.video; simp = {}
def video(bln, sid, brand, users, alias):
    k = (bln, brand)
    if k not in simp:
        simp[k] = asli(bln, sid, brand, users, alias)
    return simp[k]
src.video = video
for b in ("UHBS", "PONDS", "VASELINE", "GAL"):
    out = []
    for s in ("9999", "2026-12-19"):
        os.environ["NAMA_SAMPAI"] = s
        h = m.hitung(gc, b, src)
        t = {}
        for tab, rows in h["tab"].items():
            for r in rows:
                q = r["AH"][0]
                bl = m.ke_tgl(q).month if m.num(q) else 0
                x = t.setdefault(bl, [0, 0, 0]); x[0] += r["BE"][2]; x[1] += r["BE"][4]; x[2] += r["BE"][6]
        out.append(t)
    for bl in (10, 11, 12):
        log.info(f"NAMA {b} request {bl}: [okt,nov,des] semua nama={out[0].get(bl)} | nama s/d 19 Des={out[1].get(bl)}")
