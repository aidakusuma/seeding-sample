"""DARURAT: balikin file activation ke kondisi sebelum pulihkan_rumus.py (angka dikunci per 21 Des pagi).
Isi: RECAP WEEK & TIER A1:AI200, Ringkasan A1:V65, D2:S11 tab Vaseline/UHBS."""
import json
import os

from tombol_update import ACT, HERE, login, log, retry

snap = json.load(open(os.path.join(HERE, "backup", "nilai_sebelum_pulihkan_2026-12-21.json"), encoding="utf-8"))
act = retry(lambda: login().open_by_key(ACT), "buka activation")
ids = {ws.title: ws.id for ws in act.worksheets()}
req = []
for b in snap:
    sid = ids[b["tab"]]
    n_r, n_c = len(b["rows"]), max((len(r) for r in b["rows"]), default=1)
    n_clear = 200 if b["tab"] == "RECAP WEEK & TIER" else n_r
    rng = {"sheetId": sid, "startRowIndex": b["row"], "endRowIndex": b["row"] + n_clear,
           "startColumnIndex": b["col"], "endColumnIndex": b["col"] + n_c}
    req.append({"updateCells": {"range": rng, "fields": "userEnteredValue"}})  # kosongin dulu
    req.append({"updateCells": {"start": {"sheetId": sid, "rowIndex": b["row"], "columnIndex": b["col"]},
                                "rows": [{"values": [{"userEnteredValue": c} if c else {} for c in r]} for r in b["rows"]],
                                "fields": "userEnteredValue"}})
retry(lambda: act.batch_update({"requests": req}), "balikin nilai")
log.info("SELESAI: nilai dibalikin ke kondisi 21 Des pagi")
