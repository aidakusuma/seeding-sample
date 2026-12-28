"""Cuma baca: (1) video Des dari Sheet1 harus sama persis dengan tab bantu, (2) cari listing buat SKU yang belum di-mapping."""
import collections, re
import mesin_sv as m
from tombol_update import login, log
gc = login(); src = m.Sumber(gc)
SID = dict(m.ANALYTICS)["DES"]
for b in m.TABS:
    users = {m.nama_user(r[8]).lower() for _, t in m.TABS[b] for r in src.rbp(t)} - {""}
    x = collections.Counter(src.video("DES", SID, b, users, {}, tab="Sheet1"))
    y = collections.Counter(src.video("DES", SID, b, users, {}, tab=b))
    log.info(f"BANDING {b}: Sheet1 {sum(x.values()):,} tab {sum(y.values()):,} beda {sum((x - y).values()) + sum((y - x).values())}")
for bln, sid in m.ANALYTICS:
    d = src.mentah(bln, sid, "Sheet1" if bln == "DES" else "VASELINE")["vaseline"]
    for nama, rx in (("PRODERMA30", r"PRO ?DERMA.*(^|[^0-9])30 ?(G|GR|GRAM|ML)([^A-Z]|$)"), ("LUMI", r"LUMI"), ("330", r"330 ?ML")):
        c = collections.Counter()
        for r in d:
            if re.search(rx, r[5].upper()):
                c[(r[3], r[5][:170])] += 1
        log.info(f"CARI {bln} {nama}: {len(c)} listing, {sum(c.values()):,} baris")
        for (pid, n), k in c.most_common(12):
            log.info(f"CARI    {bln} {nama} {k} {pid} {n}")
