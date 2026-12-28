"""UJI template Q1: isi data PALSU -> bandingin semua rekap sama hitungan Python -> cetak PDF -> data palsu dihapus lagi."""
import os, sys, time, random, datetime as dt, collections, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bikin_template import *
import requests
random.seed(7)
gc = login(); q1 = retry(lambda: gc.open_by_key(Q1), "buka Q1", n=10)
E0 = dt.date(1899, 12, 30); ser = lambda d: (d - E0).days
PRD = [("111", "PRODUK UJI A & B 100ML"), ("222", "PRODUK UJI C 50G"), ("333", "PRODUK UJI D")]
KAT = ["TOP ", "Mid", "Mass + New Creator", "Paid", "", "Proderma TOP"]
def tier(k):
    k = k.upper()
    return "TOP" if "TOP" in k else "MID" if "MID" in k else "MASS" if re.search("MASS|NEW", k) else "PAID/LAINNYA"
ROW, DWK = {}, collections.defaultdict(int)
for b, _ in BRAND:
    rows = []
    for i in range(400):
        m = random.choice([1, 1, 1, 2, 2, 3]); d = dt.date(2027, m, random.randint(1, 28)); ar = d + dt.timedelta(random.randint(3, 20)) if random.random() < .8 else None
        u = f"uji_{random.randint(1, 260)}"; k = random.choice(KAT); pc, nm = random.choice(PRD)
        v, g, l = [0]*3, [0]*3, [0]*3; lg = 0
        if ar and random.random() < .6:
            for x in range(m - 1, 3):
                v[x] = random.randint(0, 6); g[x] = v[x] * random.randint(0, 9000)
                if random.random() < .15: l[x] = random.randint(1, 4); lg += 50000
                for jn, tot in (("SV", v[x]), ("LS", l[x])):
                    for _ in range(tot): DWK[(f"{b} {tier(k)}", BLN[m-1][0], jn, f"{BLN[x][0]} W{random.randint(1,5)}", u)] += 1
        rows.append(dict(d=d, ar=ar, m=m, u=u, k=k, t=tier(k), pc=pc, nm=nm, v=v, g=g, l=l, lg=lg))
    ROW[b] = rows
data = []
for b, _ in BRAND:
    R = ROW[b]; n = H0 + len(R) - 1; t = cs(b)
    data += [(t, "A14", [[ser(r["d"]), ser(r["ar"]) if r["ar"] else "", "PIC", r["k"], r["u"], "https://www.tiktok.com/@" + r["u"], b, r["pc"], r["nm"]] for r in R]),
             (t, "AF14", [[r["v"][0], r["g"][0], r["v"][1], r["g"][1]] for r in R]), (t, "AK14", [[r["v"][2], r["g"][2], *r["l"], r["lg"]] for r in R])]
data.append((DW, "A2", [[*k, v] for k, v in DWK.items()]))
salah = []
try:
    tulis(q1, data); log.info(f"data uji ditulis ({len(DWK)} baris DATA_WEEK), nunggu hitung"); time.sleep(45)
    def ambil(a): return retry(lambda: q1.values_get(a, params={"valueRenderOption": "UNFORMATTED_VALUE"}), "baca").get("values", [])
    def cek(nama, dapat, harap):
        try: ok = abs(float(dapat or 0) - float(harap)) < .01
        except Exception: ok = False
        cek.n += 1
        if not ok: salah.append(f"{nama}: sheet={dapat!r} harusnya={harap}")
    cek.n = 0
    uniq = lambda it: len(set(it))
    for b, _ in BRAND:
        v = ambil(f"'{cs(b)}'!E1:T12"); v = [r + [""] * 16 for r in v]
        for i in range(3):
            R = [r for r in ROW[b] if r["m"] == i + 1]; F, Q = 1 + i, 13 + i
            tot = lambda r: sum(r["v"]) + sum(r["l"])
            usr = collections.defaultdict(list)
            for r in R: usr[r["u"]].append(tot(r))
            h = [uniq(r["u"] for r in R), uniq(r["u"] for r in R if tot(r)), 5 * len(R), sum(map(tot, R)), sum(sum(r["g"]) + r["lg"] for r in R), len(R), sum(tot(r) > 0 for r in R), None,
                 sum(tot(r) > 4 for r in R), sum(min(x) >= 5 for x in usr.values()), uniq(r["u"] for r in R if tot(r)) / max(1, uniq(r["u"] for r in R))]
            for k, x in enumerate(h):
                if x is not None: cek(f"{b} {BLN[i][0]} F{k+2}", v[k + 1][F], x)
            h = [uniq(r["u"] for r in R), uniq(r["u"] for r in R if sum(r["v"])), sum(sum(r["v"]) for r in R), sum(sum(r["g"]) for r in R), uniq(r["u"] for r in R if sum(r["l"])), sum(sum(r["l"]) > 0 for r in R),
                 sum(sum(r["l"]) for r in R), sum(r["lg"] for r in R), uniq(r["u"] for r in R if tot(r)), sum(sum(r["g"]) + r["lg"] for r in R)]
            for k, x in enumerate(h): cek(f"{b} {BLN[i][0]} R{k+2}", v[k + 1][Q], x)
        # recap by sampel
        v = [r + [""] * 62 for r in ambil(f"'{rbs(b)}'!A1:BI20")]
        for kol, t, bl in (("A", "TOP", [("B", "scvg"), ("F", "scvg"), ("J", "sacvg")]), ("P", "MASS", [("Q", "sctvg"), ("V", "sctvg"), ("AA", "sacvg")]),
                           ("AG", "PAID/LAINNYA", [("AH", "scvg"), ("AL", "scvg"), ("AP", "scvg")]), ("AW", "MID", [("AX", "scvg"), ("BB", "scvg"), ("BF", "scvg")])):
            ada = {r[ci(kol)] for r in v[5:] if r[ci(kol)]}; cek(f"{b} RBS {t} jml sku", len(ada), uniq(r["nm"] for r in ROW[b] if r["t"] == t))
            for r0 in v[5:]:
                nm = r0[ci(kol)]
                if not nm: continue
                for i, (k0, isi) in enumerate(bl):
                    R = [r for r in ROW[b] if r["t"] == t and r["m"] == i + 1 and r["nm"] == nm]
                    h = {"s": len(R), "a": sum(bool(r["ar"]) for r in R), "c": uniq(r["u"] for r in R), "t": 5 * len(R), "v": sum(sum(r["v"]) + sum(r["l"]) for r in R), "g": sum(sum(r["g"]) + r["lg"] for r in R)}
                    for j, x in enumerate(isi): cek(f"{b} RBS {t} {nm} {BLN[i][0]} {x}", r0[ci(k0) + j], h[x])
    # recap week
    v = [r + [""] * 40 for r in ambil(f"'{RW}'!A1:AI200")]
    for i in range(3):
        wk = WK[i * 5:]
        for jn, t0 in (("ALL", RW_ALL[i]), ("SV", RW_SV[i]), ("LS", RW_LS[i])):
            X = [(k, n) for k, n in DWK.items() if k[1] == BLN[i][0] and (jn == "ALL" or k[2] == jn)]
            for q, lb in enumerate([x[2] for x in LBL] + [None]):
                Y = [(k, n) for k, n in X if lb is None or k[0] == lb]; r = v[t0 + 1 + q]
                for j, w in enumerate(wk):
                    cek(f"RW {jn} {BLN[i][0]} {lb} {w}", r[1 + j], sum(n for k, n in Y if k[3] == w)); cek(f"RW uniq {jn} {BLN[i][0]} {lb} {w}", r[19 + j], uniq(k[4] for k, n in Y if k[3] == w))
                cek(f"RW {jn} {BLN[i][0]} {lb} total", r[1 + len(wk)], sum(n for k, n in Y)); cek(f"RW uniq {jn} {BLN[i][0]} {lb} total", r[19 + len(wk)], uniq(k[4] for k, n in Y))
                if jn == "SV": cek(f"RW total V+LS {lb}", r[2 + len(wk)], sum(n for k, n in DWK.items() if k[1] == BLN[i][0] and (lb is None or k[0] == lb)))
    S = [(b, r) for b, _ in BRAND for r in ROW[b]]
    for q, t in enumerate(TIER):
        for i in range(3):
            R = [r for b, r in S if r["t"] == t and r["m"] == i + 1]; x = v[RW_TIER + 1 + q][1 + i * 4:]
            cek(f"TIER {t} {i} creator", x[0], uniq(r["u"] for r in R if r["ar"])); cek(f"TIER {t} {i} target", x[1], 5 * len(R)); cek(f"TIER {t} {i} aktual", x[2], sum(sum(r["v"]) for r in R))
    # ringkasan
    v = [r + [""] * 20 for r in ambil(f"'{RS}'!A1:N80")]
    for i in range(3):
        T = [0] * 8
        for q, (b, t, _) in enumerate(LBL):
            R = [r for r in ROW[b] if r["t"] == t and r["m"] == i + 1]; x = v[RS_BLOK[i] + 1 + q]
            h = [uniq(r["u"] for r in R), uniq(r["u"] for r in R if r["ar"]), len(R), sum(sum(r["v"]) for r in R), uniq(r["u"] for r in R if sum(r["l"])), sum(sum(r["l"]) for r in R), sum(r["lg"] for r in R), uniq(r["u"] for r in R if sum(r["l"]) + sum(r["v"]))]
            T = [p + z for p, z in zip(T, h)]
            for nm, dp, hr in zip("req dikirim sample sow lsC lsS lsG aktif".split(), x[2:6] + x[10:14], h): cek(f"RS {b} {t} {i} {nm}", dp, hr)
        x = v[RS_BLOK[i] + 21]
        for nm, dp, hr in zip("req dikirim sample sow lsC lsS lsG aktif".split(), x[2:6] + x[10:14], T): cek(f"RS TOTAL {i} {nm}", dp, hr)
    log.info(f"CEK: {cek.n} angka, salah {len(salah)}")
    for x in salah[:40]: log.info("  SALAH " + x)
    # error di semua tab
    for t in SEMUA:
        e = [(rowcol_to_a1(i + 1, j + 1), x) for i, r in enumerate(ambil(f"'{t}'!A1:BJ205")) for j, x in enumerate(r) if isinstance(x, str) and re.match(r"#(REF|N/A|VALUE|ERROR|DIV|NAME|NUM)", x)]
        if e: log.info(f"  ERROR {t}: {len(e)} {e[:5]}")
    # cetak
    os.makedirs("cetak", exist_ok=True)
    cr = gc.http_client.auth if hasattr(gc, "http_client") else gc.auth
    from google.auth.transport.requests import Request
    if not cr.valid: cr.refresh(Request())
    gid = {w.title: w.id for w in q1.worksheets()}
    for t, a in ((RS, "A1:N80"), (RW, "A1:AI200"), (rbs("VASELINE"), "A1:BI25"), (cs("VASELINE"), "A1:AT30"), (cs("GAL"), "A1:T25")):
        u = f"https://docs.google.com/spreadsheets/d/{Q1}/export?format=pdf&gid={gid[t]}&range={a}&size=0&portrait=false&fitw=true&gridlines=true&top_margin=0.2&bottom_margin=0.2&left_margin=0.2&right_margin=0.2"
        p = requests.get(u, headers={"Authorization": "Bearer " + cr.token}, timeout=180)
        log.info(f"  cetak {t}: {p.status_code} {len(p.content)}")
        if p.ok: open(f"cetak/{t.replace(' ', '_').replace('&', 'n')}.pdf", "wb").write(p.content)
finally:
    rg = []
    for b, _ in BRAND: rg += [f"'{cs(b)}'!A14:I", f"'{cs(b)}'!AF14:AI", f"'{cs(b)}'!AK14:AP"]
    retry(lambda: q1.values_batch_clear(body={"ranges": rg + [f"{DW}!A2:F"]}), "hapus data uji")
    time.sleep(10)
    sisa = sum(len(q1.values_get(a).get("values", [])) for a in rg + [f"{DW}!A2:F"])
    log.info(f"data uji dihapus, sisa baris: {sisa}")
