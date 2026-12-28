"""Bandingin hasil mesin_sv.py dengan rumus di tracker (cuma baca, nggak nulis apa-apa)."""
import collections
import os
import sys

import mesin_sv as m
from tombol_update import login, log, retry

gc = login()
src = m.Sumber(gc)
opt = {"value_render_option": "UNFORMATTED_VALUE", "date_time_render_option": "SERIAL_NUMBER"}


def sama(a, b):
    if m.num(a) and m.num(b):
        return abs(a - b) < 0.51
    return m.teks(a).strip() == m.teks(b).strip()


for brand in (os.environ.get("BRAND") or "GAL,PONDS").split(","):
    log.info(f"===== {brand}")
    h = m.hitung(gc, brand, src)
    trk = retry(lambda: gc.open_by_key(m.TRK[brand]), "buka tracker")
    R = retry(lambda: trk.worksheet("REKAP_BRAND").get("A1:W", **opt), "REKAP")
    beda = 0
    for i in range(24 if len(m.TABS[brand]) > 3 else 19):
        a = (list(R[i]) if i < len(R) else [])[:21]
        b = h["rekap"][i][:21]
        a += [""] * (21 - len(a))
        for j in range(21):
            if not sama(a[j], b[j]):
                beda += 1
                if beda <= 25:
                    log.info(f"   REKAP baris {i+1} kol {j+1} {b[0]}: tracker={a[j]} mesin={b[j]}")
    log.info(f"  REKAP angka beda: {beda}")
    ua = {r[22] for r in R[1:] if len(r) > 22 and r[22]}
    ub = {r[22] for r in h["rekap"][1:] if r[22]}
    log.info(f"  unq tracker {len(ua)} mesin {len(ub)} beda {len(ua ^ ub)} {list(ua ^ ub)[:4]}")
    wa = {r[0] for r in retry(lambda: trk.worksheet("WK_UNQ").get("A2:A"), "WK") if r}
    wb = {r[0] for r in h["wk"][1:]}
    log.info(f"  WK_UNQ tracker {len(wa)} mesin {len(wb)} cuma-tracker {len(wa-wb)} cuma-mesin {len(wb-wa)} {list(wa ^ wb)[:4]}")
    for t, _ in m.TABS[brand]:
        ws = trk.worksheet(t)
        for c1, c2 in (("A", "H"), ("L", "L"), ("R", "AB"), ("BE", "BJ"), ("BK", "BL"), ("AC", "AC")):
            a = retry(lambda: ws.get(f"{c1}2:{c2}", **opt), f"{t} {c1}")
            while a and not any(str(x).strip() for x in a[-1]):
                a.pop()
            b = m.kolom(h["tab"][t], c1, c2)
            w = len(b[0]) if b else 1
            c = collections.Counter()
            cth = []
            for i in range(max(len(a), len(b))):
                x = (list(a[i]) if i < len(a) else []) + [""] * w
                y = b[i] if i < len(b) else [""] * w
                for j in range(w):
                    if not sama(x[j], y[j]):
                        c[j] += 1
                        if len(cth) < 4:
                            cth.append((i + 2, j, x[j], y[j]))
                    elif type(x[j]) is str and x[j] != "" and not isinstance(y[j], str):
                        c[f"tipe{j}"] += 1
            log.info(f"  {t} {c1}:{c2} baris {len(a)} vs {len(b)} beda {dict(c)} {str(cth)[:500] if cth else ''}")
