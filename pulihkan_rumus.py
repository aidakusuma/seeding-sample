"""SEKALI JALAN: balikin rumus di file activation (yang dikunci jadi nilai tgl 16 Des) + ganti IMPORTRANGE ke tab bantu TRK_*.
Jalankan SETELAH tombol_update.py sukses (tab TRK_* harus sudah ada).
- RECAP_SRC / RECAP_UNQ / RECAP_WKUNQ: IMPORTRANGE(tracker) -> TRK_<BRAND>_REKAP / TRK_<BRAND>_WKUNQ (lokal, nggak bisa #REF).
- RECAP WEEK & TIER baris 61+ (Video SV, unique, tier, LS): rumus dari tab 'BACKUP RUMUS RECAP WEEK & TIER' (geser +59 baris).
- Ringkasan Seeding SOW: rumus dari tab 'BACKUP RUMUS Ringkasan Seeding SOW'.
- D2:S11 tab Vaseline/UHBS: rumus dari backup/rumus_activation_2026-12-16.json.
"""
import json
import os
import re

from gspread.utils import rowcol_to_a1

from tombol_update import ACT, HERE, login, log, retry

GESER = 59  # 59 baris disisipin di atas (blok ALL) tgl 16 Des
TRK = {"1sM3dRB-B2XMH2jk-unyS20miaIBA0HQpBnif46ugOWc": "VASELINE", "16plUFwC0dnZBXS8VybkoDRZKIX8xWeUjHVSfsleUe2o": "PONDS",
       "1WNow7vFsqI7BxfFMDA0TRnb94a07fQIIfcAAcbe2rdE": "GAL", "1DOqr7RPZt2-Y35JdSIcbh6OqshVw7c4GDwVVfnHYavs": "UHBS"}
REF = re.compile(r"(?<![A-Za-z0-9_!$.:'\"])(\$?)([A-Z]{1,3})(\$?)(\d+)(?::(\$?)([A-Z]{1,3})(\$?)(\d+))?(?![A-Za-z0-9_(!])")


def geser_ref(f, n):
    """Geser referensi sel DI SHEET YANG SAMA (tanpa nama sheet, baris tidak absolut) sebanyak n baris."""
    def sub(m):
        a = f"{m.group(1)}{m.group(2)}{m.group(3)}{int(m.group(4)) + (0 if m.group(3) else n)}"
        if m.group(6):
            a += f":{m.group(5)}{m.group(6)}{m.group(7)}{int(m.group(8)) + (0 if m.group(7) else n)}"
        return a
    parts = re.split(r'("[^"]*")', f)  # jangan sentuh teks dalam tanda kutip
    return "".join(p if p.startswith('"') else REF.sub(sub, p) for p in parts)


def main():
    gc = login()
    act = retry(lambda: gc.open_by_key(ACT), "buka activation")
    ids = {ws.title: ws.id for ws in act.worksheets()}
    for b in TRK.values():
        assert f"TRK_{b}_REKAP" in ids and f"TRK_{b}_WKUNQ" in ids, f"tab TRK_{b}_* belum ada, jalankan tombol_update dulu"

    # 1) IMPORTRANGE -> tab bantu lokal
    req = []
    for sid, b in TRK.items():
        for tab in ("RECAP_SRC", "RECAP_UNQ", "RECAP_WKUNQ"):
            for src, dst in (("REKAP_BRAND", "REKAP"), ("WK_UNQ", "WKUNQ")):
                req.append({"findReplace": {"find": rf'IMPORTRANGE\("{sid}","{src}!([^"]+)"\)',
                                            "replacement": f"TRK_{b}_{dst}!$1", "searchByRegex": True,
                                            "includeFormulas": True, "sheetId": ids[tab]}})
    res = retry(lambda: act.batch_update({"requests": req}), "ganti IMPORTRANGE")
    log.info(f"IMPORTRANGE diganti: {sum(r.get('findReplace', {}).get('occurrencesChanged', 0) for r in res['replies'])}")

    # 2) RECAP WEEK & TIER
    rw = act.worksheet("RECAP WEEK & TIER")
    bk = retry(lambda: act.worksheet("BACKUP RUMUS RECAP WEEK & TIER").get("A2:AI80", value_render_option="FORMULA"),
               "baca backup RW")
    W = 35
    grid = []
    for r in bk + [[]] * (79 - len(bk)):
        row = []
        for x in (list(r) + [""] * W)[:W]:
            row.append(geser_ref(x, GESER) if isinstance(x, str) and x.startswith("=") else x)
        grid.append(row)
    retry(lambda: rw.batch_clear(["A61:AI200"]), "kosongin RW 61-200")
    retry(lambda: rw.update(grid, "A61", value_input_option="USER_ENTERED"), "tulis rumus RW")
    # kolom "Total Video + LS" + judul baru (tambahan 16 Des)
    tambahan = [("R62", "Q", 63, 78, 137), ("M81", "L", 82, 97, 156), ("H100", "G", 101, 116, 175)]
    for head, c, r1, r2, ls in tambahan:
        colh = re.match(r"[A-Z]+", head).group(0)
        vals = [["Total Video + LS"]] + [[f"={c}{r}+{c}{r + ls - r1}"] for r in range(r1, r2 + 1)]
        retry(lambda: rw.update(vals, f"{head}:{colh}{r2}", value_input_option="USER_ENTERED"), "tulis Total Video+LS")
    retry(lambda: act.batch_update({"requests": [{"findReplace": {
        "find": "JUMLAH KONTEN PER WEEK", "replacement": "VIDEO (SV) PER WEEK", "sheetId": rw.id}}]}), "ganti judul")
    log.info("RECAP WEEK & TIER: rumus dibalikin")

    # 3) Ringkasan: copy dari tab backup (posisi sama persis)
    retry(lambda: act.batch_update({"requests": [{"copyPaste": {
        "source": {"sheetId": ids["BACKUP RUMUS Ringkasan Seeding SOW"], "startRowIndex": 2, "endRowIndex": 65,
                   "startColumnIndex": 0, "endColumnIndex": 22},
        "destination": {"sheetId": ids["Ringkasan Seeding SOW"], "startRowIndex": 2, "endRowIndex": 65,
                        "startColumnIndex": 0, "endColumnIndex": 22},
        "pasteType": "PASTE_NORMAL"}}]}), "balikin Ringkasan")
    log.info("Ringkasan: rumus dibalikin")

    # 4) D2:S11 tab Vaseline / UHBS
    bj = json.load(open(os.path.join(HERE, "backup", "rumus_activation_2026-12-16.json"), encoding="utf-8"))
    per_tab = {}
    for tab, r, c, f in bj:
        if tab.endswith("CONTENT SAMPLING"):
            per_tab.setdefault(tab, []).append({"range": rowcol_to_a1(r + 1, c + 1), "values": [[f]]})
    for tab, data in per_tab.items():
        retry(lambda: act.worksheet(tab).batch_update(data, value_input_option="USER_ENTERED"), f"rumus {tab}")
        log.info(f"{tab}: {len(data)} rumus dibalikin")
    log.info("SELESAI pulihkan rumus")


if __name__ == "__main__":
    main()
