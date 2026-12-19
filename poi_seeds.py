"""POI -> career page pipeline for Spane.
1. Query OSM Overpass for every POI in Lesotho with a website tag.
2. Probe each website for career pages (common paths + homepage links).
3. Return a list of career-page URLs found.
"""
import os, re, time, json, sqlite3, requests
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

DB = os.environ.get("DB_PATH", "labour.db")
OVERPASS = os.environ.get("OVERPASS_URL", "https://overpass-api.de/api/interpreter")
BBOX = os.environ.get("OSM_BBOX", "-30.7,27.0,-28.5,29.5")  # south,west,north,east
UA = "SpaneBot/1.0 (Lesotho vacancy aggregator)"
CAREER_PATHS = ["/careers", "/career", "/jobs", "/job", "/vacancies", "/vacancy",
                "/about/careers", "/about/jobs", "/work-with-us", "/join-us",
                "/recruitment", "/opportunities", "/employment"]
CAREER_WORDS = re.compile(r"(career|job|vacanc|recruit|employ|opportunit|work[- ]with[- ]us)", re.I)

def _overpass_query():
    # OSM tags that denote employers / businesses with a website
    return f"""[out:json][timeout:90];
(
  nwr["website"]["name"]({BBOX});
  nwr["contact:website"]["name"]({BBOX});
  nwr["name"]["office"]({BBOX});
  nwr["name"]["shop"]({BBOX});
  nwr["name"]["amenity"~"restaurant|cafe|hotel|bank|pharmacy|fuel|school|hospital|college"]({BBOX});
  nwr["name"]["tourism"]({BBOX});
);
out center tags;"""

def fetch_pois():
    try:
        r = requests.post(OVERPASS, data={"data": _overpass_query()},
                          timeout=120, headers={"User-Agent": UA})
        r.raise_for_status()
        return r.json().get("elements", [])
    except Exception as e:
        print(f"  [poi] overpass failed: {e}")
        return []

def pois_to_employers(elements):
    """Yield dicts: name, website, phone, email, category, lat, lng, osm_id."""
    out, seen = [], set()
    for el in elements:
        t = el.get("tags") or {}
        name = (t.get("name") or "").strip()
        if not name: continue
        web = (t.get("website") or t.get("contact:website") or "").strip()
        if web and not web.startswith(("http://", "https://")):
            web = "http://" + web
        phone = (t.get("phone") or t.get("contact:phone") or "").strip()
        email = (t.get("email") or t.get("contact:email") or "").strip()
        cat = (t.get("shop") or t.get("amenity") or t.get("office") or
               t.get("tourism") or t.get("craft") or "other")
        lat = el.get("lat") or (el.get("center") or {}).get("lat")
        lng = el.get("lon") or (el.get("center") or {}).get("lon")
        key = (name.lower(), (web or phone or "").lower())
        if key in seen: continue
        seen.add(key)
        out.append(dict(
            name=name[:200], website=web[:300], phone=phone[:40], email=email[:120],
            category=str(cat)[:80], lat=lat, lng=lng,
            osm_id=f"{el.get('type')}/{el.get('id')}"))
    return out

def _probe(url, timeout=10):
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=timeout, allow_redirects=True)
        return r.text if r.ok and "text/html" in (r.headers.get("Content-Type") or "") else None
    except requests.RequestException:
        return None

def find_career_pages(website):
    """Given a website, return up to 3 candidate career-page URLs."""
    if not website: return []
    base = website.rstrip("/")
    host = urlparse(base).netloc
    found = []

    # 1) Try known paths directly
    for path in CAREER_PATHS:
        u = base + path
        body = _probe(u)
        if body is None: continue
        if CAREER_WORDS.search(body[:4000]) or "job" in body.lower()[:2000]:
            found.append(u)
            if len(found) >= 3: return found

    # 2) Fall back to homepage scan for career-like links
    home = _probe(base)
    if home:
        soup = BeautifulSoup(home, "html.parser")
        for a in soup.find_all("a", href=True):
            txt = (a.get_text(" ", strip=True) or "")
            href = a["href"]
            if not CAREER_WORDS.search(txt + " " + href): continue
            full = urljoin(base, href)
            if urlparse(full).netloc != host: continue
            if full not in found:
                found.append(full)
            if len(found) >= 3: break
    return found

def save_employer(con, e):
    """Upsert into poi_employers. Returns employer_id."""
    row = con.execute("SELECT id FROM poi_employers WHERE osm_id=?", (e["osm_id"],)).fetchone()
    if row:
        con.execute("UPDATE poi_employers SET name=?,website=?,phone=?,email=?,category=?,"
                    "lat=?,lng=?,last_seen=datetime('now') WHERE id=?",
                    (e["name"], e["website"], e["phone"], e["email"], e["category"],
                     e["lat"], e["lng"], row["id"]))
        return row["id"]
    cur = con.execute(
        "INSERT INTO poi_employers(osm_id,name,website,phone,email,category,lat,lng) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (e["osm_id"], e["name"], e["website"], e["phone"], e["email"],
         e["category"], e["lat"], e["lng"]))
    return cur.lastrowid

def save_career_url(con, employer_id, url):
    try:
        con.execute("INSERT OR IGNORE INTO poi_career_urls(employer_id,url) VALUES(?,?)",
                    (employer_id, url))
        return True
    except sqlite3.Error:
        return False

def ensure_schema(con):
    con.executescript("""
    CREATE TABLE IF NOT EXISTS poi_employers(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      osm_id TEXT UNIQUE, name TEXT, website TEXT, phone TEXT, email TEXT,
      category TEXT, lat REAL, lng REAL,
      last_seen TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS poi_career_urls(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      employer_id INTEGER, url TEXT UNIQUE,
      discovered_at TEXT DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY(employer_id) REFERENCES poi_employers(id));
    CREATE INDEX IF NOT EXISTS idx_poi_career ON poi_career_urls(employer_id);
    """)
    con.commit()

def run(append_to_sources=True, max_employers=None):
    """Full pipeline: fetch POIs -> discover career pages -> append to sources.txt.
       Returns (employers_count, career_urls_count)."""
    con = sqlite3.connect(DB, timeout=30); con.row_factory = sqlite3.Row
    ensure_schema(con)

    print("  [poi] fetching OSM POIs with websites ...")
    elements = fetch_pois()
    employers = pois_to_employers(elements)
    print(f"  [poi] {len(employers)} unique employers with websites")

    if max_employers:
        employers = employers[:max_employers]

    career_urls = []
    for i, e in enumerate(employers, 1):
        eid = save_employer(con, e)
        if e["website"]:
            pages = find_career_pages(e["website"])
            for p in pages:
                if save_career_url(con, eid, p):
                    career_urls.append(p)
        if i % 25 == 0:
            con.commit()
            print(f"  [poi] processed {i}/{len(employers)} employers, "
                  f"{len(career_urls)} career URLs found")
    con.commit()

    # Append to sources.txt (deduplicated)
    if append_to_sources and career_urls:
        existing = set()
        if os.path.exists("sources.txt"):
            existing = {l.strip() for l in open("sources.txt", encoding="utf-8") if l.strip()}
        new_urls = [u for u in career_urls if u not in existing]
        if new_urls:
            with open("sources.txt", "a", encoding="utf-8") as f:
                if existing and not any(l.startswith("# POI") for l in existing):
                    f.write("\n# POI-discovered career pages\n")
                for u in new_urls:
                    f.write(u + "\n")
            print(f"  [poi] appended {len(new_urls)} new URLs to sources.txt")

    con.close()
    return len(employers), len(career_urls)

if __name__ == "__main__":
    n_emp, n_url = run()
    print(f"Done. {n_emp} employers, {n_url} career URLs found.")
