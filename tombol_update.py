"""TOMBOL UPDATE RECAP (dijalankan manual dari GitHub -> Actions -> "Tombol Update Recap" -> Run workflow).

Apa yang dilakukan:
1. Baca hasil hitungan di 4 file tracker (REKAP_BRAND + WK_UNQ) -> tempel sebagai NILAI ke tab bantu
   TRK_<BRAND>_REKAP / TRK_<BRAND>_WKUNQ di file activation (dipakai RECAP_SRC, RECAP_UNQ, RECAP_WKUNQ).
2. Baca data baris tiap tab tracker -> tempel sebagai NILAI ke 15 tab "... CONTENT SAMPLING" di file activation
   (ganti IMPORTRANGE yang sering #REF kalau tracker lagi berat).
3. PENGAMAN: kalau tracker gagal dibaca / isinya error / tiba-tiba 0 / barisnya jauh berkurang,
   data brand itu TIDAK ditimpa (angka terakhir yang benar tetap dipakai).
4. Tulis "Update terakhir" + status tiap brand di RECAP WEEK & TIER (J1) dan Ringkasan Seeding SOW (A2).
"""
import datetime as dt
import hashlib
import json
import logging
import os
import re
import sys
import time
from zoneinfo import ZoneInfo

import gspread
from google.oauth2.service_account import Credentials
from gspread.utils import rowcol_to_a1, a1_to_rowcol

import mesin_sv

HERE = os.path.dirname(os.path.abspath(__file__))
ACT = "1UYOjJGkU6T5_wEh4A7q55gjpGKiN9Zl5X8JvhURRaRE"
WIB = ZoneInfo("Asia/Jakarta")
SUMBER = (os.environ.get("SUMBER") or "MESIN").upper()  # MESIN = hitung di Python | TRACKER = salin hasil rumus tracker (cara lama)
ERR = ("#REF!", "#N/A", "#VALUE!", "#ERROR!", "#DIV/0!", "#NAME?", "#NUM!", "#NULL!", "Loading...")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout),
                              logging.FileHandler(os.path.join(HERE, "log_tombol.txt"), encoding="utf-8")])
log = logging.getLogger("tombol")


def retry(fn, apa, n=6):
    for i in range(n):
        try:
            return fn()
        except gspread.WorksheetNotFound:
            raise
        except Exception as e:  # noqa
            if i == n - 1:
                raise
            t = 10 * (i + 1)
            log.warning(f"  gagal {apa} ({str(e)[:120]}), coba lagi {t} detik")
            time.sleep(t)


def login():
    scopes = ["https://www.googleapis.com/auth/spreadsheets"]
    env = os.environ.get("GOOGLE_CREDENTIALS", "").strip()
    if env:
        creds = Credentials.from_service_account_info(json.loads(env), scopes=scopes)
    else:
        creds = Credentials.from_service_account_file(os.path.join(HERE, "credentials.json"), scopes=scopes)
    return gspread.authorize(creds)


def ada_error(rows):
    return sum(1 for r in rows for x in r if isinstance(x, str) and x.strip() in ERR)


def angka(rows):
    s = 0.0
    for r in rows:
        for x in r[1:]:
            if isinstance(x, (int, float)):
                s += x
    return s


def rapikan(vals):
    while vals and not any(str(x).strip() for x in vals[-1]):
        vals.pop()
    w = max((len(r) for r in vals), default=1)
    return [list(r) + [""] * (w - len(r)) for r in vals]


def tulis_tab_bantu(book, nama, rows):
    try:
        ws = retry(lambda: book.worksheet(nama), f"buka tab {nama}")
    except gspread.WorksheetNotFound:
        ws = retry(lambda: book.add_worksheet(title=nama, rows=max(len(rows) + 10, 100), cols=max(len(rows[0]) if rows else 1, 26)),
                   f"bikin {nama}")
        retry(lambda: book.batch_update({"requests": [{"updateSheetProperties": {
            "properties": {"sheetId": ws.id, "hidden": True}, "fields": "hidden"}}]}), "sembunyiin tab")
    need_r, need_c = len(rows) + 10, max((len(r) for r in rows), default=1)
    if ws.row_count < need_r or ws.col_count < need_c:
        retry(lambda: ws.resize(rows=max(ws.row_count, need_r), cols=max(ws.col_count, need_c)), "resize")
    retry(lambda: ws.clear(), f"kosongin {nama}")
    for s in range(0, len(rows), 20000):
        part = rows[s:s + 20000]
        retry(lambda: ws.update(part, rowcol_to_a1(s + 1, 1), value_input_option="RAW"), f"tulis {nama}")


def baca_status(act):
    try:
        rows = retry(lambda: act.worksheet("TRK_STATUS").get("A1:D200"), "baca TRK_STATUS")
    except gspread.WorksheetNotFound:
        return {}, {}
    brand, tab = {}, {}
    for r in rows:
        r = list(r) + [""] * 4
        if r[0] == "brand":
            brand[r[1]] = (r[2], r[3])
        elif r[0] == "tab":
            tab[r[1]] = (int(r[2] or 0), r[3])
    return brand, tab


def pc_terpetakan(trk):
    """SKU_MAP tracker: kode PC -> (brand, nama sample)."""
    out = {}
    for r in retry(lambda: trk.worksheet("SKU_MAP").get("A2:C"), "baca SKU_MAP"):
        r = [str(x).strip() for x in r] + [""] * 3
        if r[1]:
            out.setdefault(r[1], (r[0], r[2]))
    return out


def isi_nama_kosong(rows, sku):
    """Kode PC ada tapi nama produk / brand kosong (misal ada baris kosong di tengah sel RBP) -> diisi dari kode."""
    nama, brand = {}, {}
    for r in rows:
        if len(r) > 7 and str(r[6]).strip() and str(r[7]).strip():
            d = nama.setdefault(str(r[6]).strip(), {})
            d[r[7]] = d.get(r[7], 0) + 1
            if str(r[5]).strip():
                brand[str(r[6]).strip()] = r[5]
    n = 0
    for r in rows:
        if len(r) > 7 and str(r[6]).strip() and not str(r[7]).strip():
            pc = str(r[6]).strip()
            b0, n0 = (sku or {}).get(pc, ("", ""))
            nm = max(nama[pc], key=nama[pc].get) if pc in nama else n0
            if nm:
                r[7] = nm
                r[5] = r[5] or brand.get(pc) or b0
                n += 1
    return n


def kolom_geser(rows):
    """Kolom RBP geser (misal tim RBP nyisipin kolom) -> username jadi angka / kode PC bukan angka. Return alasan atau ''."""
    isi = [r for r in rows if len(r) > 6 and str(r[3]).strip()]
    if len(isi) < 20:
        return ""
    angka_user = sum(str(r[3]).strip().isdigit() for r in isi) / len(isi)
    pc_ok = sum(bool(re.match(r"\d{6,}", str(r[6]).strip())) for r in isi) / len(isi)
    if angka_user > 0.3 or pc_ok < 0.6:
        return f"kolom RBP kayaknya geser (username angka {angka_user:.0%}, kode PC wajar {pc_ok:.0%})"
    return ""


def baca_tracker(gc, act, brand, info):
    """Baca REKAP_BRAND + WK_UNQ + cek kesehatan. Return (trk, rekap, wk, masalah, teks_status)."""
    try:
        trk = retry(lambda: gc.open_by_key(info["id"]), f"buka tracker {brand}", n=3)
        rekap = rapikan(retry(lambda: trk.worksheet("REKAP_BRAND").get(
            "A1:W", value_render_option="UNFORMATTED_VALUE"), "baca REKAP_BRAND", n=3))
        wk = retry(lambda: trk.worksheet("WK_UNQ").get("A1:A", value_render_option="UNFORMATTED_VALUE"),
                   "baca WK_UNQ", n=3)
        wk = [[r[0] if r else ""] for r in wk]
    except Exception as e:  # noqa
        return None, None, None, f"tracker gagal dibaca ({str(e)[:120]})", "✗ gagal dibaca"
    e1, tot = ada_error(rekap), angka(rekap[1:5])
    try:  # baris tab yang tadinya ada angkanya tapi sekarang 0 -> tracker kemungkinan lagi ngitung ulang
        prev = act.worksheet(f"TRK_{brand}_REKAP").get("A1:P30", value_render_option="UNFORMATTED_VALUE")
        nol = [r[0] for i, r in enumerate(rekap[1:30], 1)
               if r and i < len(prev) and prev[i] and prev[i][0] == r[0]
               and angka([prev[i][:16]]) > 0 and angka([r[:16]]) == 0]
    except Exception:  # noqa
        nol = []
    if nol:
        return trk, rekap, wk, f"baris {nol} tiba-tiba 0 (lagi ngitung ulang?)", "✗ tracker lagi ngitung"
    if e1 or tot <= 0 or len(wk) < 2:
        return trk, rekap, wk, f"hasil aneh (error={e1}, total={tot}, WK_UNQ={len(wk)})", "✗ tracker error/0"
    return trk, rekap, wk, "", ""


def cek_turun(act, brand, rekap):
    """Total konten turun >10% dibanding angka terakhir -> kemungkinan data mentahnya lagi bermasalah, jangan ditimpa."""
    try:
        prev = retry(lambda: act.worksheet(f"TRK_{brand}_REKAP").get("A1:U24", value_render_option="UNFORMATTED_VALUE"), "baca rekap lama")
    except Exception:  # noqa
        return ""
    a, b = angka(prev), angka([r[:21] for r in rekap[:24]])
    log.info(f"  total angka rekap: sebelumnya {a:,.0f}, sekarang {b:,.0f}")
    if os.environ.get("IZIN_TURUN", "").lower() == "ya":
        return ""
    return f"total turun dari {a:,.0f} ke {b:,.0f}" if b < 0.9 * a else ""


def main():
    cfg = json.load(open(os.path.join(HERE, "tombol_map.json"), encoding="utf-8"))
    pilih = (os.environ.get("BRAND", "semua") or "semua").upper()
    gc = login()
    act = retry(lambda: gc.open_by_key(ACT), "buka activation")
    st_brand, st_tab = baca_status(act)
    now = dt.datetime.now(WIB).strftime("%d %b %H:%M")
    status, sku_baru, src = {}, {}, None
    prm = retry(lambda: act.worksheet("Ringkasan Seeding SOW").get("A3:Z3", value_render_option="UNFORMATTED_VALUE"), "baca parameter")
    cut = mesin_sv.baca_cutoff(prm[0] if prm else [])
    if cut:
        mesin_sv.BATAS_DES = cut
    log.info(f"Cutoff Des: {mesin_sv.BATAS_DES} ({'dari sheet' if cut else 'bawaan'})")
    for brand, info in cfg["tracker"].items():
        if pilih != "SEMUA" and brand != pilih:
            continue
        log.info(f"===== {brand}")
        hasil, trk = None, None
        if SUMBER == "MESIN":
            # hitungan dikerjain Python langsung dari data mentah (mesin_sv.py), nggak nunggu rumus tracker
            try:
                src = src or mesin_sv.Sumber(gc)
                hasil = mesin_sv.hitung(gc, brand, src)
                rekap, wk = hasil["rekap"], hasil["wk"]
                masalah = cek_turun(act, brand, rekap)
                teks_status = "✗ angka turun drastis"
            except Exception as e:  # noqa
                log.exception(f"  mesin gagal: {str(e)[:200]}")
                masalah, teks_status = "gagal hitung", "✗ gagal dihitung"
        else:
            # tracker yang lama nggak dibuka butuh +-15-20 menit buat ngitung ulang -> ditunggu dulu
            maks = int(os.environ.get("MAKS_TUNGGU_MENIT", "40"))
            mulai = time.time()
            while True:
                trk, rekap, wk, masalah, teks_status = baca_tracker(gc, act, brand, info)
                if not masalah:
                    break
                if time.time() - mulai > maks * 60:
                    break
                log.warning(f"  {brand}: {masalah} -> tunggu 2 menit, coba lagi")
                time.sleep(120)
        if masalah:
            log.error(f"  {brand}: {masalah} -> dilewati, angka lama dipakai")
            status[brand] = teks_status
            continue
        tulis_tab_bantu(act, f"TRK_{brand}_REKAP", rekap)
        tulis_tab_bantu(act, f"TRK_{brand}_WKUNQ", wk)
        log.info(f"  REKAP_BRAND {len(rekap)} baris, WK_UNQ {len(wk) - 1:,} kunci -> ditulis")

        try:
            punya = hasil["sku"] if hasil else pc_terpetakan(trk)
        except Exception:  # noqa
            punya = None
        lewat = []
        for tab in info["tabs"]:
            nama, start = tab["tab_activation"], tab["baris_mulai"]
            try:
                ws = retry(lambda: act.worksheet(nama), f"buka tab {nama}")
                if nama in st_tab:
                    lama, hash_lama = st_tab[nama]
                else:
                    lama = len([x for x in retry(lambda: ws.col_values(4), "baca kolom D")[start - 1:] if str(x).strip()])
                    hash_lama = ""
                data = []
                if hasil:
                    for anchor, c1, c2 in tab["kolom"]:
                        data.append((anchor, c1, c2, mesin_sv.kolom(hasil["tab"][tab["tab_tracker"]], c1, c2)))
                else:
                    ws_trk = trk.worksheet(tab["tab_tracker"])
                    for anchor, c1, c2 in tab["kolom"]:
                        v = retry(lambda: ws_trk.get(f"{c1}2:{c2}", value_render_option="UNFORMATTED_VALUE",
                                                     date_time_render_option="SERIAL_NUMBER"), f"baca {tab['tab_tracker']} {c1}:{c2}")
                        data.append((anchor, c1, c2, rapikan(v)))
                k = isi_nama_kosong(data[0][3], punya)
                if k:
                    log.info(f"  {nama}: {k:,} baris nama produknya kosong di RBP -> diisi dari kode PC")
                baru = len([r for r in data[0][3] if len(r) > 3 and str(r[3]).strip()])
                err = ada_error(data[0][3])
                if baru == 0 or baru < 0.9 * lama or err > max(5, 0.05 * baru):
                    log.error(f"  {nama}: aneh (baris baru {baru} vs lama {lama}, error {err}) -> tab ini dilewati")
                    lewat.append(nama.split(" CONTENT")[0])
                    continue
                geser = kolom_geser(data[0][3])
                if geser:
                    log.error(f"  {nama}: {geser} -> tab ini dilewati")
                    lewat.append(nama.split(" CONTENT")[0])
                    continue
                for r in data[0][3] if punya else []:
                    if len(r) > 7 and str(r[6]).strip() and str(r[6]).strip() not in punya:
                        k = (brand, str(r[6]).strip(), str(r[7]).strip())
                        sku_baru[k] = sku_baru.get(k, 0) + 1
                maks = max(len(v) for *_, v in data)
                h = hashlib.md5(json.dumps([v for *_, v in data], default=str).encode()).hexdigest()
                if h == hash_lama:
                    log.info(f"  {nama}: datanya sama kayak update terakhir ({maks:,} baris) -> nggak ditulis ulang")
                    continue
                for anchor, c1, c2, v in data:
                    r0, c0 = a1_to_rowcol(anchor)
                    w = a1_to_rowcol(f"{c2}1")[1] - a1_to_rowcol(f"{c1}1")[1] + 1
                    v = [(list(r) + [""] * w)[:w] for r in v]
                    isi = v + [[""] * w for _ in range(max(0, lama + 50 - len(v)))]  # bersihin sisa baris lama
                    for s in range(0, len(isi), 10000):
                        part = isi[s:s + 10000]
                        retry(lambda: ws.update(part, rowcol_to_a1(r0 + s, c0), value_input_option="RAW"),
                              f"tulis {nama} {anchor}")
                log.info(f"  {nama}: {maks:,} baris (sebelumnya {lama:,}) -> ditulis")
                st_tab[nama] = (baru, h)
            except Exception as e:  # noqa
                log.error(f"  {nama}: gagal ({str(e)[:150]}) -> dilewati")
                lewat.append(nama.split(" CONTENT")[0])
        status[brand] = "✓" if not lewat else "✓ (kecuali " + ", ".join(lewat) + ")"

    for b, s_ in status.items():
        if s_.startswith("✓"):
            st_brand[b] = (s_, now)
        else:
            lama_s = st_brand.get(b, ("", "?"))
            st_brand[b] = (f"✗ masih data {lama_s[1]}", lama_s[1])
    rows = [["brand", b, v[0], v[1]] for b, v in st_brand.items()] + [["tab", t, v[0], v[1]] for t, v in st_tab.items()]
    tulis_tab_bantu(act, "TRK_STATUS", rows)
    teks = "Update: " + " · ".join(f"{b.title()} {v[0]}" + (f" {v[1]}" if v[0].startswith("✓") else "")
                                    for b, v in st_brand.items())
    retry(lambda: act.worksheet("RECAP WEEK & TIER").update([[teks]], "J1", value_input_option="RAW"), "tulis status")
    retry(lambda: act.worksheet("Ringkasan Seeding SOW").update([[teks]], "A2", value_input_option="RAW"), "tulis status")
    log.info(teks)
    baris = [f"- {b} | {pc} | {nm} | {n:,} sample" for (b, pc, nm), n in sorted(sku_baru.items(), key=lambda x: -x[1])]
    pesan = ("SKU sample yang BELUM ada di SKU_MAP (kontennya bakal 0 sampai ditambahin):\n" + "\n".join(baris)
             if baris else "Semua SKU sample sudah ada di SKU_MAP.")
    log.info(pesan)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(f"{teks}\n\n{pesan}\n")
    if status and all(s.startswith("✗") for s in status.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
