"""Tempel data baris Vaseline dari tracker ke tab brand di file activation (ganti IMPORTRANGE yang error 'internal error').
Rumus IMPORTRANGE yang diganti disimpan di freeze/backup_importrange_vaseline.json (artifact) + dicetak di log."""
import json, os, re, time
import gspread
from gspread.utils import rowcol_to_a1, a1_range_to_grid_range
from google.oauth2.service_account import Credentials
ACT = "1UYOjJGkU6T5_wEh4A7q55gjpGKiN9Zl5X8JvhURRaRE"; TRK = "1sM3dRB-B2XMH2jk-unyS20miaIBA0HQpBnif46ugOWc"
TABS = {"VASELINE TOP CREATOR CONTENT SAMPLING": 16, "VASELINE MID CREATOR CONTENT SAMPLING": 16,
        "VASELINE NEW CREATOR CONTENT SAMPLING": 14, "VASELINE MEGAMCN CONTENT SAMPLING": 14}
gc = gspread.authorize(Credentials.from_service_account_info(json.loads(os.environ["GOOGLE_CREDENTIALS"]),
        scopes=["https://www.googleapis.com/auth/spreadsheets"]))
def retry(f, *a, **k):
    for i in range(8):
        try: return f(*a, **k)
        except Exception as e:
            print("  retry", i, str(e)[:120]); time.sleep(15 * (i + 1))
    raise RuntimeError("gagal")
act = retry(gc.open_by_key, ACT); trk = retry(gc.open_by_key, TRK)
backup = {}
for tab, row in TABS.items():
    ws = act.worksheet(tab)
    rowf = retry(ws.get, f"A{row}:AZ{row}", value_render_option="FORMULA")[0]
    for ci, f in enumerate(rowf):
        if not (isinstance(f, str) and f.startswith("=IMPORTRANGE(")): continue
        m = re.search(r'IMPORTRANGE\("[^"]*",\s*"([^"!]+)!([A-Za-z]+)2:([A-Za-z]+)"\)', f)
        src_tab, c1, c2 = m.group(1), m.group(2).upper(), m.group(3).upper()
        cell = rowcol_to_a1(row, ci + 1)
        backup[f"{tab}!{cell}"] = f
        vals = retry(trk.worksheet(src_tab).get, f"{c1}2:{c2}", value_render_option="UNFORMATTED_VALUE",
                     date_time_render_option="SERIAL_NUMBER")
        while vals and not any(str(x).strip() for x in vals[-1]): vals.pop()
        width = max((len(r) for r in vals), default=1)
        vals = [r + [""] * (width - len(r)) for r in vals]
        print(tab, cell, src_tab, f"{c1}:{c2}", len(vals), "baris")
        for s in range(0, max(len(vals), 1), 4000):
            part = vals[s:s + 4000] or [[""]]
            retry(ws.update, part, rowcol_to_a1(row + s, ci + 1), value_input_option="RAW")
json.dump(backup, open("freeze/backup_importrange_vaseline.json", "w"), indent=1)
print(json.dumps(backup, indent=1))
print("SELESAI")
