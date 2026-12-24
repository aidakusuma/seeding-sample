"""Sekali jalan: tambah 3 SKU UHBS baru ke SKU_MAP tracker UHBS + tambah baris tab UHBS NEW CREATOR (hampir penuh)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tombol_update import login, retry, log
gc = login()
b = retry(lambda: gc.open_by_key("1DOqr7RPZt2-Y35JdSIcbh6OqshVw7c4GDwVVfnHYavs"), "buka UHBS", n=12)
ws = retry(lambda: b.worksheet("SKU_MAP"), "tab SKU_MAP", n=12)
isi = retry(lambda: ws.get("A1:E100"), "baca SKU_MAP", n=12)
punya = {r[1] for r in isi if len(r) > 1}
baru = [["SUNSILK", "64959134", "SUNSILK SUPER SERUM GLOSSY BLACK 12X45ML", "SUPER SERUM.*GLOSSY|GLOSSY.*SUPER SERUM", "45 ?ML"],
        ["SUNSILK", "65280469", "SUNSILK MULTI VIT SILKY VLM W2 6X4X50ML", "SILKY MULTI ?VITAMIN|PERFUME (SILKY|VOLUME)|PERFUME.*VOLUME", "(^|[^0-9])50 ?ML"],
        ["CLEAR", "64880609", "CLEAR SHP CSC PRWTN KOMPLIT NEW 36X160ML", "PERAWATAN KOMPLIT|COMPLETE SOFT CARE|COMPLETE CARE|SOFT CARE", "160 ?ML"]]
baru = [r for r in baru if r[1] not in punya]
n = len(isi)
if baru:
    retry(lambda: ws.update(baru, f"A{n+1}", value_input_option="RAW"), "tulis SKU", n=12)
log.info(f"SKU ditambah: {len(baru)} mulai baris {n+1}")
w = retry(lambda: b.worksheet("UHBS NEW CREATOR"), "tab NEW", n=12)
if w.row_count < 40000:
    retry(lambda: b.batch_update({"requests": [{"appendDimension": {"sheetId": w.id, "dimension": "ROWS", "length": 40000 - w.row_count}}]}), "tambah baris", n=12)
    log.info("baris UHBS NEW CREATOR -> 40.000")
