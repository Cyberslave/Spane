"""National Population Register connector. Set NPR_API_URL (+ NPR_API_KEY) when the Ministry gives you access.
The app calls lookup() ONLY for the logged-in citizen's own ID number. Adjust the field mapping below to the real API."""
import os, requests

def lookup(national_id):
    url, key = os.environ.get("NPR_API_URL"), os.environ.get("NPR_API_KEY", "")
    if not url: return None                       # not connected yet
    try:
        r = requests.get(url, params={"id": national_id}, headers={"Authorization": "Bearer " + key}, timeout=10)
        d = r.json() if r.status_code == 200 else None
    except (requests.RequestException, ValueError): return None
    if not d: return None
    return {k: str(d.get(k) or "") for k in ("name", "surname", "dob", "district", "town", "street", "house_no", "phone", "email")}
