import time
import httpx

t = time.time()
try:
    r = httpx.post("https://login.microsoftonline.com/consumers/oauth2/v2.0/token",
                   data={"client_id": "x", "grant_type": "refresh_token"}, timeout=30)
    print(r.status_code, round(time.time() - t, 1), "s")
except Exception as e:
    print(type(e).__name__, e, round(time.time() - t, 1), "s")
