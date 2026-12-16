"""Sekali jalan: tempel nilai terakhir (snapshot 15 Des malam) ke file activation, biar angka nggak kosong.
Rumus asli disimpan di backup/rumus_activation_2026-12-16.json dan tab tersembunyi BACKUP RUMUS ..."""
import json, os, sys
import gspread
from google.oauth2.service_account import Credentials
SID = "1UYOjJGkU6T5_wEh4A7q55gjpGKiN9Zl5X8JvhURRaRE"
creds = Credentials.from_service_account_info(json.loads(os.environ["GOOGLE_CREDENTIALS"]),
        scopes=["https://www.googleapis.com/auth/spreadsheets"])
sh = gspread.authorize(creds).open_by_key(SID)
reqs = json.load(open(sys.argv[1]))
res = sh.batch_update({"requests": reqs})
print("OK", len(res.get("replies", [])), "request")
