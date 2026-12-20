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
import json
import logging
import os
import sys
import time
from zoneinfo import ZoneInfo

import gspread
from google.oauth2.service_account import Credentials
from gspread.utils import rowcol_to_a1, a1_to_rowcol

HERE = os.path.dirname(os.path.abspath(__file__))
ACT = "1UYOjJGkU6T5_wEh4A7q55gjpGKiN9Zl5X8JvhURRaRE"
WIB = ZoneInfo("Asia/Jakarta")
ERR = ("#REF!", "#N/A", "#VALUE!", "#ERROR!", "#DIV/0!", "#NAME?", "#NUM!", "#NULL!", "Loading...")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                    handlers=[logging.StreamHandler(sys.stdout),
                              logging.FileHandler(os.path.join(HERE, "log_tombol.txt"), encoding="utf-8")])
log = logging.getLogger("tombol")


def retry(fn, apa, n=6):
    for i in range(n):
        try:
            return fn()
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
        ws = book.worksheet(nama)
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


def main():
    cfg = json.load(open(os.path.join(HERE, "tombol_map.json"), encoding="utf-8"))
    gc = login()
    act = retry(lambda: gc.open_by_key(ACT), "buka activation")
    status = {}
    for brand, info in cfg["tracker"].items():
        log.info(f"===== {brand}")
        try:
            trk = retry(lambda: gc.open_by_key(info["id"]), f"buka tracker {brand}")
            rekap = rapikan(retry(lambda: trk.worksheet("REKAP_BRAND").get(
                "A1:W", value_render_option="UNFORMATTED_VALUE"), "baca REKAP_BRAND"))
            wk = retry(lambda: trk.worksheet("WK_UNQ").get("A1:A", value_render_option="UNFORMATTED_VALUE"),
                       "baca WK_UNQ")
            wk = [[r[0] if r else ""] for r in wk]
        except Exception as e:  # noqa
            log.error(f"  {brand}: tracker gagal dibaca ({str(e)[:150]}) -> dilewati, angka lama dipakai")
            status[brand] = "✗ gagal dibaca"
            continue
        e1, tot = ada_error(rekap), angka(rekap[1:5])
        if e1 or tot <= 0 or len(wk) < 2:
            log.error(f"  {brand}: hasil tracker aneh (error={e1}, total baris 2-4={tot}, WK_UNQ={len(wk)}) -> dilewati")
            status[brand] = "✗ tracker error/0"
            continue
        tulis_tab_bantu(act, f"TRK_{brand}_REKAP", rekap)
        tulis_tab_bantu(act, f"TRK_{brand}_WKUNQ", wk)
        log.info(f"  REKAP_BRAND {len(rekap)} baris, WK_UNQ {len(wk) - 1:,} kunci -> ditulis")

        lewat = []
        for tab in info["tabs"]:
            nama, start = tab["tab_activation"], tab["baris_mulai"]
            try:
                ws = act.worksheet(nama)
                lama = len([x for x in retry(lambda: ws.col_values(4), "baca kolom D")[start - 1:] if str(x).strip()])
                src = trk.worksheet(tab["tab_tracker"])
                data = []
                for anchor, c1, c2 in tab["kolom"]:
                    v = retry(lambda: src.get(f"{c1}2:{c2}", value_render_option="UNFORMATTED_VALUE",
                                              date_time_render_option="SERIAL_NUMBER"), f"baca {tab['tab_tracker']} {c1}:{c2}")
                    data.append((anchor, c1, c2, rapikan(v)))
                baru = len([r for r in data[0][3] if len(r) > 3 and str(r[3]).strip()])
                err = ada_error(data[0][3])
                if baru == 0 or baru < 0.9 * lama or err > max(5, 0.05 * baru):
                    log.error(f"  {nama}: aneh (baris baru {baru} vs lama {lama}, error {err}) -> tab ini dilewati")
                    lewat.append(nama.split(" CONTENT")[0])
                    continue
                maks = max(len(v) for *_, v in data)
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
            except Exception as e:  # noqa
                log.error(f"  {nama}: gagal ({str(e)[:150]}) -> dilewati")
                lewat.append(nama.split(" CONTENT")[0])
        status[brand] = "✓" if not lewat else "✓ (kecuali " + ", ".join(lewat) + ")"

    now = dt.datetime.now(WIB).strftime("%d %b %Y %H:%M WIB")
    teks = f"Update terakhir: {now} — " + " · ".join(f"{b.title()} {s}" for b, s in status.items())
    if any(s.startswith("✗") for s in status.values()):
        teks += "  (yang ✗ masih pakai angka update sebelumnya)"
    retry(lambda: act.worksheet("RECAP WEEK & TIER").update([[teks]], "J1", value_input_option="RAW"), "tulis status")
    retry(lambda: act.worksheet("Ringkasan Seeding SOW").update([[teks]], "A2", value_input_option="RAW"), "tulis status")
    log.info(teks)
    if all(s.startswith("✗") for s in status.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
