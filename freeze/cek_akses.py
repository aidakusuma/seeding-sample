"""Cek akses akun sistem ke file Q1 2027 (cuma baca, nggak nulis apa pun)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tombol_update import login, log
gc = login()
c = getattr(gc, "auth", None) or getattr(gc.http_client, "auth", None)
em = getattr(c, "service_account_email", "?")
log.info("AKUN: " + em.replace("@", " [at] "))
for nm, i in (("TEMPLATE Q1", "1ikLCebYzDM-PgkpOKb1Mcdi4n09qPKG3WJBaWSUPzuE"), ("RBP Q1", "1ztDxIFNgdZXYT2jfgt2Vb0BGUH5NBvjpDEE-FuBo70I")):
    try:
        b = gc.open_by_key(i)
        log.info(f"{nm}: OK '{b.title}' tab: " + " | ".join(f"{w.title}({w.id},{w.row_count}x{w.col_count})" for w in b.worksheets()))
    except Exception as e:  # noqa
        log.info(f"{nm}: GAGAL {type(e).__name__} {str(e)[:200]}")
