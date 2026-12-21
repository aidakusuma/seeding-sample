"""Pecah rumus utama 'UHBS NEW CREATOR'!AE2 di tracker UHBS jadi 2 tab bantu (UHBS NEW P1/P2) biar nggak kena batas hitung Google.
Rumus asli disimpan di backup/uhbs_new_creator_AE2_asli_2026-12-21.txt."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tombol_update import login, retry, log
UHBS = "1DOqr7RPZt2-Y35JdSIcbh6OqshVw7c4GDwVVfnHYavs"
H = os.path.dirname(os.path.abspath(__file__))
book = retry(lambda: login().open_by_key(UHBS), "buka tracker UHBS", n=10)
ada = [w.title for w in book.worksheets()]
parts = json.load(open(os.path.join(H, "uhbs_parts.json"), encoding="utf-8"))
if "UHBS NEW P1" not in ada:
    retry(lambda: book.batch_update({"requests": parts}), "bikin tab P1/P2", n=10)
    log.info("tab UHBS NEW P1/P2 dibuat")
time.sleep(30)
main = json.load(open(os.path.join(H, "uhbs_main.json"), encoding="utf-8"))
retry(lambda: book.batch_update({"requests": main}), "ganti AE2", n=10)
log.info("AE2 UHBS NEW CREATOR diganti -> gabungan P1+P2. SELESAI")
