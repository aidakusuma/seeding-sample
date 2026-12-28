#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SAMPLING RECAP  -  Short Video (SV) & Livestream (LS)
=====================================================
Pengganti rumus IMPORTRANGE yang sering #REF.

Alur:
  1. Baca data mentah langsung dari Google Sheet (RBP, SKU_MAP, TOP MID, analytics video, raw live, list username LS, form video).
  2. Semua hitungan dikerjakan di Python (pandas).
  3. Hasil ditulis ke file output sebagai NILAI (bukan rumus) -> sheet ringan, tidak bisa #REF.

Cara jalan:
  python sampling_recap.py            -> jalanin SV + LS
  python sampling_recap.py --mode sv  -> SV saja
  python sampling_recap.py --mode ls  -> LS saja
  python sampling_recap.py --lokal    -> hitung saja, hasil disimpan ke folder ./hasil (CSV), tidak menulis ke Google Sheet
"""

import argparse
import datetime as dt
import io
import json
import logging
import os
import re
import sys
import time

import pandas as pd

# ---------------------------------------------------------------------------
# Setup log: tampil di layar + disimpan ke log_sampling.txt
# ---------------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(HERE, "log_sampling.txt")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(LOG_FILE, encoding="utf-8")],
)
log = logging.getLogger("sampling")

BATAL_RX = re.compile(
    r"batal|cancel|tidak jadi|tdk jadi|gak jadi|ga jadi|gajadi|tidak bisa kirim|tdk bisa kirim|gak bisa kirim|ga bisa kirim|gabisa kirim",
    re.I,
)
ADA_UKURAN_RX = re.compile(r"[0-9] ?(ML|GRAM|GR|GM|G)([^A-Z]|$)")
BULAN_ID = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "mei": 5, "may": 5, "jun": 6, "jul": 7,
            "agu": 8, "aug": 8, "agt": 8, "sep": 9, "okt": 10, "oct": 10, "nov": 11, "des": 12, "dec": 12}


# ===========================================================================
# 1. KONEKSI GOOGLE
# ===========================================================================
class Google:
    """Baca & tulis Google Sheet pakai service account."""

    def __init__(self, sa_file):
        import gspread
        from google.oauth2.service_account import Credentials
        from google.auth.transport.requests import AuthorizedSession

        scopes = ["https://www.googleapis.com/auth/spreadsheets",
                  "https://www.googleapis.com/auth/drive.readonly"]
        isi_env = os.environ.get("GOOGLE_CREDENTIALS", "").strip()
        if isi_env:  # dipakai di GitHub Actions (secret)
            creds = Credentials.from_service_account_info(json.loads(isi_env), scopes=scopes)
        else:
            if not os.path.isabs(sa_file):
                sa_file = os.path.join(HERE, sa_file)
            if not os.path.exists(sa_file):
                raise SystemExit(f"File kunci tidak ketemu: {sa_file}\n"
                                 f"Taruh file credentials.json dari Google Cloud di folder ini.")
            creds = Credentials.from_service_account_file(sa_file, scopes=scopes)
        self.email = creds.service_account_email
        self.gc = gspread.authorize(creds)
        self.session = AuthorizedSession(creds)
        self._books = {}

    def book(self, sid):
        if sid not in self._books:
            self._books[sid] = self._retry(lambda: self.gc.open_by_key(sid), f"buka file {sid}")
        return self._books[sid]

    def _retry(self, fn, apa, n=5):  # coba ulang kalau Google lagi sibuk
        for i in range(n):
            try:
                return fn()
            except Exception as e:  # noqa
                msg = str(e)
                if "PERMISSION_DENIED" in msg or "403" in msg and "permission" in msg.lower():
                    raise SystemExit(f"Tidak punya akses saat {apa}.\nShare file itu ke {self.email} (Viewer / Editor).")
                if i == n - 1:
                    raise
                tunggu = 5 * (i + 1)
                log.warning(f"Gagal {apa} ({msg[:120]}), coba lagi {tunggu} detik...")
                time.sleep(tunggu)

    def read_tab(self, sid, tab):
        """Ambil 1 tab utuh sebagai DataFrame string (tanpa header). Pakai export CSV -> kuat untuk ratusan ribu baris."""
        ws = self._retry(lambda: self.book(sid).worksheet(tab), f"cari tab '{tab}'")
        url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv&gid={ws.id}"

        def get():
            r = self.session.get(url, timeout=600)
            if r.status_code == 403:
                raise SystemExit(f"Tidak punya akses ke file {sid}. Share ke {self.email}.")
            r.raise_for_status()
            return r.content

        try:
            raw = self._retry(get, f"download tab '{tab}'", n=3)
            df = pd.read_csv(io.BytesIO(raw), header=None, dtype=str, keep_default_na=False, na_filter=False)
        except SystemExit:
            raise
        except Exception as e:  # cadangan: baca lewat API biasa (lebih lambat)
            log.warning(f"Download CSV gagal ({str(e)[:100]}), pakai cara cadangan...")
            vals = self._retry(lambda: ws.get_all_values(), f"baca tab '{tab}'")
            w = max((len(r) for r in vals), default=0)
            df = pd.DataFrame([r + [""] * (w - len(r)) for r in vals], dtype=str)
        log.info(f"  baca '{tab}' ({sid[:8]}...): {len(df):,} baris")
        return df

    def write_tab(self, sid, tab, rows, tanda=None):
        """Tulis ulang 1 tab (hapus isi lama). rows = list of list.
        tanda: kalau diisi, tab yang SUDAH ADA hanya boleh ditimpa kalau sel A1-nya mengandung teks tanda
        (pengaman supaya tab lama di file activation tidak pernah ketimpa)."""
        import gspread
        book = self.book(sid)
        try:
            ws = book.worksheet(tab)
            if tanda:
                a1 = str(self._retry(lambda: ws.acell("A1").value, f"cek {tab}") or "")
                if not any(t in a1 for t in tanda):
                    log.error(f"  Tab '{tab}' sudah ada dan BUKAN buatan script -> TIDAK ditimpa. Ganti nama tab di config.")
                    return ws
        except gspread.WorksheetNotFound:
            ws = self._retry(lambda: book.add_worksheet(title=tab, rows=100, cols=26), f"bikin tab {tab}")
        n_rows = max(len(rows) + 10, 50)
        n_cols = max((len(r) for r in rows), default=1) + 1
        self._retry(lambda: ws.clear(), f"kosongkan {tab}")
        self._retry(lambda: ws.resize(rows=n_rows, cols=max(n_cols, 5)), f"resize {tab}")
        # tulis per 5000 baris biar aman dari limit
        step = 5000
        for i in range(0, len(rows), step):
            part = rows[i:i + step]
            self._retry(lambda: ws.update(values=part, range_name=f"A{i + 1}", value_input_option="USER_ENTERED"),
                        f"tulis {tab} baris {i + 1}")
        log.info(f"  tulis '{tab}': {len(rows):,} baris")
        return ws


# ===========================================================================
# 2. FUNGSI BANTU
# ===========================================================================
def norm_user(x):
    """Rapikan username: ambil baris pertama, buang link/@/?query, huruf kecil, sisakan a-z 0-9 . _"""
    s = str(x or "").split("\n")[0]
    s = re.sub(r"\?.*$", "", s)
    s = re.sub(r"^.*@", "", s)
    s = s.strip().lower()
    return re.sub(r"[^a-z0-9._]", "", s)


def parse_tanggal(x, hari_ini=None):
    """Ubah teks tanggal RBP (5/10/2026, 22/10/2026, 19 Oktober 2026, 2026-10-05) jadi date. Format Indonesia d/m/y."""
    s = str(x or "").strip()
    if not s:
        return None
    hari_ini = hari_ini or dt.date.today()
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = re.match(r"^\s*(\d{1,2})\s*/\s*(\d{1,2})\s*/\s*(\d{2,4})", s)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y = y + 2000 if y < 100 else y
        cand = []
        for d_, m_ in ((a, b), (b, a)):  # utamakan d/m (Indonesia)
            try:
                cand.append(dt.date(y, m_, d_))
            except ValueError:
                pass
        if not cand:
            return None
        awal_q4 = dt.date(2026, 9, 1)
        for c in cand:  # pilih yang masuk akal (periode Q4, tidak di masa depan)
            if awal_q4 <= c <= hari_ini + dt.timedelta(days=1):
                return c
        return cand[0]
    m = re.match(r"^\s*(\d{1,2})\s+([A-Za-z]+)\.?\s*(\d{4})?", s)
    if m:
        mon = BULAN_ID.get(m.group(2)[:3].lower())
        if mon:
            try:
                return dt.date(int(m.group(3) or 2026), mon, int(m.group(1)))
            except ValueError:
                return None
    return None


def col_idx(huruf):
    n = 0
    for ch in huruf.upper():
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def cell(df, i, huruf):
    j = col_idx(huruf)
    return df.iat[i, j] if j < df.shape[1] else ""


def norm_brand(x):
    return re.sub(r"[^a-z]", "", str(x or "").lower())


# ===========================================================================
# 3. DATA MASTER: SKU_MAP, TOP MID
# ===========================================================================
class SkuMatcher:
    """Cocokkan nama produk TikTok -> PC code sample, aturan sama dengan tracker:
       brand sama + keyword cocok + (ukuran cocok ATAU nama produk tidak menyebut ukuran)."""

    def __init__(self, df):
        self.rules = []
        for i in range(1, len(df)):
            br, pc, nm, kw = (cell(df, i, c) for c in "ABCD")
            sz = cell(df, i, "E")
            if not pc.strip() or not kw.strip():
                continue
            try:
                self.rules.append((norm_brand(br), pc.strip(), nm.strip(), re.compile(kw.strip()),
                                   re.compile(sz.strip()) if sz.strip() else None))
            except re.error as e:
                log.warning(f"Regex SKU_MAP salah di baris {i + 1} ({kw} / {sz}): {e} -> dilewati")
        self.nama_pc = {r[1]: r[2] for r in self.rules}
        self._cache = {}
        log.info(f"  SKU_MAP: {len(self.rules)} aturan")

    def match(self, brand, nama):
        key = (norm_brand(brand), str(nama).upper())
        if key in self._cache:
            return self._cache[key]
        b, n = key
        ada_ukuran = bool(ADA_UKURAN_RX.search(n))
        hasil = []
        for rb, pc, _, kw, sz in self.rules:
            if rb != b and not (rb == "ponds" and b.startswith("pond")):
                continue
            if not kw.search(n):
                continue
            if sz is not None and ada_ukuran and not sz.search(n):
                continue
            if pc not in hasil:
                hasil.append(pc)
        self._cache[key] = hasil
        return hasil


def baca_sku_map(g, cfg):
    """SKU_MAP utama + SKU_MAP tambahan (misal punya tracker UHBS) digabung. Yang tambahan gagal dibaca -> dilewati."""
    df = g.read_tab(cfg["sku_map"]["spreadsheet_id"], cfg["sku_map"]["tab"])
    for t in cfg["sku_map"].get("tambahan", []):
        try:
            x = g.read_tab(t["spreadsheet_id"], t["tab"]).iloc[1:, :5]
            df = pd.concat([df, x], ignore_index=True).fillna("")
        except Exception as e:  # noqa
            log.warning(f"  SKU_MAP tambahan {t.get('_nama', '')} gagal dibaca ({str(e)[:100]}) -> dilewati")
    return df


def load_topmid(df):
    """Tab 'TOP MID': pasangan kolom (username, tier) per brand. Return dict user|BRAND -> tier."""
    brand_kolom = ["VASELINE", "VASELINE", "PONDS", "GAL", "DOVE", "TRESEMME", "CLEAR", "SUNSILK"]
    out = {}
    for k, br in enumerate(brand_kolom):
        cu, ct = 2 * k, 2 * k + 1
        if ct >= df.shape[1]:
            break
        for i in range(1, len(df)):
            u = norm_user(df.iat[i, cu])
            t = str(df.iat[i, ct]).strip().upper()
            if u and t:
                out.setdefault(f"{u}|{br}", t)
    log.info(f"  TOP MID: {len(out)} creator")
    return out


# ===========================================================================
# 4. SAMPLE DARI RBP
# ===========================================================================
ALIAS_PC, ALIAS_NAMA = {}, {}


def load_alias(df):
    """SKU_MAP kolom H:K = produk yang sama tapi kode/nama baru (misal ganti kemasan): H -> I (PC), J -> K (nama)."""
    ALIAS_PC.clear()
    ALIAS_NAMA.clear()
    for i in range(1, len(df)):
        h, i_, j, k = (str(cell(df, i, c)).strip() for c in "HIJK")
        if h and i_:
            ALIAS_PC[h] = i_
        if j and k:
            ALIAS_NAMA[j] = k
    log.info(f"  SKU yang disamakan: {len(ALIAS_PC)} kode")


def kolom_rbp(df, tab):
    """Posisi kolom RBP dicari dari judul baris 2 -> aman kalau tim RBP nambah/geser kolom."""
    def bersih(x):
        return re.sub(r"[^a-z]", "", str(x or "").lower())
    judul = [bersih(x) for x in (df.iloc[1].tolist() if len(df) > 1 else [])]
    cari = {  # huruf lama : potongan judul
        "B": ("picrequest", "pic"), "C": ("requestdate",), "D": ("brand",), "F": ("materialnumber", "pccode"),
        "G": ("materialdescription",), "I": ("username",), "L": ("contactnumber", "contact"), "N": ("notes",),
        "O": ("category",), "P": ("periode",), "T": ("productreceiveddate", "productarrived"),
    }
    pos = {}
    for h, kata in cari.items():
        pos[h] = col_idx(h)
        j = next((judul.index(k) for k in kata if k in judul), None)
        if j is not None:
            pos[h] = j
    geser = pos["I"] - col_idx("I")
    if geser:  # judul yang tulisannya beda ikut digeser sebanyak kolom username
        for h, kata in cari.items():
            if not any(k in judul for k in kata):
                pos[h] = col_idx(h) + geser
        log.info(f"  {tab}: kolom RBP geser {geser} -> disesuaikan")
    return pos


def load_samples(g, cfg, rbp_tabs, cache):
    """Ambil baris sample dari tab RBP, pecah 1 baris = 1 produk (PC code)."""
    rows = []
    for tab in rbp_tabs:
        key = ("rbp", tab)
        if key not in cache:
            cache[key] = g.read_tab(cfg["rbp_id"], tab)
        df = cache[key]
        pos = kolom_rbp(df, tab)

        def kol(i, h):
            return df.iat[i, pos[h]] if pos[h] < df.shape[1] else ""

        for i in range(2, len(df)):  # baris 1-2 header
            user = norm_user(kol(i, "I"))
            if not user:
                continue
            notes = kol(i, "N")
            if BATAL_RX.search(notes or ""):
                continue
            pcs = [p.strip() for p in str(kol(i, "F")).split("\n") if p.strip()]
            nms = [p.strip() for p in str(kol(i, "G")).split("\n") if p.strip()]
            pcs = [ALIAS_PC.get(p, p) for p in pcs]
            nms = [ALIAS_NAMA.get(p, p) for p in nms]
            n = max(len(pcs), len(nms))
            if n == 0:
                continue
            req = parse_tanggal(kol(i, "C"))
            arr = parse_tanggal(kol(i, "T"))
            brand_rbp = kol(i, "D").strip()
            for k in range(n):
                rows.append({
                    "request_date": req, "arrived": arr, "pic": kol(i, "B").strip(),
                    "username": user, "link": f"https://www.tiktok.com/@{user}",
                    "brand": brand_rbp, "pc": pcs[k] if k < len(pcs) else "",
                    "produk": nms[k] if k < len(nms) else "",
                    "periode": kol(i, "P").strip(), "kategori_rbp": kol(i, "O").strip(),
                    "no_telp": kol(i, "L").strip(), "tab_rbp": tab,
                })
    return pd.DataFrame(rows)


def tier_untuk(s, tab_cfg, topmid):
    t = tab_cfg.get("tier", "")
    if t != "topmid":
        return t
    if "MID" in s["tab_rbp"].upper() and "TOP" not in s["tab_rbp"].upper():
        return "MID"
    br = re.sub(r"[^A-Z]", " ", s["brand"].upper()).split()
    br = br[0] if br else ""
    br = "PONDS" if br.startswith("POND") else br
    return topmid.get(f"{s['username']}|{br}", "Not in list")


# ===========================================================================
# 5. SHORT VIDEO
# ===========================================================================
def load_videos(g, cfg, matcher):
    """Gabungkan semua file analytics video -> tabel per creator|pc|video."""
    sv = cfg["sv"]
    frames = []
    for a in sv["analytics"]:
        df = g.read_tab(a["spreadsheet_id"], a["tab"])
        if df.empty:
            continue
        hdr = [h.strip().lower() for h in df.iloc[0]]

        def kol(nama, default_huruf):
            for j, h in enumerate(hdr):
                if h == nama:
                    return j
            return col_idx(default_huruf)

        d = pd.DataFrame({
            "video_id": df.iloc[1:, kol("video id", "B")].str.strip(),
            "post_date": df.iloc[1:, kol("post date", "C")].str.strip().str[:10],
            "creator": df.iloc[1:, kol("creator name", "E")].map(norm_user),
            "product_id": df.iloc[1:, kol("product id", "F")].str.strip(),
            "sku_name": df.iloc[1:, kol("sku name", "G")],
            "brand": df.iloc[1:, kol("brand", "H")].str.strip().str.lower(),
            "gmv": pd.to_numeric(df.iloc[1:, kol("creator video-attributed gmv", "J")].str.replace(",", ""),
                                 errors="coerce").fillna(0),
        })
        d["sumber"] = a.get("nama", "")
        frames.append(d[(d["creator"] != "") & (d["video_id"] != "")])
    if not frames:
        return pd.DataFrame(columns=["creator", "video_id", "post_date", "brand", "pc", "gmv", "link", "sumber"])
    v = pd.concat(frames, ignore_index=True)
    v = v[v["post_date"] >= sv.get("video_mulai", "2000-01-01")]
    # GMV per video per produk
    v = (v.groupby(["creator", "video_id", "product_id", "brand"], as_index=False)
           .agg(post_date=("post_date", "max"), sku_name=("sku_name", "first"), gmv=("gmv", "sum"),
                sumber=("sumber", "first")))
    # mapping produk -> PC code
    v["pcs"] = [matcher.match(b, n) for b, n in zip(v["brand"], v["sku_name"])]
    v = v[v["pcs"].map(len) > 0].explode("pcs").rename(columns={"pcs": "pc"})
    v["link"] = "https://www.tiktok.com/@" + v["creator"] + "/video/" + v["video_id"]
    # 1 video bisa punya beberapa produk yang mengarah ke PC sama -> gabung
    v = (v.groupby(["creator", "pc", "video_id"], as_index=False)
           .agg(post_date=("post_date", "max"), brand=("brand", "first"), gmv=("gmv", "sum"),
                link=("link", "first"), sumber=("sumber", "first")))
    log.info(f"  video ter-mapping ke sample: {len(v):,} baris (creator|pc|video)")
    return v


def load_form_videos(g, cfg, semua_user):
    """Video yang dikirim creator lewat form SOW (tab VIDEO_IDS). Return (df, alias_map)."""
    fv = cfg["sv"].get("form_video")
    if not fv:
        return pd.DataFrame(), {}
    try:
        df = g.read_tab(fv["spreadsheet_id"], fv["tab"])
    except SystemExit:
        raise
    except Exception as e:
        log.warning(f"Form video tidak bisa dibaca ({e}), dilewati.")
        return pd.DataFrame(), {}
    rows, alias = [], {}
    for i in range(1, len(df)):
        brand = cell(df, i, "C").strip().lower()
        upl, rmd = norm_user(cell(df, i, "E")), norm_user(cell(df, i, "F"))
        vid, vus = cell(df, i, "H").strip(), norm_user(cell(df, i, "I"))
        pd_ = str(cell(df, i, "J")).strip()[:10]
        old = rmd if rmd in semua_user else upl if upl in semua_user else vus if vus in semua_user else ""
        if not old or not vid:
            continue
        if vus and vus != old:
            alias[vus] = old
        tgl = parse_tanggal(pd_)
        rows.append({"creator": old, "video_id": vid, "post_date": tgl.isoformat() if tgl else pd_,
                     "brand": brand, "video_user": vus or old})
    return pd.DataFrame(rows), alias


def hitung_sv(samples, vids, B, maks_link=5):
    """Per baris sample: video setelah produk sampai (dibagi Okt/Nov/Des menurut tanggal post) + 5 link GMV terbesar."""
    okt, nov, des, jan = B["okt_mulai"], B["nov_mulai"], B["des_mulai"], B["jan_mulai"]
    grp = {k: d.sort_values("gmv", ascending=False) for k, d in vids.groupby(["creator", "pc"])} if len(vids) else {}
    out = []
    for _, s in samples.iterrows():
        d = grp.get((s["username"], s["pc"]))
        r = {}
        if d is None or d.empty:
            d = pd.DataFrame(columns=["post_date", "gmv", "link"])
        # "SEBULAN" = video bulan Oktober, tidak tergantung tanggal sampai (sama seperti tracker lama)
        sb = d[(d["post_date"] >= okt) & (d["post_date"] < nov)]
        r["video_sebulan"], r["gmv_sebulan"] = len(sb), float(sb["gmv"].sum())
        a = s["arrived"].isoformat() if s["arrived"] else None
        if a:
            ok = d[d["post_date"] >= a]
        else:
            ok = d.iloc[0:0]
        for nama, lo, hi in (("okt", okt, nov), ("nov", nov, des), ("des", des, jan)):
            x = ok[(ok["post_date"] >= lo) & (ok["post_date"] < hi)]
            r[f"video_{nama}"], r[f"gmv_{nama}"] = len(x), float(x["gmv"].sum())
        top = ok.head(maks_link)
        r["post_dates"] = ", ".join(sorted({p for p in ok["post_date"]}))
        for k in range(maks_link):
            r[f"link_{k + 1}"] = top["link"].iat[k] if k < len(top) else ""
            r[f"gmv_{k + 1}"] = float(top["gmv"].iat[k]) if k < len(top) else ""
        r["total_gmv_top"] = float(top["gmv"].sum()) if len(top) else 0
        out.append(r)
    return pd.concat([samples.reset_index(drop=True), pd.DataFrame(out)], axis=1)


# ===========================================================================
# 6. LIVESTREAM
# ===========================================================================
def load_lives(g, cfg, matcher, users):
    """Raw live (bisa beberapa file, misal Okt-Nov + Des) -> hanya creator LS -> mapping produk -> creator|pc|live."""
    sumber = cfg["ls"]["raw_live"]
    if isinstance(sumber, dict):
        sumber = [sumber]
    bagian = []
    for r in sumber:
        log.info(f"  baca raw live: {r.get('_nama', r['spreadsheet_id'])}")
        df = g.read_tab(r["spreadsheet_id"], r["tab"])
        if df is None or len(df) < 2:
            continue
        hdr = [str(h).strip().lower() for h in df.iloc[0]]

        def kol(nama, default_huruf):
            for j, h in enumerate(hdr):
                if h == nama:
                    return j
            return col_idx(default_huruf)

        x = pd.DataFrame({
            "live_id": df.iloc[1:, kol("live id", "B")].astype(str).str.strip(),
            "live_date": df.iloc[1:, kol("live date", "C")].astype(str).str.strip().str[:10],
            "creator": df.iloc[1:, kol("creator name", "F")].map(norm_user),
            "sku_name": df.iloc[1:, kol("sku name", "H")],
            "brand": df.iloc[1:, kol("brand", "I")],
            "gmv": pd.to_numeric(df.iloc[1:, kol("creator live-attributed gmv", "K")].astype(str).str.replace(",", ""),
                                 errors="coerce").fillna(0),
        })
        del df
        bagian.append(x[x["creator"].isin(users) & (x["live_id"] != "")])
    d = pd.concat(bagian, ignore_index=True) if bagian else pd.DataFrame(
        columns=["live_id", "live_date", "creator", "sku_name", "brand", "gmv"])
    d["pcs"] = [matcher.match(b, n) for b, n in zip(d["brand"], d["sku_name"])]
    d = d[d["pcs"].map(len) > 0].explode("pcs").rename(columns={"pcs": "pc"})
    d = d.groupby(["creator", "pc", "live_id"], as_index=False).agg(live_date=("live_date", "min"), gmv=("gmv", "sum"),
                                                          sku=("sku_name", lambda x: "||".join(sorted(set(x)))))
    log.info(f"  live ter-mapping ke sample: {len(d):,} baris (creator|pc|live)")
    return d


def load_ls_list(g, cfg, lst, cache):
    key = ("lslist", lst["tab"])
    if key not in cache:
        cache[key] = g.read_tab(cfg["ls"]["username_file"], lst["tab"])
    df = cache[key]
    if lst.get("mode") == "kolom":
        h = lst.get("baris_header", 1) - 1
        heads = [str(x).strip().upper() for x in df.iloc[h]] if len(df) > h else []
        cols = [j for j, x in enumerate(heads) if x in [c.upper() for c in lst["kolom"]]]
        vals = df.iloc[h + 1:, cols].values.ravel() if cols else []
    else:
        vals = df.iloc[1:, :].values.ravel()
    return {norm_user(v) for v in vals if norm_user(v)}


def mulai_hitung(req, arr, B):
    """Tanggal mulai hitung konten/live untuk 1 sample (sama dengan aturan di tracker):
    - biasanya = tanggal produk sampai (RBP kolom T)
    - KHUSUS sample yang di-request Desember: kalau tanggal sampai masih kosong / lewat cutoff (des_cutoff_sampai),
      pakai tanggal request supaya konten yang sudah ada sampai cutoff tetap kehitung."""
    cut = B.get("des_cutoff_sampai")
    if req and cut and req.isoformat() >= B["des_mulai"] and (not arr or arr.isoformat() > cut):
        return req
    return arr


def hitung_ls(samples, lives, B):
    okt, nov, des, jan = B["okt_mulai"], B["nov_mulai"], B["des_mulai"], B["jan_mulai"]
    grp = {k: d for k, d in lives.groupby(["creator", "pc"])} if len(lives) else {}
    out = []
    for _, s in samples.iterrows():
        d = grp.get((s["username"], s["pc"]))
        r = {}
        m0 = mulai_hitung(s["request_date"], s["arrived"], B)
        a = m0.isoformat() if m0 else None
        ok = d[d["live_date"] >= a] if (d is not None and a) else None
        r["sku_live"] = "\n".join(sorted({n for v in ok["sku"] for n in v.split("||") if n})) if ok is not None and len(ok) else ""
        r["ls_id"] = ", ".join(sorted(set(ok["live_id"]))) if ok is not None and len(ok) else ""
        r["tanggal_live"] = ", ".join(sorted(set(ok["live_date"]))) if ok is not None and len(ok) else ""
        for nama, lo, hi in (("okt", okt, nov), ("nov", nov, des), ("des", des, jan)):
            if ok is None:
                r[f"ls_{nama}"], r[f"gmv_{nama}"] = 0, 0.0
            else:
                x = ok[(ok["live_date"] >= lo) & (ok["live_date"] < hi)]
                r[f"ls_{nama}"], r[f"gmv_{nama}"] = x["live_id"].nunique(), float(x["gmv"].sum())
        out.append(r)
    return pd.concat([samples.reset_index(drop=True), pd.DataFrame(out)], axis=1)


# ===========================================================================
# 7. RINGKASAN & FORMAT OUTPUT
# ===========================================================================
def bulan_request(d, B):
    if not d:
        return None
    s = d.isoformat()
    if B["okt_mulai"] <= s < B["nov_mulai"]:
        return "Okt"
    if B["nov_mulai"] <= s < B["des_mulai"]:
        return "Nov"
    if B["des_mulai"] <= s < B["jan_mulai"]:
        return "Des"
    return None


def ringkas(df, mode, B):
    """Ringkasan per bulan request (Okt/Nov/Des)."""
    hasil = {}
    df = df.copy()
    df["bln"] = df["request_date"].map(lambda d: bulan_request(d, B))
    for bln in ("Okt", "Nov", "Des"):
        x = df[df["bln"] == bln]
        r = {"#Creator (unik)": x["username"].nunique(), "#Sample": len(x),
             "#Sample sudah sampai": int(x["arrived"].notna().sum())}
        if mode == "sv":
            tot = x[["video_okt", "video_nov", "video_des"]].sum(axis=1) if len(x) else pd.Series(dtype=float)
            gmv = x[["gmv_okt", "gmv_nov", "gmv_des"]].sum(axis=1) if len(x) else pd.Series(dtype=float)
            r["#Creator post video (min 1)"] = x.loc[tot > 0, "username"].nunique() if len(x) else 0
            r["Expected konten (sample x5)"] = len(x) * 5
            r["Total konten real"] = int(tot.sum())
            r["Total GMV (Rp)"] = float(gmv.sum())
            r["#Sample ada video (min 1)"] = int((tot >= 1).sum())
            r["#Sample ada video (min 5)"] = int((tot >= 5).sum())
            r["% konten vs target"] = (tot.sum() / (len(x) * 5)) if len(x) else 0
        else:
            tot = x[["ls_okt", "ls_nov", "ls_des"]].sum(axis=1) if len(x) else pd.Series(dtype=float)
            gmv = x[["gmv_okt", "gmv_nov", "gmv_des"]].sum(axis=1) if len(x) else pd.Series(dtype=float)
            r["#Creator sudah live (min 1)"] = x.loc[tot > 0, "username"].nunique() if len(x) else 0
            r["Total sesi live (per sample)"] = int(tot.sum())
            r["Total GMV live (Rp)"] = float(gmv.sum())
        hasil[bln] = r
    return hasil


def fmt(v):
    if hasattr(v, "item") and not isinstance(v, (str, bytes)):
        try:
            v = v.item()
        except Exception:
            pass
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def kosong(mode):
    kol = ["request_date", "arrived", "username", "pc"]
    kol += (["video_okt", "video_nov", "video_des"] if mode == "sv" else ["ls_okt", "ls_nov", "ls_des"])
    kol += ["gmv_okt", "gmv_nov", "gmv_des"]
    return pd.DataFrame(columns=kol)


def susun_tab(nama, df, ring, mode):
    rows = [[f"{nama} — {'SHORT VIDEO' if mode == 'sv' else 'LIVESTREAM'} SAMPLING",
             "", "", f"Update: {dt.datetime.now():%d %b %Y %H:%M}"],
            ["", "", "", "", "Oktober", "November", "Desember"]]
    for k in ring["Okt"]:
        rows.append(["", "", "", k] + [fmt(ring[b][k]) for b in ("Okt", "Nov", "Des")])
    while len(rows) < 13:
        rows.append([])
    if mode == "sv":
        kol = (["REQUEST DATE", "PRODUCT ARRIVED", "PIC", "USERNAME", "LINK", "BRAND", "PC CODE", "PRODUCTS NAME",
                "PERIODE", "TIER", "NO TELP (RBP)", "POST DATE"]
               + sum([[f"LINK POST {k}", f"GMV PID {k}"] for k in range(1, 6)], [])
               + ["TOTAL GMV (5 VIDEO)", "JML VIDEO SEBULAN (OKT)", "TOTAL GMV SEBULAN (OKT)",
                  "JML VIDEO SETELAH SAMPAI (OKT)", "GMV SETELAH SAMPAI (OKT)",
                  "JML VIDEO SETELAH SAMPAI (NOV)", "GMV SETELAH SAMPAI (NOV)",
                  "JML VIDEO SETELAH SAMPAI (DES)", "GMV SETELAH SAMPAI (DES)", "KATEGORI RBP", "TAB RBP"])
        keys = (["request_date", "arrived", "pic", "username", "link", "brand", "pc", "produk", "periode", "tier",
                 "no_telp", "post_dates"] + sum([[f"link_{k}", f"gmv_{k}"] for k in range(1, 6)], [])
                + ["total_gmv_top", "video_sebulan", "gmv_sebulan", "video_okt", "gmv_okt", "video_nov", "gmv_nov",
                   "video_des", "gmv_des", "kategori_rbp", "tab_rbp"])
    else:
        kol = ["REQUEST DATE", "PRODUCT ARRIVED", "PIC", "USERNAME", "LINK", "BRAND", "PC CODE", "PRODUCTS NAME",
               "PERIODE", "TIER", "NO TELP (RBP)", "SKU LIVE YANG KE-MAPPING", "TANGGAL LIVE (SETELAH SAMPAI)",
               "#LS SETELAH SAMPAI (OKT)", "GMV LIVE (OKT)", "#LS SETELAH SAMPAI (NOV)", "GMV LIVE (NOV)",
               "#LS SETELAH SAMPAI (DES)", "GMV LIVE (DES)", "KATEGORI RBP", "TAB RBP"]
        keys = ["request_date", "arrived", "pic", "username", "link", "brand", "pc", "produk", "periode", "tier",
                "no_telp", "sku_live", "tanggal_live", "ls_okt", "gmv_okt", "ls_nov", "gmv_nov", "ls_des", "gmv_des", "kategori_rbp", "tab_rbp"]
    rows.append(kol)
    for _, r in df.iterrows():
        baris = []
        for k in keys:
            v = fmt(r.get(k, ""))
            if k == "no_telp" and v != "":
                v = "'" + str(v)  # biar tidak berubah jadi angka
            baris.append(v)
        rows.append(baris)
    return rows


def susun_ringkasan(semua, mode):
    if mode == "sv":
        met = ["#Creator (unik)", "#Sample", "#Sample sudah sampai", "#Creator post video (min 1)",
               "Expected konten (sample x5)", "Total konten real", "Total GMV (Rp)"]
    else:
        met = ["#Creator (unik)", "#Sample", "#Sample sudah sampai", "#Creator sudah live (min 1)",
               "Total sesi live (per sample)", "Total GMV live (Rp)"]
    rows = [[f"RINGKASAN {'SHORT VIDEO' if mode == 'sv' else 'LIVESTREAM'} SAMPLING Q4",
             f"Update: {dt.datetime.now():%d %b %Y %H:%M}"],
            [""] + sum([[b] + [""] * (len(met) - 1) for b in ("Oktober", "November", "Desember")], []),
            ["Tab"] + met * 3]
    tot = [0] * (len(met) * 3)
    for nama, ring in semua:
        baris = [nama]
        for b in ("Okt", "Nov", "Des"):
            baris += [fmt(ring[b][m]) for m in met]
        for i, v in enumerate(baris[1:]):
            tot[i] += v if isinstance(v, (int, float)) else 0
        rows.append(baris)
    rows.append(["TOTAL (jumlah tab)"] + [fmt(float(t)) for t in tot])
    rows.append([])
    rows.append(["Catatan: #Creator di baris TOTAL dijumlah per tab (creator yang ada di 2 tab terhitung 2)."])
    return rows


# ===========================================================================
# 8. MAIN
# ===========================================================================
def jalankan(mode, cfg, g, lokal):
    B = cfg["bulan"]
    cache = {}
    log.info("Baca SKU_MAP & TOP MID ...")
    sku_df = baca_sku_map(g, cfg)
    matcher = SkuMatcher(sku_df)
    load_alias(sku_df)
    topmid = load_topmid(g.read_tab(cfg["topmid"]["spreadsheet_id"], cfg["topmid"]["tab"]))
    sec = cfg[mode]

    # --- kumpulkan sample per tab
    tab_samples = []
    for t in sec["tabs"]:
        log.info(f"[{mode.upper()}] sample tab {t['nama']}")
        s = load_samples(g, cfg, t["rbp_tabs"], cache)
        if mode == "ls" and len(s):
            daftar = load_ls_list(g, cfg, t["list"], cache)
            s = s[s["username"].isin(daftar)]
        if len(s):
            s["tier"] = [tier_untuk(r, t, topmid) for _, r in s.iterrows()]
        tab_samples.append((t, s))

    semua_user = set()
    for _, s in tab_samples:
        if len(s):
            semua_user |= set(s["username"])

    # --- LS untuk tab SV: hitung live juga untuk semua sample SV
    lsv = cfg["ls"].get("ls_untuk_sv") if mode == "ls" else None
    sv_samples = None
    if lsv:
        bag = []
        sv_per_tab = []
        for t in cfg["sv"]["tabs"]:
            x = load_samples(g, cfg, t["rbp_tabs"], cache)
            if len(x):
                bag.append(x)
            sv_per_tab.append((t["nama"], x))
        if bag:
            sv_samples = pd.concat(bag, ignore_index=True)
            boleh = daftar_user_ls(g, cfg, lsv, cache)
            if boleh:
                n0 = len(sv_samples)
                sv_samples = sv_samples[sv_samples["username"].isin(boleh)]
                sv_per_tab = [(n, x[x["username"].isin(boleh)] if len(x) else x) for n, x in sv_per_tab]
                log.info(f"[LS untuk SV] filter username LS: {len(boleh):,} username -> {len(sv_samples):,} dari {n0:,} baris sample SV")
            semua_user |= set(sv_samples["username"])
            log.info(f"[LS untuk SV] {len(sv_samples):,} baris sample SV ikut dihitung live-nya")

    # --- data performa
    if mode == "sv":
        log.info("Baca video analytics (OKT/NOV/DES) ...")
        vids = load_videos(g, cfg, matcher)
        form, alias = load_form_videos(g, cfg, semua_user)
        if alias and len(vids):
            vids["creator"] = vids["creator"].map(lambda u: alias.get(u, u))
        if len(form):
            # video form yang tidak ada di analytics -> GMV 0, PC = PC sample pertama creator itu di brand tsb
            known = set(vids["video_id"]) if len(vids) else set()
            form = form[~form["video_id"].isin(known)]
    else:
        log.info("Baca raw live (file besar, sabar ya) ...")
        lives = load_lives(g, cfg, matcher, semua_user)

    hasil_ring = []
    for t, s in tab_samples:
        if len(s) == 0:
            df = kosong(mode)
        elif mode == "sv":
            rx = re.compile(t.get("brand_regex", "."))
            v = vids[vids["brand"].map(lambda b: bool(rx.search(b)))] if len(vids) else vids
            if len(form):
                f = form[form["brand"].map(lambda b: bool(rx.search(b)))].copy()
                if len(f):
                    pc_pertama = s.drop_duplicates("username").set_index("username")["pc"]
                    f["pc"] = f["creator"].map(pc_pertama)
                    f = f[f["pc"].notna()]
                    f["gmv"] = 0.0
                    f["link"] = "https://www.tiktok.com/@" + f["video_user"] + "/video/" + f["video_id"]
                    f["sumber"] = "FORM"
                    v = pd.concat([v, f[["creator", "pc", "video_id", "post_date", "brand", "gmv", "link", "sumber"]]],
                                  ignore_index=True)
            df = hitung_sv(s, v, B)
        else:
            df = hitung_ls(s, lives, B)
        ring = ringkas(df, mode, B)
        hasil_ring.append((t["nama"], ring))
        rows = susun_tab(t["nama"], df, ring, mode)
        if lokal:
            os.makedirs(os.path.join(HERE, "hasil"), exist_ok=True)
            pd.DataFrame(rows).to_csv(os.path.join(HERE, "hasil", f"{mode}_{t['nama']}.csv"), index=False, header=False)
        else:
            tulis_semua(g, sec, t["nama"], rows)

    rows = susun_ringkasan(hasil_ring, mode)
    if lokal:
        pd.DataFrame(rows).to_csv(os.path.join(HERE, "hasil", f"{mode}_RINGKASAN.csv"), index=False, header=False)
    else:
        tulis_semua(g, sec, "RINGKASAN", rows, ringkasan=True)

    if lsv and sv_samples is not None:
        rows = susun_ls_untuk_sv(sv_samples, lives, B)
        if lokal:
            pd.DataFrame(rows).to_csv(os.path.join(HERE, "hasil", "LS_UNTUK_SV.csv"), index=False, header=False)
        else:
            for o in sec.get("output_tambahan", []):
                g.write_tab(o["spreadsheet_id"], lsv.get("tab", "LS_UNTUK_SV"), rows,
                            tanda=("SHORT VIDEO SAMPLING", "LIVESTREAM SAMPLING"))
        log.info(f"[LS untuk SV] {len(rows) - 2:,} kunci username|PC ditulis")
        if lsv.get("tab_week"):
            rows = susun_ls_week(sv_per_tab, sv_samples, lives, B)
            if lokal:
                pd.DataFrame(rows).to_csv(os.path.join(HERE, "hasil", "RECAP_LS_WEEK.csv"), index=False, header=False)
            else:
                for o in sec.get("output_tambahan", []):
                    g.write_tab(o["spreadsheet_id"], lsv["tab_week"], rows,
                                tanda=("SHORT VIDEO SAMPLING", "LIVESTREAM SAMPLING"))
            log.info("[LS per week] RECAP_LS_WEEK ditulis")
            if not lokal:
                try:
                    tulis_all_unq(g, B)
                except Exception as e:  # noqa
                    log.warning(f"[ALL UNQ] gagal ({str(e)[:150]}), angka lama tetap dipakai")
    log.info(f"[{mode.upper()}] SELESAI")


def daftar_user_ls(g, cfg, lsv, cache):
    """Username yang boleh dihitung LS-nya di tab SV: semua list di file username LS + sumber tambahan (misal form Ponds)."""
    boleh = set()
    for t in cfg["ls"]["tabs"]:
        try:
            boleh |= set(load_ls_list(g, cfg, t["list"], cache))
        except Exception as e:
            log.error(f"  gagal baca list {t['list'].get('tab')}: {e}")
    for src in lsv.get("username_tambahan", []):
        try:
            df = g.read_tab(src["spreadsheet_id"], src["tab"])
            mulai = src.get("baris_mulai", 2) - 1
            for huruf in src["kolom"]:
                j = col_idx(huruf)
                if df is not None and j < df.shape[1]:
                    boleh |= {norm_user(v) for v in df.iloc[mulai:, j]}
            log.info(f"  + username dari {src.get('_nama', src['tab'])}")
        except Exception as e:
            log.error(f"  gagal baca username tambahan {src.get('_nama')}: {e}")
    boleh = {u for u in boleh if re.search(r"[a-z]", u)}  # buang angka/teks non-username (GMV, tier, dll)
    return boleh


def susun_ls_untuk_sv(sv_samples, lives, B):
    """Tab bantu: 1 baris per username|PC sample SV -> #LS per bulan, GMV live, LS ID, tanggal live (setelah produk sampai).
    Dipakai rumus VLOOKUP di kolom paling kanan tab-tab SV di activation."""
    x = sv_samples.copy()
    x["pc"] = x["pc"].astype(str).str.strip()
    x = x[(x["username"] != "") & (x["pc"] != "")]
    x["_arr"] = [(m.isoformat() if m else "9999") for m in (mulai_hitung(r, a, B) for r, a in zip(x["request_date"], x["arrived"]))]
    x = x.sort_values("_arr").drop_duplicates(["username", "pc"]).drop(columns="_arr")  # pakai tanggal mulai paling awal
    df = hitung_ls(x.reset_index(drop=True), lives, B)

    def teks(v, maks=45000):
        v = str(v or "")
        if len(v) > maks:
            v = v[:maks].rsplit(", ", 1)[0] + ", ..."
        return ("'" + v) if v else ""

    rows = [["LS_UNTUK_SV — LIVESTREAM SAMPLING (tab bantu buatan script, jangan diedit/dihapus)"],
            ["KEY (username|PC)", "#LS SETELAH SAMPAI (OKT)", "#LS SETELAH SAMPAI (NOV)", "#LS SETELAH SAMPAI (DES)",
             "GMV LIVE SETELAH SAMPAI", "LS ID", "TANGGAL LIVE"]]
    for _, r in df.iterrows():
        rows.append([f"{r['username']}|{r['pc']}", int(r["ls_okt"]), int(r["ls_nov"]), int(r["ls_des"]),
                     fmt(float(r["gmv_okt"] + r["gmv_nov"] + r["gmv_des"])), teks(r["ls_id"]), teks(r["tanggal_live"])])
    return rows


URUTAN_WEEK = ["VASELINE TOP CREATOR", "VASELINE MID CREATOR", "VASELINE NEW CREATOR", "VASELINE MEGAMCN",
               "PONDS TOP CREATOR", "PONDS MID CREATOR", "PONDS NEW CREATOR", "PONDS MEGAMCN",
               "GAL TOP CREATOR", "GAL MID CREATOR", "GAL NEW CREATOR", "GAL MEGAMCN",
               "UHBS TOP CREATOR", "UHBS NEW CREATOR", "UHBS MEGAMCN"]
NAMA_BLN = {10: "Oct", 11: "Nov", 12: "Dec"}
LS_KEYS = set()
TRACKERS = ["1sM3dRB-B2XMH2jk-unyS20miaIBA0HQpBnif46ugOWc", "16plUFwC0dnZBXS8VybkoDRZKIX8xWeUjHVSfsleUe2o",
            "1WNow7vFsqI7BxfFMDA0TRnb94a07fQIIfcAAcbe2rdE", "1DOqr7RPZt2-Y35JdSIcbh6OqshVw7c4GDwVVfnHYavs"]
ACT_ID = "1UYOjJGkU6T5_wEh4A7q55gjpGKiN9Zl5X8JvhURRaRE"


def susun_ls_week(sv_per_tab, sv_samples, lives, B):
    """Tab bantu RECAP_LS_WEEK: sesi LS & unique creator live per week, per tab SV, per bulan request.
    Layout sama persis dengan tabel video di 'RECAP WEEK & TIER' (blok mulai baris 2, 21, 40).
    Aturan = kolom LS di tab SV: 1 sesi = 1 live ID per username|PC, dihitung sejak tanggal mulai (produk sampai /
    aturan Desember), bulan request Okt -> live Okt-Des, Nov -> Nov-Des, Des -> Des."""
    x = sv_samples.copy()
    x["pc"] = x["pc"].astype(str).str.strip()
    x["_m"] = [mulai_hitung(r, a, B) for r, a in zip(x["request_date"], x["arrived"])]
    x = x[x["_m"].notna() & (x["pc"] != "")]
    start = x.groupby(["username", "pc"])["_m"].min().to_dict()
    grp = {k: d for k, d in lives.groupby(["creator", "pc"])} if len(lives) else {}

    def wk(s):
        y, m, d = int(s[:4]), int(s[5:7]), int(s[8:10])
        return f"{NAMA_BLN.get(m, m)} W{min((d - 1) // 7 + 1, 5)}"

    per_tab = dict(sv_per_tab)
    lebar = 35
    rows = [[f"RECAP_LS_WEEK — LIVESTREAM SAMPLING per week (tab bantu buatan script, jangan diedit/dihapus)",
             "", "", f"Update: {dt.datetime.now():%d %b %Y %H:%M}"]]
    for judul, bln, mulai in (("OKTOBER", 10, B["okt_mulai"]), ("NOVEMBER", 11, B["nov_mulai"]),
                              ("DESEMBER", 12, B["des_mulai"])):
        weeks = [f"{NAMA_BLN[m]} W{w}" for m in range(bln, 13) for w in range(1, 6)]
        head_a = [f"JUMLAH SESI LS PER WEEK — produk di-request {judul}"] + [""] * 17
        rows.append((head_a + [f"UNIQUE CREATOR LIVE PER WEEK — produk di-request {judul}"])[:lebar])
        rows.append((["Tab"] + weeks + ["Total"] + [""] * (17 - len(weeks) - 1) + ["Tab"] + weeks + ["Unique total"])[:lebar])
        tot_s = {w: 0 for w in weeks}
        tot_c = {w: set() for w in weeks}
        tot_all = set()
        for nama in URUTAN_WEEK:
            df = per_tab.get(nama)
            sesi = {w: 0 for w in weeks}
            cr = {w: set() for w in weeks}
            semua = set()
            if df is not None and len(df):
                b = df[df["request_date"].map(lambda d: d is not None and d.month == bln and d.year == 2026)]
                for u, pc in zip(b["username"], b["pc"].astype(str).str.strip()):
                    st = start.get((u, pc))
                    d = grp.get((u, pc))
                    if st is None or d is None:
                        continue
                    ok = d[(d["live_date"] >= st.isoformat()) & (d["live_date"] >= mulai) & (d["live_date"] < B["jan_mulai"])]
                    for ld in ok["live_date"]:
                        w = wk(ld)
                        if w in sesi:
                            sesi[w] += 1
                            cr[w].add(u)
                            LS_KEYS.add(f"{nama}#{bln}|{int(ld[5:7])}W{min((int(ld[8:10]) - 1) // 7 + 1, 5)}#{str(u).strip().lower()}")
                            semua.add(u)
            for w in weeks:
                tot_s[w] += sesi[w]
                tot_c[w] |= cr[w]
            tot_all |= semua
            kiri = [nama] + [sesi[w] for w in weeks] + [sum(sesi.values())]
            kanan = [nama] + [len(cr[w]) for w in weeks] + [len(semua)]
            rows.append(kiri + [""] * (18 - len(kiri)) + kanan)
        kiri = ["TOTAL"] + [tot_s[w] for w in weeks] + [sum(tot_s.values())]
        kanan = ["TOTAL (unique lintas tab & brand)"] + [len(tot_c[w]) for w in weeks] + [len(tot_all)]
        rows.append(kiri + [""] * (18 - len(kiri)) + kanan)
        rows.append([])
    return rows


def tulis_all_unq(g, B):
    """Unique creator ALL (video + live) per week -> tab RECAP_ALL_UNQ. Kunci video dari tab TRK_<BRAND>_WKUNQ di
    activation (salinan WK_UNQ tracker dari tombol_update), kunci live dari LS_KEYS (diisi susun_ls_week)."""
    sv_keys = set()
    for b, tid in zip(["VASELINE", "PONDS", "GAL", "UHBS"], TRACKERS):
        try:
            v = list(g.read_tab(ACT_ID, f"TRK_{b}_WKUNQ")[0])[1:]
        except Exception as e:  # tab bantu belum ada -> baca langsung dari tracker
            log.info(f"[ALL UNQ] TRK_{b}_WKUNQ tidak ada ({str(e)[:60]}), baca WK_UNQ tracker")
            v = g.gc.open_by_key(tid).worksheet("WK_UNQ").col_values(1)[1:]
        for k in v:
            p3 = str(k).split("#")
            if len(p3) == 3 and p3[2].strip():
                sv_keys.add(f"{p3[0].strip()}#{p3[1].strip()}#{p3[2].strip().lower()}")
    log.info(f"[ALL UNQ] kunci video {len(sv_keys):,}, kunci live {len(LS_KEYS):,}")
    keys = sv_keys | LS_KEYS
    rows = [["RECAP_ALL_UNQ — tab bantu buatan script (LIVESTREAM SAMPLING + video), jangan diedit",
             f"Update: {dt.datetime.now():%d %b %Y %H:%M}"]]
    for judul, bln in (("OKTOBER", 10), ("NOVEMBER", 11), ("DESEMBER", 12)):
        wcode = [(f"{m}W{w}", f"{NAMA_BLN[m]} W{w}") for m in range(bln, 13) for w in range(1, 6)]
        rows.append([f"UNIQUE CREATOR ALL (VIDEO + LIVE) PER WEEK — produk di-request {judul}"])
        rows.append(["Tab"] + [b for _, b in wcode] + ["Unique total"])
        tot = {c: set() for c, _ in wcode}
        tot_all = set()
        for nama in URUTAN_WEEK:
            per = {c: set() for c, _ in wcode}
            for k in keys:
                tb, code, u = k.split("#")
                if tb != nama:
                    continue
                coh, wk = code.split("|")
                if coh == str(bln) and wk in per:
                    per[wk].add(u)
            semua = set().union(*per.values())
            for c in per:
                tot[c] |= per[c]
            tot_all |= semua
            rows.append([nama] + [len(per[c]) for c, _ in wcode] + [len(semua)])
        rows.append(["TOTAL (unique lintas tab & brand)"] + [len(tot[c]) for c, _ in wcode] + [len(tot_all)])
        rows.append([])
    g.write_tab(ACT_ID, "RECAP_ALL_UNQ", rows, tanda=("SHORT VIDEO SAMPLING", "LIVESTREAM SAMPLING"))
    log.info("[ALL UNQ] RECAP_ALL_UNQ ditulis")


def jalankan_allunq(cfg, g):
    """Unique creator ALL (video SV + live LS) per week: gabungan kunci WK_UNQ tracker (SV) + kunci live (LS).
    Cuma nulis 1 tab bantu RECAP_ALL_UNQ di file activation, tab lain nggak disentuh."""
    B = cfg["bulan"]; cache = {}
    lsv = cfg["ls"]["ls_untuk_sv"]
    sv_per_tab = []; bag = []
    for t in cfg["sv"]["tabs"]:
        x = load_samples(g, cfg, t["rbp_tabs"], cache)
        if len(x): bag.append(x)
        sv_per_tab.append((t["nama"], x))
    sv_samples = pd.concat(bag, ignore_index=True)
    boleh = daftar_user_ls(g, cfg, lsv, cache)
    sv_samples = sv_samples[sv_samples["username"].isin(boleh)]
    sv_per_tab = [(n, x[x["username"].isin(boleh)] if len(x) else x) for n, x in sv_per_tab]
    sku_df = baca_sku_map(g, cfg)
    matcher = SkuMatcher(sku_df)
    load_alias(sku_df)
    lives = load_lives(g, cfg, matcher, set(sv_samples["username"]))
    LS_KEYS.clear()
    susun_ls_week(sv_per_tab, sv_samples, lives, B)
    tulis_all_unq(g, B)
    log.info("[ALL UNQ] SELESAI")


def tulis_semua(g, sec, nama, rows, ringkasan=False):
    """Tulis ke file output utama (kalau diisi) + semua output tambahan (misal file activation)."""
    tanda = ("SHORT VIDEO SAMPLING", "LIVESTREAM SAMPLING")  # judul A1 buatan script selalu mengandung salah satu ini
    if not str(sec.get("output_id", "")).startswith("ISI_") and sec.get("output_id"):
        ws = g.write_tab(sec["output_id"], nama, rows, tanda=tanda)
        if ringkasan:
            try:
                ws.update_index(0)
            except Exception:
                pass
    for o in sec.get("output_tambahan", []):
        if ringkasan:
            tab = o.get("nama_ringkasan", "RINGKASAN " + o.get("akhiran", "").strip())
        else:
            tab = nama + o.get("akhiran", "")
        g.write_tab(o["spreadsheet_id"], tab, rows, tanda=tanda)


def main():
    ap = argparse.ArgumentParser(description="Recap sampling SV & LS")
    ap.add_argument("--mode", choices=["sv", "ls", "semua", "allunq"], default="semua")
    ap.add_argument("--lokal", action="store_true", help="tulis hasil ke folder ./hasil (CSV), bukan ke Google Sheet")
    ap.add_argument("--config", default=os.path.join(HERE, "config.json"))
    a = ap.parse_args()

    with open(a.config, encoding="utf-8") as f:
        cfg = json.load(f)
    g = Google(cfg["service_account_file"])
    log.info(f"Login sebagai {g.email}")
    if a.mode == "allunq":
        jalankan_allunq(cfg, g)
        return
    modes = ["sv", "ls"] if a.mode == "semua" else [a.mode]
    for m in modes:
        punya_output = (not str(cfg[m].get("output_id", "ISI_")).startswith("ISI_")) or cfg[m].get("output_tambahan")
        if not a.lokal and not punya_output:
            log.error(f"output_id untuk {m.upper()} belum diisi di config.json -> dilewati")
            continue
        mulai = time.time()
        try:
            jalankan(m, cfg, g, a.lokal)
        except SystemExit:
            raise
        except Exception:
            log.exception(f"[{m.upper()}] ERROR - lihat detail di atas / log_sampling.txt")
            continue
        log.info(f"[{m.upper()}] waktu: {time.time() - mulai:.0f} detik")


if __name__ == "__main__":
    main()
