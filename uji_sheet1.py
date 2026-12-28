"""Cuma baca: hitung ulang semua brand lalu bandingin sama angka yang ada di activation (nggak nulis apa-apa)."""
import collections, re
import mesin_sv as m
from tombol_update import login, log, retry, ACT
gc = login(); src = m.Sumber(gc)
act = retry(lambda: gc.open_by_key(ACT), "buka activation")
for b in m.TABS:
    h = m.hitung(gc, b, src)
    lama = retry(lambda: act.worksheet(f"TRK_{b}_REKAP").get("A1:U24", value_render_option="UNFORMATTED_VALUE"), "baca rekap")
    beda, cth, tot = 0, [], 0
    for i in range(24 if len(m.TABS[b]) > 3 else 19):
        x = (list(lama[i]) if i < len(lama) else []) + [""] * 21
        for j in range(21):
            y = h["rekap"][i][j]
            if m.num(y):
                tot += 1
            if m.teks(x[j]) != m.teks(y):
                beda += 1
                cth.append((x[0], j, x[j], y))
    log.info(f"CEK {b}: {tot} angka, beda {beda} {cth[:6]}")
for bln, sid in m.ANALYTICS:
    c = collections.Counter()
    for r in src.mentah(bln, sid, "Sheet1" if bln == "DES" else "VASELINE")["vaseline"]:
        n = r[5].upper()
        if "DERMA" in n:
            c[(bool(re.search(r"(^|[^0-9])30 ?(G|M)", n)), r[5][:120])] += 1
    log.info(f"DERMA {bln}: {len(c)} listing, ada 30g/ml: {[k for k in c if k[0]]}")
    for k, v in c.most_common(8):
        log.info(f"DERMA    {bln} {v} {k[1]}")
