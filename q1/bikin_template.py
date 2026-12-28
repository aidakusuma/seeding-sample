"""BIKIN TEMPLATE Q1 2027 (sekali jalan). File Q4 cuma DIBACA/di-copy tabnya, nggak diubah.
Tab lama yang sudah ada di file Q1 (CALENDAR, Tiering Q1, dst) nggak disentuh.
LANGKAH=bikin | uji | bersih"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tombol_update import login, log, retry
from gspread.utils import a1_to_rowcol, rowcol_to_a1

Q4 = "1UYOjJGkU6T5_wEh4A7q55gjpGKiN9Zl5X8JvhURRaRE"
Q1 = "1ikLCebYzDM-PgkpOKb1Mcdi4n09qPKG3WJBaWSUPzuE"
BRAND = [("VASELINE", 20000), ("UHBS", 20000), ("PONDS", 10000), ("GAL", 5000)]
TIER = ["TOP", "MID", "MASS", "PAID/LAINNYA"]
BLN = [("Jan", "JANUARI", "January", "DATE(2027,1,1)", "DATE(2027,2,1)"),
       ("Feb", "FEBRUARI", "February", "DATE(2027,2,1)", "DATE(2027,3,1)"),
       ("Mar", "MARET", "March", "DATE(2027,3,1)", "DATE(2027,4,1)")]
V, G, L, LG = ["AF", "AH", "AK"], ["AG", "AI", "AL"], ["AM", "AN", "AO"], "AP"   # video, gmv, sesi LS per bulan posting, gmv live
H0 = 14  # baris data pertama
cs = lambda b: f"{b} CONTENT SAMPLING"
RS, RW, DW = "Ringkasan Seeding SOW", "RECAP WEEK & TIER", "DATA_WEEK"
rbs = lambda b: "Recap by Sampel " + {"VASELINE": "Vaseline", "UHBS": "UHBS", "PONDS": "Ponds", "GAL": "GAL"}[b]
SEMUA = [RS, RW] + [rbs(b) for b, _ in BRAND] + [cs(b) for b, _ in BRAND] + [DW]
ci = lambda c: a1_to_rowcol(c + "1")[1] - 1
cn = lambda i: rowcol_to_a1(1, i + 1)[:-1]


def rng(sid, r1, r2, c1, c2):  # baris 1-based inklusif, kolom huruf inklusif
    return {"sheetId": sid, "startRowIndex": r1 - 1, "endRowIndex": r2, "startColumnIndex": ci(c1), "endColumnIndex": ci(c2) + 1}


def req(sh, r):
    for k in range(0, len(r), 60):
        retry(lambda: sh.batch_update({"requests": r[k:k + 60]}), "batch_update")


def tulis(sh, data):
    data = [{"range": f"'{t}'!{a}", "values": v} for t, a, v in data]
    for k in range(0, len(data), 150):
        retry(lambda: sh.values_batch_update({"valueInputOption": "USER_ENTERED", "data": data[k:k + 150]}), "tulis")


def bersihkan(sid, meta):
    r = [{"updateCells": {"range": {"sheetId": sid}, "fields": "userEnteredValue,note"}}]
    for b in meta.get("bandedRanges", []):
        r.append({"deleteBanding": {"bandedRangeId": b["bandedRangeId"]}})
    for p in meta.get("protectedRanges", []):
        r.append({"deleteProtectedRange": {"protectedRangeId": p["protectedRangeId"]}})
    if "basicFilter" in meta:
        r.append({"clearBasicFilter": {"sheetId": sid}})
    g = meta["properties"]["gridProperties"]
    for dim, n in (("ROWS", g["rowCount"]), ("COLUMNS", g["columnCount"])):
        r.append({"updateDimensionProperties": {"range": {"sheetId": sid, "dimension": dim, "startIndex": 0, "endIndex": n},
                                                "properties": {"hiddenByUser": False}, "fields": "hiddenByUser"}})
    return r


def ins(sid, dim, at, n=1, before=True):
    return {"insertDimension": {"range": {"sheetId": sid, "dimension": dim, "startIndex": at, "endIndex": at + n}, "inheritFromBefore": before}}


def dele(sid, dim, a, b):
    return {"deleteDimension": {"range": {"sheetId": sid, "dimension": dim, "startIndex": a, "endIndex": b}}}


# ---------- rumus tab CONTENT SAMPLING ----------
def isi_content():
    o = lambda c: f"{c}{H0}:{c}"
    nz = lambda cols: "+".join(f"IFERROR({o(c)}*1,0)" for c in cols)
    d = [("E1", [[f"=\"Cut off \"&UPPER(TEXT('{RS}'!$M$3,\"d mmm\"))", "January", "February", "March", "creator unik: total kreator yang dikirim sample"]]),
         ("Q1", [["RECAP SEMUA (SV + LS)", "January", "February", "March"]]),
         ("I2", [["#sample: jumlah produk yang dikirim"], ["creator post: creator yang sudah bikin video (meskipun hanya 1, belum mandatory 5/produk)"],
                 ["expected konten: jumlah sample dikali 5"], ["total konten: jumlah konten dari keseluruhan kreator yg posting sesuai produk"],
                 ["sample yg sudah ada video: total sample yang sudah ada video, kalau semua sudah ada video nya, akan sesuai dgn jumlah sample yg dikirim"]]),
         ("E2", [["#Creator request (per brand)"], ["#creator aktif (unik) (post video / live, min 1)"], ["expected total konten"],
                 ["total konten real (video + sesi LS)"], ["total GMV real SV + LS (Rp)"], ["#sample"], ["#sample yang sudah ada konten video/LS (min 1)"],
                 ["Sesuai mandatory"], ["#sample yang sudah ada konten video/LS (min 5)"], ["#creator konten video/LS (unik) (min 5/sample)"], ["% creator create content"]]),
         ("Q2", [["SV · #creator (unik)"], ["SV · #creator post video (min 1)"], ["SV · total konten real"], ["SV · total GMV real (Rp)"],
                 ["LS · #creator sudah live (min 1)"], ["LS · #sample sudah ada LS (min 1)"], ["LS · total sesi LS (per sample)"], ["LS · total GMV live (Rp)"],
                 ["TOTAL · #creator aktif (post video / live)"], ["TOTAL · GMV (SV + LS) (Rp)"],
                 ["E–H = overall (SV + LS); tabel ini rincian SV vs LS. Per bulan request sample. Rincian per TOP / MID / MASS ada di Ringkasan Seeding SOW."]])]
    for i, (_, _, _, a, b) in enumerate(BLN):
        k, q = "FGH"[i], "RST"[i]
        v, g, l = V[i:], G[i:], L[i:]
        w = f"{o('A')}>={a},{o('A')}<{b}"
        wm = f"({o('A')}>={a})*({o('A')}<{b})"
        uq = lambda x, kond: f"=ARRAYFORMULA(IFERROR(ROWS(UNIQUE(FILTER({x},{o('E')}<>\"\",{kond},{w}))),0))"
        us = f"LOWER(TRIM({o('E')}))"
        sm = lambda cols: "=" + "+".join(f"SUMIFS({o(c)},{o('A')},\">=\"&{a},{o('A')},\"<\"&{b})" for c in cols)
        d += [(f"{k}2", [[f"=ARRAYFORMULA(IFERROR(ROWS(UNIQUE(FILTER({us}&\"|\"&LOWER(TRIM({o('G')})),{o('E')}<>\"\",{w}))),0))"],
                         [f"={q}10"],
                         [f"={k}7*5"],
                         [f"={q}4+{q}8"], [f"={q}11"],
                         [f"=COUNTIFS({o('I')},\"?*\",{o('A')},\">=\"&{a},{o('A')},\"<\"&{b})"],
                         [f"=SUMPRODUCT((LEN({o('I')})>0)*{wm}*({nz(v + l)}>0))"]]),
              (f"{k}10", [[f"=SUMPRODUCT((LEN({o('I')})>0)*{wm}*({nz(v + l)}>4))"],
                          [f"=IFERROR(LET(m,ARRAYFORMULA(({o('E')}<>\"\")*{wm}),v,ARRAYFORMULA({nz(v + l)}),h,FILTER(ARRAYFORMULA({us}),m),vv,FILTER(v,m),"
                           f"bad,IFERROR(FILTER(h,vv<5),\"-\"),ROWS(UNIQUE(FILTER(h,ISNA(XMATCH(h,bad)))))),0)"],
                          [f"=IFERROR({k}3/{k}2,0)"]]),
              (f"{q}2", [[f"={k}2"], [uq(us, f"{nz(v)}>0")], [sm(v)], [sm(g)],
                         [uq(us, f"({nz(l)})>0")], [f"=SUMPRODUCT((LEN({o('I')})>0)*{wm}*(({nz(l)})>0))"],
                         [f"=SUMPRODUCT({wm}*({nz(l)}))"], [f"=SUMPRODUCT({wm}*IFERROR({o(LG)}*1,0))"],
                         [uq(us, f"({nz(v + l)})>0")], [f"={q}5+{q}9"]])]
    hdr = ["REQUEST DATE PENGIRIMAN", "PRODUCT ARRIVED", "WEI PIC", "CATEGORY CREATOR", "USERNAME", "LINK", "BRAND", "PC CODE", "PRODUCTS NAME", "#CAMPAIGN",
           "EST. POST", "STATUS PENGIRIMAN", "POST DATE", "PROGRESS", "LINK POST", "BOOSTCODE", "BRIEF NOTES", "CREATOR TAGGING"]
    for n in range(1, 6):
        hdr += [f"LINK POST {n}", f"GMV PID {n}"]
    hdr += ["TOTAL GMV", "JML VIDEO SESUAI SAMPLE (SEBULAN)", "TOTAL GMV (SEBULAN)",
            "JML VIDEO SETELAH PRODUCT SAMPAI (JAN)", "TOTAL GMV SETELAH PRODUCT SAMPAI (JAN)", "JML VIDEO SETELAH PRODUCT SAMPAI (FEB)",
            "TOTAL GMV SETELAH PRODUCT SAMPAI (FEB)", "NO TELP (RBP)", "JML VIDEO SETELAH PRODUCT SAMPAI (MAR)", "TOTAL GMV SETELAH PRODUCT SAMPAI (MAR)",
            "#LS SETELAH PRODUCT SAMPAI (JAN)", "#LS SETELAH PRODUCT SAMPAI (FEB)", "#LS SETELAH PRODUCT SAMPAI (MAR)", "GMV LIVE SETELAH PRODUCT SAMPAI",
            "LS ID", "TANGGAL LIVE", "content jan-mar", "TIER (otomatis)"]
    assert cn(len(hdr) - 1) == "AT", cn(len(hdr) - 1)
    d += [("A13", [hdr]),
          ("K14", [[f"=ARRAYFORMULA(IF(ISNUMBER({o('B')}),{o('B')}+14,\"\"))"]]),
          ("AS14", [[f"=ARRAYFORMULA(IF({o('E')}=\"\",\"\",{nz(V)}))"]]),
          ("AT14", [[f"=ARRAYFORMULA(IF({o('E')}=\"\",\"\",IF(REGEXMATCH(UPPER({o('D')}&\"\"),\"\\bTOP\\b\"),\"TOP\",IF(REGEXMATCH(UPPER({o('D')}&\"\"),\"\\bMID\\b\"),\"MID\","
                     f"IF(REGEXMATCH(UPPER({o('D')}&\"\"),\"MASS|NEW|BARU\"),\"MASS\",\"PAID/LAINNYA\")))))"]])]
    return d


# ---------- rumus Recap by Sampel ----------
def isi_rbs(b):
    s = f"'{cs(b)}'!"
    c = lambda x: f"{s}${x}${H0}:${x}"
    d = [("A2", [[b]])]
    #      kolom nama, tier, judul, [kolom tiap bulan]
    blok = [("A", "TOP", "TOP", [("B", "scvg"), ("F", "scvg"), ("J", "sacvg")]),
            ("P", "MASS", "MASS + NEW CREATOR", [("Q", "sctvg"), ("V", "sctvg"), ("AA", "sacvg")]),
            ("AG", "PAID/LAINNYA", "PAID / LAINNYA", [("AH", "scvg"), ("AL", "scvg"), ("AP", "scvg")]),
            ("AW", "MID", "MID", [("AX", "scvg"), ("BB", "scvg"), ("BF", "scvg")])]
    nama = {"s": "#Sample", "a": "#Arrived", "c": "#Creator", "t": "#Target Content", "v": "#Konten (Video+LS)", "g": "#GMV (SV+LS)"}
    N1, N2 = 6, 105
    for kol, tier, judul, bl in blok:
        d += [(f"{kol}3", [[f"{b} — {judul}"]]), (f"{kol}4", [["Nama Sample"]]),
              (f"{kol}6", [[f"=IFERROR(UNIQUE(FILTER({c('I')},{c('I')}<>\"\",{c('AT')}=\"{tier}\")),\"\")"]])]
        for i, (k0, isi) in enumerate(bl):
            _, _, en, a, z = BLN[i]
            d += [(f"{k0}4", [[en]]), (f"{k0}5", [[nama[x] for x in isi]])]
            rows = []
            for r in range(N1, N2 + 1):
                w = f"{c('I')},${kol}{r},{c('AT')},\"{tier}\",{c('A')},\">=\"&{a},{c('A')},\"<\"&{z}"
                sm = lambda cols: "+".join(f"SUMIFS({c(x)},{w})" for x in cols)
                f = {"s": f"COUNTIFS({w})", "a": f"COUNTIFS({w},{c('B')},\">0\")", "c": f"COUNTUNIQUEIFS({c('E')},{w},{c('E')},\"<>\")",
                     "t": f"{k0}{r}*5", "v": sm(V[i:] + L[i:]), "g": sm(G[i:] + [LG])}
                rows.append([f"=IF(${kol}{r}=\"\",\"\",{f[x]})" for x in isi])
            d.append((f"{k0}{N1}", rows))
    return d


# ---------- RECAP WEEK & TIER ----------
LBL = [(b, t, f"{b} {t}") for b, _ in BRAND for t in TIER]   # 16 baris
WK = [f"{b[0]} W{w}" for b in BLN for w in range(1, 6)]
RW_ALL, RW_SV, RW_LS, RW_TIER = [3, 23, 43], [64, 84, 104], [140, 160, 180], 125   # baris judul tiap blok


def isi_rw():
    dw = lambda x: f"{DW}!${x}$2:${x}"
    d = [("A1", [["RECAP WEEK & TIER — Content Sampling RBP x WEI Q1 2027"]]), ("J1", [["Template siap, belum ada data"]]),
         ("A2", [["ALL (VIDEO SV + SESI LS) PER WEEK — dijumlah dari tabel Video (SV) dan tabel LS di bawah"]])]
    for i, (b3, id_, _, a, z) in enumerate(BLN):
        wk = WK[i * 5:]
        n = len(wk)
        tot, tvl = cn(1 + n), cn(2 + n)         # kolom Total, Total Video + LS
        ujung = cn(n)
        for jenis, t0, j1, j2 in (("ALL", RW_ALL[i], "ALL (VIDEO + LS) PER WEEK", "UNIQUE CREATOR ALL (VIDEO + LIVE) PER WEEK"),
                                  ("SV", RW_SV[i], "VIDEO (SV) PER WEEK", "UNIQUE CREATOR PER WEEK"),
                                  ("LS", RW_LS[i], "JUMLAH SESI LS PER WEEK", "UNIQUE CREATOR LIVE PER WEEK")):
            h, r1, rT = t0 + 1, t0 + 2, t0 + 18
            d += [(f"A{t0}", [[f"{j1} — produk di-request {id_}"]]), (f"S{t0}", [[f"{j2} — produk di-request {id_}"]]),
                  (f"A{h}", [["Tab"] + wk + ["Total"] + (["Total Video + LS"] if jenis == "SV" else [])]),
                  (f"S{h}", [["Tab"] + wk + ["Unique total"]])]
            kiri, kanan = [], []
            kj = "" if jenis == "ALL" else f",{dw('C')},\"{jenis}\""
            for k, (_, _, lb) in enumerate(LBL):
                r = r1 + k
                if jenis == "ALL":
                    x = [f"={cn(1 + j)}{RW_SV[i] + 2 + k}+{cn(1 + j)}{RW_LS[i] + 2 + k}" for j in range(n)]
                else:
                    x = [f"=SUMIFS({dw('F')},{dw('A')},$A{r},{dw('B')},\"{b3}\"{kj},{dw('D')},{cn(1 + j)}${h})" for j in range(n)]
                x.append(f"=SUM(B{r}:{ujung}{r})")
                if jenis == "SV":
                    x.append(f"={tot}{r}+{tot}{RW_LS[i] + 2 + k}")
                kiri.append([lb] + x)
                u = [f"=COUNTUNIQUEIFS({dw('E')},{dw('A')},$S{r},{dw('B')},\"{b3}\"{kj},{dw('D')},{cn(19 + j)}${h},{dw('F')},\">0\")" for j in range(n)]
                u.append(f"=COUNTUNIQUEIFS({dw('E')},{dw('A')},$S{r},{dw('B')},\"{b3}\"{kj},{dw('F')},\">0\")")
                kanan.append([lb] + u)
            kiri.append(["TOTAL"] + [f"=SUM({cn(1 + j)}{r1}:{cn(1 + j)}{rT - 1})" for j in range(n + 1 + (jenis == "SV"))])
            kanan.append(["TOTAL (unique lintas tier & brand)"] +
                         [f"=COUNTUNIQUEIFS({dw('E')},{dw('B')},\"{b3}\"{kj},{dw('D')},{cn(19 + j)}${h},{dw('F')},\">0\")" for j in range(n)] +
                         [f"=COUNTUNIQUEIFS({dw('E')},{dw('B')},\"{b3}\"{kj},{dw('F')},\">0\")"])
            d += [(f"A{r1}", kiri), (f"S{r1}", kanan)]
    # per tier
    st = lambda x: "VSTACK(" + ",".join(f"'{cs(b)}'!${x}${H0}:${x}" for b, _ in BRAND) + ")"
    hd, isi = ["Kategori"], [[t] for t in TIER]
    for i, (b3, _, _, a, z) in enumerate(BLN):
        hd += [f"{b3}: creator unik (produk sampai)", f"{b3}: target konten (sample x5)", f"{b3}: konten aktual (video)", f"{b3}: aktual vs target"]
        for k in range(4):
            r = RW_TIER + 2 + k
            kr = lambda b: f"'{cs(b)}'!$AT${H0}:$AT,$A{r},'{cs(b)}'!$A${H0}:$A,\">=\"&{a},'{cs(b)}'!$A${H0}:$A,\"<\"&{z}"
            c1, c2, c3 = cn(1 + i * 4), cn(2 + i * 4), cn(3 + i * 4)
            isi[k] += [f"=ARRAYFORMULA(IFERROR(LET(u,{st('E')},t,{st('AT')},a,{st('A')},b,{st('B')},ROWS(UNIQUE(FILTER(LOWER(TRIM(u)),u<>\"\",t=$A{r},a>={a},a<{z},ISNUMBER(b))))),0))",
                       "=(" + "+".join(f"COUNTIFS('{cs(b)}'!$I${H0}:$I,\"?*\",{kr(b)})" for b, _ in BRAND) + ")*5",
                       "=" + "+".join(f"SUMIFS('{cs(b)}'!${v}${H0}:${v},{kr(b)})" for b, _ in BRAND for v in V[i:]),
                       f"=IFERROR({c3}{r}/{c2}{r},0)"]
    d += [(f"A{RW_TIER}", [["RECAP PER TIER CREATOR"]]), (f"A{RW_TIER + 1}", [hd]), (f"A{RW_TIER + 2}", isi),
          (f"A{RW_TIER + 7}", [["Catatan:"],
                               ["• Konten = video yang diposting setelah produk sampai (dihitung per sample; video dobel tetap dihitung). Week: W1 = tgl 1–7, W2 = 8–14, W3 = 15–21, W4 = 22–28, W5 = 29–akhir bulan."],
                               ["• Unique creator = creator yang posting minimal 1 video di week itu. Unique total = creator unik selama periode (tidak dobel walau posting di banyak week)."],
                               ["• Tier diambil dari kolom CATEGORY CREATOR di RBP: TOP, MID, MASS (Mass + New Creator). Selain itu / kosong masuk PAID/LAINNYA."]]),
          (f"A{RW_LS[0] - 2}", [["LIVESTREAM (LS) PER WEEK — sesi live setelah produk sampai, per bulan request"]])]
    return d


# ---------- Ringkasan Seeding SOW ----------
RS_BLOK = [5, 29, 54]


def isi_rs():
    d = [("A1", [["Ringkasan Seeding dan SOW per Brand (Jan, Feb, Mar 2027)"]]), ("A2", [["Template siap, belum ada data"]]),
         ("A3", [["Parameter (bisa diubah)", "Jan dari", "=DATE(2027,1,1)", "Jan sampai (termasuk)", "=DATE(2027,1,31)", "Feb dari", "=DATE(2027,2,1)",
                  "Feb sampai (termasuk)", "=DATE(2027,2,28)", "Mar dari", "=DATE(2027,3,1)", "Mar cutoff (termasuk)", "=DATE(2027,3,31)"]])]
    pr = [("$C$3", "$E$3"), ("$G$3", "$I$3"), ("$K$3", "$M$3")]
    for i, (b3, id_, _, _, _) in enumerate(BLN):
        t0 = RS_BLOK[i]
        a, z = pr[i]
        r1 = t0 + 2
        kiri, kanan = [], []
        def teks(r):
            return (f"=\"udah req \"&TEXT(C{r},\"#,##0\")&\" creator, yang sudah dikirim \"&TEXT(D{r},\"#,##0\")&\" | SOW {b3} generated \"&TEXT(F{r},\"#,##0\")&\" dari target \"&TEXT(G{r},\"#,##0\")")
        for k, (b, t, _) in enumerate(LBL):
            r = r1 + k
            c = lambda x: f"'{cs(b)}'!${x}${H0}:${x}"
            w = f"{c('AT')},$B{r},{c('A')},\">=\"&{a},{c('A')},\"<\"&{z}+1"
            fl = f"{c('E')}<>\"\",{c('AT')}=$B{r},{c('A')}>={a},{c('A')}<{z}+1"
            ub = f"LOWER(TRIM({c('E')}))&\"|\"&LOWER(TRIM({c('G')}))"
            us = f"LOWER(TRIM({c('E')}))"
            nz = lambda cols: "+".join(f"IFERROR({c(x)}*1,0)" for x in cols)
            uq = lambda x, e: f"=ARRAYFORMULA(IFERROR(ROWS(UNIQUE(FILTER({x},{fl}{e}))),0))"
            sm = lambda cols: "=" + "+".join(f"SUMIFS({c(x)},{w})" for x in cols)
            kiri.append([b, t, uq(ub, ""), uq(ub, f",ISNUMBER({c('B')})"), f"=COUNTIFS({c('I')},\"?*\",{w})", sm(V[i:]), f"=E{r}*5", f"=IF(G{r}=0,0,F{r}/G{r})", teks(r)])
            kanan.append([uq(us, f",({nz(L[i:])})>0"), sm(L[i:]), sm([LG]), uq(us, f",({nz(V[i:] + L[i:])})>0")])
        for k, t in enumerate(TIER):
            r = r1 + 16 + k
            sx = lambda x: f"=SUMIFS({x}${r1}:{x}${r1 + 15},$B${r1}:$B${r1 + 15},$B{r})"
            kiri.append(["SEMUA BRAND", t] + [sx(x) for x in "CDEF"] + [f"=E{r}*5", f"=IF(G{r}=0,0,F{r}/G{r})", teks(r)])
            kanan.append([sx(x) for x in "KLMN"])
        r = r1 + 20
        sx = lambda x: f"=SUM({x}{r1}:{x}{r1 + 15})"
        kiri.append(["TOTAL", "Semua tier"] + [sx(x) for x in "CDEF"] + [f"=E{r}*5", f"=IF(G{r}=0,0,F{r}/G{r})", teks(r)])
        kanan.append([sx(x) for x in "KLMN"])
        d += [(f"A{t0}", [[f"{id_} (di-request bulan {id_.title()}, per tier)"]]),
              (f"A{t0 + 1}", [["Brand", "Tier", "Creator sudah request", "Creator sudah dikirim", "Jumlah sample", "SOW generated (video setelah produk sampai)", "SOW target (sample x5)", "% SOW", "Ringkasan"]]),
              (f"K{t0 + 1}", [["LS · #creator sudah live", "LS · total sesi LS (per sample)", "LS · GMV live (Rp)", "TOTAL · #creator aktif (post video / live)"]]),
              (f"A{r1}", kiri), (f"K{r1}", kanan)]
    return d


def bikin():
    gc = login()
    q1 = retry(lambda: gc.open_by_key(Q1), "buka Q1", n=10)
    q4 = retry(lambda: gc.open_by_key(Q4), "buka Q4", n=10)
    ada = {w.title: w.id for w in q1.worksheets()}
    lama = {k: v for k, v in ada.items() if k not in SEMUA and not k.startswith("_q1_")}
    log.info(f"tab yang sudah ada (nggak disentuh): {list(lama)}")
    buang = [v for k, v in ada.items() if k in SEMUA or k.startswith("_q1_")]
    if buang:
        if os.environ.get("ULANG") != "ya":
            log.error("tab template sudah ada -> batal (pakai ULANG=ya kalau mau bikin ulang)"); sys.exit(1)
        req(q1, [{"deleteSheet": {"sheetId": x}} for x in buang])
        log.info(f"hapus {len(buang)} tab template versi sebelumnya (buatan script ini)")
    sumber = {w.title: w.id for w in q4.worksheets()}
    baru = {}
    for key, nm in (("cs", "GAL NEW CREATOR CONTENT SAMPLING"), ("rbs", "Recap by Sampel Vaseline"), ("rw", RW), ("rs", RS)):
        r = retry(lambda: q4.worksheet(nm).copy_to(Q1), f"copy {nm}")
        baru[key] = r["sheetId"]
        req(q1, [{"updateSheetProperties": {"properties": {"sheetId": r["sheetId"], "title": f"_q1_{key}", "hidden": False}, "fields": "title,hidden"}}])
        log.info(f"copy '{nm}' -> ok")
    meta = {s["properties"]["sheetId"]: s for s in retry(lambda: q1.fetch_sheet_metadata(), "meta")["sheets"]}

    # --- CONTENT SAMPLING
    s = baru["cs"]
    r = bersihkan(s, meta[s])
    r += [{"updateSheetProperties": {"properties": {"sheetId": s, "gridProperties": {"rowCount": 5000}}, "fields": "gridProperties.rowCount"}},
          ins(s, "COLUMNS", 3), {"appendDimension": {"sheetId": s, "dimension": "COLUMNS", "length": 2}},
          {"copyPaste": {"source": rng(s, 1, 15, "AR", "AR"), "destination": rng(s, 1, 15, "AS", "AT"), "pasteType": "PASTE_FORMAT"}},
          {"copyPaste": {"source": rng(s, 14, 14, "A", "AT"), "destination": rng(s, 15, 5000, "A", "AT"), "pasteType": "PASTE_FORMAT"}},
          {"copyPaste": {"source": rng(s, 14, 14, "A", "AT"), "destination": rng(s, 15, 5000, "A", "AT"), "pasteType": "PASTE_DATA_VALIDATION"}},
          {"setDataValidation": {"range": rng(s, 14, 5000, "C", "D")}},
          {"copyPaste": {"source": rng(s, 13, 13, "C", "C"), "destination": rng(s, 13, 13, "D", "D"), "pasteType": "PASTE_FORMAT"}}]
    warna = lambda c1, c2, h: {"repeatCell": {"range": rng(s, 14, 5000, c1, c2), "cell": {"userEnteredFormat": {"backgroundColor": h}}, "fields": "userEnteredFormat.backgroundColor"}}
    r += [warna("A", "R", {"red": 1, "green": 1, "blue": 1}), warna("S", "AC", {"red": .851, "green": .918, "blue": .827}),
          warna("AD", "AS", {"red": 1, "green": 1, "blue": 0}), warna("AT", "AT", {"red": .93, "green": .93, "blue": .93})]
    nf = lambda c1, c2, p, t="NUMBER": {"repeatCell": {"range": rng(s, 14, 5000, c1, c2), "cell": {"userEnteredFormat": {"numberFormat": {"type": t, "pattern": p}}}, "fields": "userEnteredFormat.numberFormat"}}
    r += [nf("A", "B", "d mmmm", "DATE"), nf("K", "K", "d mmmm", "DATE"), nf("AC", "AI", "#,##0"), nf("AK", "AP", "#,##0"), nf("AS", "AS", "#,##0"),
          {"repeatCell": {"range": rng(s, 12, 12, "F", "H"), "cell": {"userEnteredFormat": {"numberFormat": {"type": "PERCENT", "pattern": "0.00%"}}}, "fields": "userEnteredFormat.numberFormat"}},
          {"updateDimensionProperties": {"range": {"sheetId": s, "dimension": "COLUMNS", "startIndex": 3, "endIndex": 4}, "properties": {"pixelSize": 170}, "fields": "pixelSize"}},
          {"updateDimensionProperties": {"range": {"sheetId": s, "dimension": "COLUMNS", "startIndex": 4, "endIndex": 5}, "properties": {"pixelSize": 299}, "fields": "pixelSize"}},
          {"updateSheetProperties": {"properties": {"sheetId": s, "gridProperties": {"frozenRowCount": 13}}, "fields": "gridProperties.frozenRowCount"}}]
    req(q1, r)
    # --- RECAP BY SAMPEL
    s = baru["rbs"]
    req(q1, bersihkan(s, meta[s]) + [{"updateSheetProperties": {"properties": {"sheetId": s, "gridProperties": {"rowCount": 110}}, "fields": "gridProperties.rowCount"}},
                                     {"copyPaste": {"source": rng(s, 30, 30, "A", "BJ"), "destination": rng(s, 6, 110, "A", "BJ"), "pasteType": "PASTE_FORMAT"}}])
    # --- RECAP WEEK & TIER: 15 tab -> 16 baris (4 brand x 4 tier), baris "Not in list" dibuang
    s = baru["rw"]
    r = bersihkan(s, meta[s])
    for awal in (175, 156, 137):
        r.append(ins(s, "ROWS", awal + 1))
    r.append(dele(s, "ROWS", 122, 123))
    for awal in (101, 82, 63, 43, 24, 5):
        r.append(ins(s, "ROWS", awal + 1))
    req(q1, r)
    # --- RINGKASAN
    s = baru["rs"]
    r = bersihkan(s, meta[s]) + [dele(s, "COLUMNS", 10, 18), ins(s, "ROWS", 11, 16),
                                 {"copyPaste": {"source": rng(s, 29, 52, "A", "N"), "destination": rng(s, 5, 28, "A", "N"), "pasteType": "PASTE_FORMAT"}},
                                 {"copyPaste": {"source": rng(s, 3, 3, "B", "C"), "destination": rng(s, 3, 3, "J", "K"), "pasteType": "PASTE_FORMAT"}},
                                 {"copyPaste": {"source": rng(s, 3, 3, "B", "C"), "destination": rng(s, 3, 3, "L", "M"), "pasteType": "PASTE_FORMAT"}}]
    req(q1, r)
    # --- duplikat per brand, urutan, nama
    n0 = len(lama)
    urut, r = [], []
    idc, idr = {"VASELINE": baru["cs"]}, {"VASELINE": baru["rbs"]}
    for k, (b, _) in enumerate(BRAND[1:], 1):
        idc[b], idr[b] = 727100 + k, 727200 + k
        r += [{"duplicateSheet": {"sourceSheetId": baru["cs"], "newSheetId": idc[b], "newSheetName": cs(b)}},
              {"duplicateSheet": {"sourceSheetId": baru["rbs"], "newSheetId": idr[b], "newSheetName": rbs(b)}}]
    r += [{"addSheet": {"properties": {"sheetId": 727300, "title": DW, "hidden": True, "gridProperties": {"rowCount": 5000, "columnCount": 6, "frozenRowCount": 1}}}}]
    req(q1, r)
    urut = [(baru["rs"], RS), (baru["rw"], RW)] + [(idr[b], rbs(b)) for b, _ in BRAND] + [(idc[b], cs(b)) for b, _ in BRAND] + [(727300, DW)]
    req(q1, [{"updateSheetProperties": {"properties": {"sheetId": i, "title": t}, "fields": "title"}} for i, t in urut])
    req(q1, [{"updateSheetProperties": {"properties": {"sheetId": i, "index": n0 + k}, "fields": "index"}} for k, (i, t) in enumerate(urut)])
    for b, n in BRAND:
        if n > 5000:
            req(q1, [{"appendDimension": {"sheetId": idc[b], "dimension": "ROWS", "length": n - 5000}},
                     {"copyPaste": {"source": rng(idc[b], 14, 14, "A", "AT"), "destination": rng(idc[b], 5001, n, "A", "AT"), "pasteType": "PASTE_FORMAT"}},
                     {"copyPaste": {"source": rng(idc[b], 14, 14, "A", "AT"), "destination": rng(idc[b], 5001, n, "A", "AT"), "pasteType": "PASTE_DATA_VALIDATION"}}])
    log.info("format & tab beres, nulis rumus")
    tulis(q1, [(DW, "A1", [["TAB", "BULAN REQUEST", "JENIS", "WEEK POST", "USERNAME", "JUMLAH"]])])
    for b, _ in BRAND:
        tulis(q1, [(cs(b), a, v) for a, v in isi_content()])
    tulis(q1, [(RW, a, v) for a, v in isi_rw()])
    tulis(q1, [(RS, a, v) for a, v in isi_rs()])
    for b, _ in BRAND:
        tulis(q1, [(rbs(b), a, v) for a, v in isi_rbs(b)])
    log.info("SELESAI bikin template")


if __name__ == "__main__":
    bikin()
