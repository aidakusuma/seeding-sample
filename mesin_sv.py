"""MESIN HITUNG SV (pengganti rumus di 4 file tracker).

Hitungannya SAMA PERSIS dengan rumus tracker (SC_VID -> NAME_PC -> VID_ALL -> VIDEO_MATCH -> tab brand -> REKAP_BRAND / WK_UNQ),
tapi dikerjain di Python, jadi nggak kena #REF / #N/A / "service unavailable" / batas jumlah baris.

Sumber data (cuma dibaca): RBP, 3 file analytics video (Okt/Nov/Des), form SOW, SKU_MAP + TOPMID_LIST + PAID_LIST di tracker.
"""
import collections
import datetime as dt
import json
import logging
import os
import re
import sys
import time
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
WIB = ZoneInfo("Asia/Jakarta")
log = logging.getLogger("tombol")

RBP = "1Vn9tCqYaPOzkZyXnqEV9-l4Ot6G0--vI8ayog2thBBY"
FORM = "1uad80WNpzu9ZHge3__DP9-HHRO8iOWB-oZ8-6fqhhO0"
ANALYTICS = [("OKT", "1LF61kNiV1PY4bhZ8ZHnpfUlCNrLqUgD_8IRLMGwRvf0"),
             ("NOV", "11x4uI0r3PYaVqcnrgIZU93NkKgs6QK9R_V4emU0C-w4"),
             ("DES", "1s2Hlz2SUpoVkZ0Zp5h1sCHuJLO1AV1d85TH99L_YCeI")]
TRK = {"VASELINE": "1sM3dRB-B2XMH2jk-unyS20miaIBA0HQpBnif46ugOWc", "PONDS": "16plUFwC0dnZBXS8VybkoDRZKIX8xWeUjHVSfsleUe2o",
       "GAL": "1WNow7vFsqI7BxfFMDA0TRnb94a07fQIIfcAAcbe2rdE", "UHBS": "1DOqr7RPZt2-Y35JdSIcbh6OqshVw7c4GDwVVfnHYavs"}
# (nama tab tracker, nama tab RBP) urut sama dengan rumus: TOP, NEW, MEGAMCN, MID
TABS = {"VASELINE": [("VASELINE TOP CREATOR", "VASELINE TOP CREATOR"), ("VASELINE NEW CREATOR", "VASELINE NEW CREATOR"),
                     ("VASELINE MEGAMCN", "VASELINE MEGAMCN"), ("VASELINE MID CREATOR", "VASELINE MID")],
        "PONDS": [("PONDS TOP CREATOR",) * 2, ("PONDS NEW CREATOR",) * 2, ("PONDS MEGAMCN",) * 2, ("PONDS MID CREATOR",) * 2],
        "GAL": [("GAL TOP CREATOR",) * 2, ("GAL NEW CREATOR",) * 2, ("GAL MEGAMCN",) * 2, ("GAL MID CREATOR",) * 2],
        "UHBS": [("UHBS TOP CREATOR",) * 2, ("UHBS NEW CREATOR",) * 2, ("UHBS MEGAMCN",) * 2]}
BRAND_VID = {"VASELINE": r"^vaseline$", "PONDS": r"^ponds$", "GAL": r"^gal$", "UHBS": r"^(dove|sunsilk|clear|tresemme)$"}
BRAND_FORM = {"VASELINE": r"^VASELINE$", "PONDS": r"^PONDS$", "GAL": r"GLOW|^GAL$", "UHBS": r"^(DOVE|SUNSILK|CLEAR|TRESEMME)$"}
NOV1, DES1 = "2026-11-01", "2026-12-01"
BATAS_DES = dt.date(2026, 12, 26)  # sample Des yang belum datang s/d cutoff -> dihitung dari request. Ditimpa sama parameter di sheet (baca_cutoff)
BATAL = re.compile(r"batal|cancel|tidak jadi|tdk jadi|gak jadi|ga jadi|gajadi|tidak bisa kirim|tdk bisa kirim|gak bisa kirim|ga bisa kirim|gabisa kirim")
UKURAN = re.compile(r"[0-9] ?(ML|GRAM|GR|GM|G)([^A-Z]|$)")
BLN = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "mei": 5, "may": 5, "jun": 6, "jul": 7, "agu": 8, "aug": 8, "sep": 9, "okt": 10, "oct": 10,
       "nov": 11, "des": 12, "dec": 12}
EPOCH = dt.date(1899, 12, 30)
PAKAI_SHEET1 = {"DES"}  # file Des: tab bantu per brand udah dikosongin (28 Des), jadi baca langsung dari Sheet1
COCOK = "per_video"  # 28 Des: banyak listing ganti nama, jadi video lama tetap pakai nama listing lamanya


# ---------------------------------------------------------------- alat kecil
def retry(fn, apa, n=8):
    for i in range(n):
        try:
            return fn()
        except Exception as e:  # noqa
            if i == n - 1:
                raise
            t = min(60, 10 * (i + 1))
            log.warning(f"  gagal {apa} ({str(e)[:100]}), coba lagi {t} detik")
            time.sleep(t)


def teks(x):
    if x is None:
        return ""
    if isinstance(x, bool):
        return "TRUE" if x else "FALSE"
    if isinstance(x, float) and x == int(x):
        return str(int(x))
    return str(x)


def trim(x):
    return re.sub(" +", " ", teks(x)).strip(" ")


def kode(x):
    """Potongan kode PC. Spasi aneh (tab, \\r, nbsp) di kode angka dibuang, sama kayak SPLIT di Google Sheets."""
    s = teks(x)
    return str(int(s.strip())) if re.fullmatch(r"\d+", s.strip()) else trim(s)


def nama_user(x):
    s = teks(x).split("\n")[0]
    s = s.split("?")[0]
    if "@" in s:
        s = s[s.rfind("@") + 1:]
    return trim(s)


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def ke_tgl(serial):
    return EPOCH + dt.timedelta(days=int(serial))


def ke_serial(d):
    return (d - EPOCH).days


def rapi_tgl(v, hari_ini):
    """Sama dengan 'dtx' di rumus: benerin tanggal yang kebalik bulan/hari & tanggal berupa teks. Hasil: serial / teks / ''."""
    if v is None or v == "":
        return ""
    if num(v):
        d = ke_tgl(v)
        if d.day > 12:
            return v
        sw = dt.date(d.year, d.day, d.month)
        a, b = dt.date(2026, 9, 1), hari_ini + dt.timedelta(days=1)
        if a <= sw <= b:
            return ke_serial(sw)
        if a <= d <= b:
            return v
        return ke_serial(sw)
    s = trim(v).lower()
    yr = re.search(r"(\d{4})$", s)
    if not yr:
        return v
    yr = int(yr.group(1))
    m = re.match(r"^(\d+) ?/ ?(\d+) ?/ ?\d+$", s)
    if m:
        h, b = int(m.group(1)), int(m.group(2))
    else:
        w, h0 = re.search(r"[a-z]+", s), re.match(r"^(\d+)", s)
        if not w or not h0 or w.group(0)[:3] not in BLN:
            return v
        h, b = int(h0.group(1)), BLN[w.group(0)[:3]]
    y, b = yr + (b - 1) // 12, (b - 1) % 12 + 1
    return ke_serial(dt.date(y, b, 1)) + h - 1


def baca_cutoff(baris_param):
    """Ambil 'Des cutoff (termasuk)' dari baris parameter tab Ringkasan Seeding SOW (nilai mentah). None kalau nggak ketemu / aneh."""
    for i, x in enumerate(baris_param):
        if str(x).strip().lower().startswith("des cutoff") and i + 1 < len(baris_param) and num(baris_param[i + 1]):
            d = ke_tgl(baris_param[i + 1])
            if dt.date(2026, 12, 1) <= d <= dt.date(2026, 12, 31):
                return d
    return None


# ---------------------------------------------------------------- baca data
class Sumber:
    def __init__(self, gc):
        self.gc, self.buku, self.simpan = gc, {}, {}

    def book(self, sid):
        if sid not in self.buku:
            self.buku[sid] = retry(lambda: self.gc.open_by_key(sid), f"buka file {sid[:8]}")
        return self.buku[sid]

    def get(self, sid, rng, n=8):
        k = (sid, rng)
        if k not in self.simpan:
            self.simpan[k] = retry(lambda: self.gc.http_client.values_get(  # langsung, nggak perlu buka filenya dulu
                sid, rng, params={"valueRenderOption": "UNFORMATTED_VALUE", "dateTimeRenderOption": "SERIAL_NUMBER"}).get("values", []), f"baca {rng}", n)
        return self.simpan[k]

    def rbp(self, tab):
        """Data RBP baris 3 dst dengan posisi kolom lama (A=1 ... AC=29). Kolom tambahan 'Sheet' di kolom B dibuang."""
        v = self.get(RBP, f"'{tab}'!A2:AC30000")
        judul, isi = [trim(x).lower() for x in v[0]], v[1:]
        out = []
        if "username" not in judul:
            raise RuntimeError(f"judul kolom Username nggak ketemu di RBP {tab}")
        g = judul.index("username") - 8  # posisi normal: kolom I
        if g not in (0, 1):
            raise RuntimeError(f"kolom RBP {tab} geser {g}, cek dulu")
        if g:
            log.info(f"  RBP {tab}: ada kolom tambahan di B -> dilewati")
        for r in isi:
            r = list(r) + [""] * (29 - len(r))
            if g:
                r = [r[0]] + r[2:24] + [""] + r[24:29]
            out.append(r)
        return out

    def mentah(self, bulan, sid, tab):
        """Baca 1 tab video sekali jalan -> {brand huruf kecil: [(creator, vid, tgl, pid, brand, nama, gmv)]}. Disimpen biar brand lain nggak baca ulang."""
        k = (sid, "mentah", tab)
        if k in self.simpan:
            return self.simpan[k]
        b = self.book(sid)
        baris = next(w.row_count for w in retry(lambda: b.worksheets(), "daftar tab") if w.title == tab)
        out, LANGKAH = collections.defaultdict(list), 30000
        for a in range(2, baris + 1, LANGKAH):
            z = min(a + LANGKAH - 1, baris)
            rs = retry(lambda: b.values_batch_get([f"'{tab}'!B{a}:C{z}", f"'{tab}'!E{a}:H{z}", f"'{tab}'!J{a}:J{z}"],
                                                  params={"valueRenderOption": "UNFORMATTED_VALUE", "dateTimeRenderOption": "SERIAL_NUMBER"}),
                       f"baca {bulan} {tab} {a}-{z}")["valueRanges"]
            x, y, w = [r.get("values", []) for r in rs]
            for i, e in enumerate(y):
                if len(e) < 4:
                    continue
                asli, br = trim(e[0]).lower(), sys.intern(trim(e[3]).lower())
                if not asli:
                    continue
                bc = x[i] if i < len(x) else []
                tg = bc[1] if len(bc) > 1 else ""
                tg = ke_tgl(tg).isoformat() if num(tg) else trim(tg)
                gv = w[i][0] if i < len(w) and w[i] else 0
                if not num(gv):
                    try:
                        gv = float(str(gv).replace(",", "") or 0)
                    except ValueError:
                        gv = 0
                out[br].append((sys.intern(asli), trim(bc[0]) if bc else "", sys.intern(tg), sys.intern(trim(e[1])), br, sys.intern(teks(e[2])), gv))
        self.simpan[k] = out
        return out

    def video(self, bulan, sid, brand, users, alias, tab=None):
        """Baris video brand ini yang creatornya ada di sample. Hasil: list (creator, vid, tgl, pid, brand, nama, gmv, creator_asli)."""
        rx = re.compile(BRAND_VID[brand])
        tab = tab or ("Sheet1" if bulan in PAKAI_SHEET1 else brand)
        if tab != "Sheet1":
            try:
                cek = self.get(sid, f"'{tab}'!A2:H3", n=3)
            except Exception:  # noqa
                cek = []
            if not cek or len(cek[0]) < 8 or any(str(x).startswith("#") for x in cek[0]):
                log.warning(f"  {bulan}: tab {tab} lagi error / nggak ada -> pakai Sheet1")
                tab = "Sheet1"
        out, total, tgl_max = [], 0, ""
        for br, rows in self.mentah(bulan, sid, tab).items():
            if not rx.search(br):
                continue
            total += len(rows)
            for asli, vid, tg, pid, _, nm, gv in rows:
                cr = alias.get(asli, asli)
                if cr in users:
                    tgl_max = max(tgl_max, tg)
                    out.append((cr, vid, tg, pid, br, nm, gv, asli))
        if total == 0:
            raise RuntimeError(f"video {bulan} {brand} kosong")
        log.info(f"  video {bulan} ({tab}): {total:,} baris {brand}, {len(out):,} dari creator sample, s/d {tgl_max}")
        return out


# ---------------------------------------------------------------- hitung
def hitung(gc, brand, src=None):
    """Return dict: tab -> list baris {kolom huruf: nilai}, rekap (REKAP_BRAND), wk (WK_UNQ), punya (SKU_MAP)."""
    src = src or Sumber(gc)
    hari_ini = dt.datetime.now(WIB).date()
    trk = TRK[brand]
    # SKU_MAP + SKU yang disamakan (kolom H:K, khusus Vaseline)
    try:
        gc.set_timeout(45)  # tracker yang lagi berat jangan ditungguin lama
        sm = src.get(trk, "SKU_MAP!A1:L140", n=1)[1:]
        if len(sm) < 80:
            raise RuntimeError("isi SKU_MAP nggak lengkap")
    except Exception as e:  # noqa  tracker lagi berat -> pakai salinan terakhir di repo
        log.warning(f"  SKU_MAP tracker {brand} nggak kebaca ({str(e)[:80]}) -> pakai cache/sku_map.json")
        sm = json.load(open(os.path.join(HERE, "cache", "sku_map.json"), encoding="utf-8"))[brand][1:]
        src.simpan[(trk, "SKU_MAP!A1:L140")] = [[]] + sm
    gc.set_timeout(300)
    sku = []
    for r in sm:
        r = [teks(x) for x in r] + [""] * 12
        if r[0]:
            sku.append((r[0].strip().lower(), r[1].strip(), r[2], re.compile(r[3]), re.compile(r[4] or ".")))
    ali_pc = {trim(r[7]).lower(): trim(r[8]) for r in sm if len(r) > 8 and trim(r[7]) and "DIHITUNG" not in teks(r[8]).upper()}
    ali_nm = {trim(r[9]).lower(): trim(r[10]) for r in sm if len(r) > 10 and trim(r[9]) and "DIHITUNG" not in teks(r[10]).upper()}
    log.info(f"  SKU_MAP {len(sku)} baris, disamakan {len(ali_pc)} kode / {len(ali_nm)} nama")
    rx_form = re.compile(BRAND_FORM[brand])
    # RBP
    rb = {t: src.rbp(r) for t, r in TABS[brand]}
    users = {nama_user(r[8]).lower() for v in rb.values() for r in v} - {""}
    # FORM SOW
    pc_user = {}
    for t, _ in TABS[brand]:
        for r in rb[t]:
            pc = trim(teks(r[5]).split("\n")[0])
            pc_user.setdefault(nama_user(r[8]).lower(), ali_pc.get(pc.lower(), pc))
    form, ali = [], []
    for r in src.get(FORM, "VIDEO_IDS!A2:J"):
        r = list(r) + [""] * (10 - len(r))
        bf, up, rm, vid, vu = trim(r[2]).upper(), trim(r[4]).lower(), trim(r[5]).lower(), trim(r[7]), trim(r[8]).lower()
        lama = rm if rm in users else up if up in users else vu if vu in users else ""
        if not (rx_form.search(bf) and vid and lama):
            continue
        tg = ke_tgl(r[9]).isoformat() if num(r[9]) else teks(r[9])
        form.append((lama, vid, tg, vu, up, bf, pc_user.get(lama, "")))
    form = list(dict.fromkeys(form))
    alias = {}
    for x in [(f[3], f[0]) for f in form] + [(f[4], f[0]) for f in form]:
        if x[0] and x[1] and x[0] != x[1] and x[0] not in users:
            alias.setdefault(*x)
    log.info(f"  creator sample {len(users):,}, video form {len(form):,}, ganti username {len(alias):,}")
    # SC_VID (digabung per creator+video+produk per bulan)
    grup, semua_nama = [], []
    for bln, sid in ANALYTICS:
        g, sn = {}, collections.defaultdict(set)
        for cr, vid, tg, pid, br, nm, gv, asli in src.video(bln, sid, brand, users, alias):
            k = (cr, vid, pid, br)
            sn[k].add(nm.upper())
            lk = f"https://www.tiktok.com/@{asli}/video/{vid}"
            if k in g:
                o = g[k]
                g[k] = (max(o[0], tg), max(o[1], lk), max(o[2], nm), o[3] + gv)
            else:
                g[k] = (tg, lk, nm, gv)
        grup.append(g)
        semua_nama.append(sn)
    # NAME_PC: produk -> kode PC sample (gabungan semua nama yang pernah dipakai listing itu)
    # COCOK=gabung    : nama dari semua bulan digabung (aturan rumus tracker)
    # COCOK=per_bulan : video Okt dicocokin pakai nama listing di file Okt, Nov pakai Nov, Des pakai Des
    # COCOK=per_video : tiap video dicocokin pakai nama listing yang tercatat di baris video itu sendiri
    #                   (listing yang ganti nama belakangan nggak ngubah hitungan video lama)
    cara = (os.environ.get("COCOK") or COCOK).lower()
    peta, isi_pc = [], {}

    def pc_nama(br, nn):
        """Kode PC yang cocok sama satu nama listing."""
        if (br, nn) not in isi_pc:
            ada = bool(UKURAN.search(nn))
            isi_pc[(br, nn)] = {pc for b, pc, _, k1, k2 in sku if b == br and k1.search(nn) and (not ada or k2.search(nn))}
        return isi_pc[(br, nn)]

    for bagian in ([grup] if cara == "gabung" else [[g] for g in grup]):
        nama_unik = {(k[3], v[2].upper(), k[2]) for g in bagian for k, v in g.items()}
        pid_pc = collections.defaultdict(set)
        for br, nn, pid in nama_unik:
            if pid:
                pid_pc[pid] |= pc_nama(br, nn)
        peta.append(pid_pc)
    if len(peta) == 1:
        peta *= len(grup)
    # VIDEO_MATCH: creator|PC -> daftar video
    kunci = {}  # sample
    cocok = collections.defaultdict(dict)
    kenal = set()
    for bi, (g, pid_pc) in enumerate(zip(grup, peta)):
        for (cr, vid, pid, br), (tg, lk, nm, gv) in g.items():
            kenal.add(vid)
            for pc in (set().union(*(pc_nama(br, x) for x in semua_nama[bi][(cr, vid, pid, br)])) if cara == "per_video" else pid_pc.get(pid, ())):
                d = cocok[cr + "|" + pc]
                o = d.get(vid)
                d[vid] = (max(o[0], lk), o[1] + gv, max(o[2], tg)) if o else (lk, gv, tg)
    n_form = 0
    for lama, vid, tg, vu, up, bf, pc in form:
        if tg and pc and tg < "2027-01-01" and vid not in kenal:
            lk = f"https://www.tiktok.com/@{vu or lama}/video/{vid}"
            for p in [p for p in pc.split(",") if p]:
                d = cocok[lama + "|" + p]
                o = d.get(vid)
                d[vid] = (max(o[0], lk), o[1], max(o[2], tg)) if o else (lk, 0, tg)
                n_form += 1
    log.info(f"  produk cocok {len(pid_pc):,}, pasangan creator+SKU {len(cocok):,}, video tambahan dari form {n_form:,}")
    urut = {}

    def blok(key):
        if key not in urut:
            d = cocok.get(key)
            urut[key] = sorted(((lk, gv, tg, vid) for vid, (lk, gv, tg) in d.items()), key=lambda x: (-x[1], x[3])) if d else []
        return urut[key]

    # tier
    tm = {trim(r[0]).lower(): r[1] for r in reversed(src.get(TRK["GAL"], "TOPMID_LIST!A2:B")) if len(r) > 1 and trim(r[0])}
    paid = collections.defaultdict(list)
    for r in src.get(TRK["GAL"], "PAID_LIST!A2:B"):
        if len(r) > 1:
            paid[trim(r[0]).lower()].append(trim(r[1]).upper())

    # tab brand
    hz = brand == "UHBS"
    hasil = {}
    for t, trbp in TABS[brand]:
        baris = []
        for r in rb[t]:
            if teks(r[8]) == "" or BATAL.search(teks(r[13]).lower()):
                continue
            cd = [kode(p) for p in teks(r[5]).split("\n") if p != ""]
            nm = [trim(p) for p in teks(r[6]).split("\n") if p != ""]
            cd = [ali_pc.get(p.lower(), p) for p in cd]
            nm = [ali_nm.get(p.lower(), p) for p in nm]
            rq, ar = rapi_tgl(r[2], hari_ini), rapi_tgl(r[19], hari_ini)
            un = nama_user(r[8])
            for k, pc in enumerate(cd):
                if not pc:
                    continue
                nama = nm[k] if k < len(nm) else ""
                if hz:
                    w = re.match(r"^\w+", nama)
                    bd = w.group(0).upper() if w else ""
                else:
                    bd = brand
                key = un.lower() + "|" + pc
                telat = num(rq) and ke_tgl(rq) >= dt.date(2026, 12, 1) and (not num(ar) or ar > ke_serial(BATAS_DES))
                mulai = ke_tgl(rq).isoformat() if telat else ke_tgl(ar).isoformat() if num(ar) else "9999"
                arn = rq if telat else ar if num(ar) else 0
                st = [0] * 8
                top = []
                for lk, gv, tg, vid in blok(key):
                    if tg < NOV1:
                        st[0] += 1
                        st[1] += gv
                    if tg >= mulai:
                        if len(top) < 5:
                            top.append((lk, gv, tg))
                        i = 2 if tg < NOV1 else 4 if tg < DES1 else 6
                        st[i] += 1
                        st[i + 1] += gv
                ub = un.split("\n")[0].lower()
                if "TOP" in t or "MID" in t:
                    tier = tm.get(f"{ub}|{bd}".lower(), "Not in list") if un else ""
                elif "MEGAMCN" in t:
                    j = ",".join(paid.get(ub, []))
                    tier = "Not paid" if not j else "Paid" if (bd in j or (bd in ("DOVE", "TRESEMME", "CLEAR", "SUNSILK") and "UHBS" in j)) else "Paid (other brand)"
                else:
                    tier = ""
                link = []
                for i in range(5):
                    link += [top[i][0], top[i][1]] if i < len(top) else ["", ""]
                tgl = list(dict.fromkeys(x[2] for x in top))
                try:
                    dj = ", ".join(f"{int(x[8:10])} {dt.date.fromisoformat(x[:10]):%b %Y}" for x in tgl)
                except ValueError:
                    dj = ""
                baris.append({"AH": [rq, ar, r[1], un, f"https://www.tiktok.com/@{un}" if un else "", bd, pc, nama], "L": [dj],
                              "RAB": link + [sum(x[1] for x in top) if top else ""], "BE": st, "AC": [tier], "key": key, "arn": arn})
        hasil[t] = baris
        log.info(f"  {t}: {len(baris):,} baris sample")
    rekap, wk = susun_rekap(brand, hasil, blok, hari_ini)
    return {"tab": hasil, "rekap": rekap, "wk": wk, "sku": {pc: (b.upper(), n) for b, pc, n, _, _ in reversed(sku)}}


def minggu(tg):
    try:
        h = int(tg[-2:])
    except ValueError:
        h = 1
    return min((h - 1) // 7 + 1, 5)


def susun_rekap(brand, hasil, blok, hari_ini):
    nama = [t for t, _ in TABS[brand]]
    mingguan, isi, unq, wk = {}, {}, {}, []
    urutan_wk = {}
    for t in nama:
        c_m, c_i = collections.Counter(), collections.Counter()
        per_key = collections.defaultdict(collections.Counter)
        for b in hasil[t]:
            rq, ar = b["AH"][0], b["AH"][1]
            m = ke_tgl(rq).month if num(rq) else 0
            tr = b["AC"][0] if "TOP" in t else "MASS" if "NEW" in t else "MEGAMCN" if "MEGAMCN" in t else "MID"
            c_i[(m, tr, "rows")] += 1
            c_i[(m, tr, "content")] += b["BE"][2] + b["BE"][4] + b["BE"][6]
            if b["arn"]:
                per_key[(m, b["key"])][b["arn"]] += 1
            if m and num(ar) and ke_tgl(ar) <= hari_ini and b["AH"][3] and tr:
                unq.setdefault(f"{m}|{tr}|{b['AH'][3].lower()}")
        for (m, key), arr in per_key.items():
            if m not in (10, 11, 12):
                continue
            for lk, gv, tg, vid in blok(key):
                w = sum(n for a, n in arr.items() if tg >= ke_tgl(a).isoformat())
                if w:
                    kd = f"{m}|{tg[5:7]}W{minggu(tg)}"
                    c_m[kd] += w
                    urutan_wk.setdefault(f"{t}#{kd}#{key.split('|')[0]}")
        mingguan[t], isi[t] = c_m, c_i
    H1 = [f"{a}|{b}W{i}" for a, b in ((10, 10), (10, 11), (11, 11)) for i in range(1, 6)]
    H3 = [f"{a}|12W{i}" for a in (10, 11, 12) for i in range(1, 6)]
    T = ["TOP", "MID", "Not in list", "MASS", "MEGAMCN"]
    H2 = [f"{m}|{x}|{k}" for m in (10, 11) for x in T for k in ("rows", "content")]
    H4 = [f"12|{x}|{k}" for x in T for k in ("rows", "content")]

    def angka(t, h):
        p = h.split("|")
        return isi[t][(int(p[0]), p[1], p[2])] if len(p) == 3 else mingguan[t][h]

    rows = []
    tiga = nama[:3]
    for H in (H1, H2, H3, H4):
        rows.append(["Tab"] + H)
        rows += [[t] + [angka(t, h) for h in H] for t in tiga]
        rows.append([])
    if len(nama) > 3:
        rows += [[nama[3]] + [angka(nama[3], h) for h in H] for H in (H1, H3, H2, H4)]
    daftar = ["unq"] + list(unq)
    n = max(len(rows), len(daftar))
    rows = [(list(r) + [""] * 22)[:22] for r in rows] + [[""] * 22 for _ in range(n - len(rows))]
    for i in range(n):
        rows[i].append(daftar[i] if i < len(daftar) else "")
    return rows, [["tab#code#creator"]] + [[x] for x in urutan_wk]


def kolom(baris, c1, c2):
    """Ambil potongan kolom seperti di tab tracker (A:H, L:L, R:AB, BE:BJ, AC:AC, BK:BL)."""
    f = {("A", "H"): lambda b: b["AH"], ("L", "L"): lambda b: b["L"], ("R", "AB"): lambda b: b["RAB"], ("BE", "BJ"): lambda b: b["BE"][:6],
         ("AC", "AC"): lambda b: b["AC"], ("BK", "BL"): lambda b: b["BE"][6:]}[(c1, c2)]
    return [list(f(b)) for b in baris]
