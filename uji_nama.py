"""Ngecek pengaruh listing yang ganti nama: gabung vs per_bulan vs per_video (cuma baca)."""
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
for b in ("UHBS", "PONDS", "GAL", "VASELINE"):
    for s in ("gabung", "per_bulan", "per_video"):
        os.environ["COCOK"] = s
        h = m.hitung(gc, b, src)
        for i in list(range(1, 4)) + list(range(11, 14)) + ([20, 21] if len(h["rekap"]) > 21 and "MID" in str(h["rekap"][20][0]) else []):
            r = h["rekap"][i]
            log.info(f"MGG {s} {r[0]}: " + " ".join(str(int(x or 0)) for x in r[1:16]))
