"""patch_overture_poi_pipeline.py
Adds Overture Maps POI -> career page -> crawler pipeline.
Creates:
  - overture_poi_seeds.py    (Overture Places query + career page discovery)
  - run_overture_poi.py      (end-to-end runner)
Patches:
  - app.py                   (admin button + POI stats)
Run once:  python patch_overture_poi_pipeline.py
"""
import os, sys, shutil
from datetime import datetime

SUFFIX = f".bak-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
MARKER = "# OVERTURE_POI_PIPELINE_PATCHED"

# ---------------- new file: overture_poi_seeds.py ----------------
OVERTURE_SEEDS = r'''"""Overture Maps POI -> career page pipeline for Spane.
Queries Overture's open Places dataset for Lesotho businesses with websites,
probes for career pages, and returns discovered URLs.
Uses DuckDB to query Overture's public S3 parquet files directly.
"""
import os, re, time, json, sqlite3, subprocess, sys
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup

DB = os.environ.get("DB_PATH", "labour.db")
UA = "SpaneBot/1.0 (Lesotho vacancy aggregator)"
# Lesotho bounding box: west, south, east, north
BBOX = "27.0,-30.7,29.5,-28.5"
# Overture release (update when new releases are published)
OVERTURE_RELEASE = os.environ.get("OVERTURE_RELEASE", "2026-11-18.0")
CAREER_PATHS = ["/careers", "/career", "/jobs", "/job", "/vacancies", "/vacancy",
                "/about/careers", "/about/jobs", "/work-with-us", "/join-us",
                "/recruitment", "/opportunities", "/employment"]
CAREER_WORDS = re.compile(r"(career|job|vacanc|recruit|employ|opportunit|work[- ]with[- ]us)", re.I)

def _check_duckdb():
    """Ensure duckdb is installed for querying Overture parquet."""
    try:
        import duckdb
        return True
    except ImportError:
        print("  [overture] DuckDB not installed. Installing...")
        subprocess.run([sys.executable, "-m", "pip", "install", "duckdb"], check=False)
        try:
            import duckdb
            return True
        except ImportError:
            print("  [overture] DuckDB install failed. Run: pip install duckdb")
            return False

def fetch_overture_pois():
    """Query Overture Places for Lesotho POIs with websites using DuckDB."""
    if not _check_duckdb():
        return []
    import duckdb
    # Query the Overture S3 parquet directly
    sql = f"""
    SELECT
        names.primary AS name,
        websites[1] AS website,
        phones[1] AS phone,
        emails[1] AS email,
        basic_category AS category,
        ST_Y(geometry) AS lat,
        ST_X(geometry) AS lng,
        id AS overture_id
    FROM read_parquet(
        's3://overturemaps-us-west-2/release/{OVERTURE_RELEASE}/theme=places/type=place/*',
        hive_partitioning=1
    )
    WHERE bbox.xmin BETWEEN 27.0 AND 29.5
      AND bbox.ymin BETWEEN -30.7 AND -28.5
      AND names.primary IS NOT NULL
      AND websites IS NOT NULL
      AND len(websites) > 0
    LIMIT 5000
    """
    try:
        con = duckdb.connect()
        con.execute("LOAD spatial; LOAD httpfs;")
        rows = con.execute(sql).fetchall()
        con.close()
        return rows
    except Exception as e:
        print(f"  [overture] query failed: {e}")
        return []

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
    if not base.startswith(("http://", "https://")):
        base = "http://" + base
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

def ensure_schema(con):
    con.executescript("""
    CREATE TABLE IF NOT EXISTS overture_employers(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      overture_id TEXT UNIQUE, name TEXT, website TEXT, phone TEXT, email TEXT,
      category TEXT, lat REAL, lng REAL,
      last_seen TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS overture_career_urls(
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      employer_id INTEGER, url TEXT UNIQUE,
      discovered_at TEXT DEFAULT CURRENT_TIMESTAMP);
    """)
    con.commit()

def run(append_to_sources=True, max_employers=None):
    """Full pipeline: fetch Overture POIs -> discover career pages -> append to sources.txt."""
    con = sqlite3.connect(DB, timeout=30); con.row_factory = sqlite3.Row
    ensure_schema(con)

    print("  [overture] fetching Lesotho POIs with websites ...")
    rows = fetch_overture_pois()
    print(f"  [overture] {len(rows)} POIs with websites")

    if max_employers:
        rows = rows[:max_employers]

    career_urls = []
    for i, r in enumerate(rows, 1):
        name, website, phone, email, category, lat, lng, oid = r
        website = website or ""
        # Save employer
        cur = con.execute(
            "INSERT OR IGNORE INTO overture_employers(overture_id,name,website,phone,email,category,lat,lng) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (oid, name[:200] if name else "", website[:300], (phone or "")[:40],
             (email or "")[:120], (category or "")[:80], lat, lng))
        eid = cur.lastrowid
        if not eid:
            eid = con.execute("SELECT id FROM overture_employers WHERE overture_id=?", (oid,)).fetchone()["id"]
        # Probe career pages
        if website:
            pages = find_career_pages(website)
            for p in pages:
                try:
                    con.execute("INSERT OR IGNORE INTO overture_career_urls(employer_id,url) VALUES(?,?)", (eid, p))
                    career_urls.append(p)
                except sqlite3.Error:
                    pass
        if i % 25 == 0:
            con.commit()
            print(f"  [overture] processed {i}/{len(rows)} employers, {len(career_urls)} career URLs")
    con.commit()

    # Append to sources.txt
    if append_to_sources and career_urls:
        existing = set()
        if os.path.exists("sources.txt"):
            existing = {l.strip() for l in open("sources.txt", encoding="utf-8") if l.strip()}
        new_urls = [u for u in career_urls if u not in existing]
        if new_urls:
            with open("sources.txt", "a", encoding="utf-8") as f:
                if existing and not any(l.startswith("# Overture") for l in existing):
                    f.write("\n# Overture-discovered career pages\n")
                for u in new_urls:
                    f.write(u + "\n")
            print(f"  [overture] appended {len(new_urls)} new URLs to sources.txt")

    con.close()
    return len(rows), len(career_urls)

if __name__ == "__main__":
    n_emp, n_url = run()
    print(f"Done. {n_emp} employers, {n_url} career URLs found.")
'''

# ---------------- new file: run_overture_poi.py ----------------
RUN_OVERTURE = r'''"""Run the full Overture POI -> career pages -> crawler pipeline.
   Usage:  python run_overture_poi.py [max_employers]"""
import sys, sqlite3, os
import overture_poi_seeds, crawler

def main():
    max_emp = int(sys.argv[1]) if len(sys.argv) > 1 else None
    print("=== Stage 1: Overture POI discovery + career page probing ===")
    n_emp, n_url = overture_poi_seeds.run(append_to_sources=True, max_employers=max_emp)
    print(f"  {n_emp} employers, {n_url} career URLs")

    if n_url == 0:
        print("No career URLs discovered. Skipping crawler stage.")
        return

    print("\n=== Stage 2: crawling discovered career pages ===")
    added = crawler.run()
    print(f"\nDone. {added} new vacancies added.")

    con = sqlite3.connect(os.environ.get("DB_PATH", "labour.db"), timeout=30)
    con.row_factory = sqlite3.Row
    n_v = con.execute("SELECT COUNT(*) c FROM vacancies WHERE source='crawler' AND status='open'").fetchone()["c"]
    n_e = con.execute("SELECT COUNT(*) c FROM overture_employers").fetchone()["c"]
    n_u = con.execute("SELECT COUNT(*) c FROM overture_career_urls").fetchone()["c"]
    con.close()
    print(f"Summary: {n_e} Overture employers, {n_u} career URLs, {n_v} open crawled vacancies.")

if __name__ == "__main__":
    main()
'''

# ---------------- app.py patches ----------------
APP_PATCHES = [
    (
        "1. init_db creates Overture POI tables",
        '''    c.execute("""CREATE TABLE IF NOT EXISTS poi_employers(
      id INTEGER PRIMARY KEY AUTOINCREMENT, osm_id TEXT UNIQUE, name TEXT, website TEXT,
      phone TEXT, email TEXT, category TEXT, lat REAL, lng REAL,
      last_seen TEXT DEFAULT CURRENT_TIMESTAMP)""")''',
        '''    c.execute("""CREATE TABLE IF NOT EXISTS poi_employers(
      id INTEGER PRIMARY KEY AUTOINCREMENT, osm_id TEXT UNIQUE, name TEXT, website TEXT,
      phone TEXT, email TEXT, category TEXT, lat REAL, lng REAL,
      last_seen TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE IF NOT EXISTS overture_employers(
      id INTEGER PRIMARY KEY AUTOINCREMENT, overture_id TEXT UNIQUE, name TEXT, website TEXT,
      phone TEXT, email TEXT, category TEXT, lat REAL, lng REAL,
      last_seen TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE IF NOT EXISTS overture_career_urls(
      id INTEGER PRIMARY KEY AUTOINCREMENT, employer_id INTEGER, url TEXT UNIQUE,
      discovered_at TEXT DEFAULT CURRENT_TIMESTAMP)""")''',
    ),
    (
        "2. Admin Overture POI pipeline route",
        '''# POI_PIPELINE_PATCHED
@app.post("/admin/poi-pipeline")''',
        '''# OVERTURE_POI_PIPELINE_PATCHED
@app.post("/admin/overture-poi-pipeline")
@need("admin")
def admin_overture_poi_pipeline():
    def _run():
        try:
            import overture_poi_seeds, crawler
            n_emp, n_url = overture_poi_seeds.run(append_to_sources=True)
            if n_url:
                added = crawler.run()
                print(f"Overture POI pipeline: {n_emp} employers, {n_url} career URLs, +{added} vacancies")
            else:
                print(f"Overture POI pipeline: {n_emp} employers, no career URLs found")
        except Exception as e:
            print("Overture POI pipeline error:", e)
    threading.Thread(target=_run, daemon=True).start()
    flash("Overture POI pipeline started. It finds Lesotho businesses from Overture, probes career pages, and crawls them.")
    return redirect("/admin")

# POI_PIPELINE_PATCHED
@app.post("/admin/poi-pipeline")''',
    ),
    (
        "3. Admin dashboard Overture button",
        '''<form method="post" action="/admin/poi-pipeline" class="card">''' + '"""' + ''' + hid() + ''' + '"""' + '''<button class="g">Run POI pipeline (OSM employers &rarr; career pages &rarr; crawler)</button>
<span class="meta">Finds Lesotho businesses on OpenStreetMap with websites, probes for career pages, and crawls them.</span></form>''',
        '''<form method="post" action="/admin/poi-pipeline" class="card">''' + '"""' + ''' + hid() + ''' + '"""' + '''<button class="g">Run POI pipeline (OSM employers &rarr; career pages &rarr; crawler)</button>
<span class="meta">Finds Lesotho businesses on OpenStreetMap with websites, probes for career pages, and crawls them.</span></form>
<form method="post" action="/admin/overture-poi-pipeline" class="card">''' + '"""' + ''' + hid() + ''' + '"""' + '''<button class="g">Run Overture POI pipeline (Overture employers &rarr; career pages &rarr; crawler)</button>
<span class="meta">Finds Lesotho businesses from Overture Maps (Meta/Microsoft/Foursquare data), probes career pages, and crawls them.</span></form>''',
    ),
    (
        "4. Admin route passes Overture stats",
        '''    try:
        poi_n = one("SELECT COUNT(*) c FROM poi_employers")["c"]
        poi_urls = one("SELECT COUNT(*) c FROM poi_career_urls")["c"]
    except Exception:
        poi_n, poi_urls = 0, 0
    return render_template("admin.html", stats=stats, pend=rows("SELECT * FROM employers WHERE status='pending'"),
                           reps=rows("SELECT r.*, v.title FROM reports r JOIN vacancies v ON v.id=r.vacancy_id ORDER BY r.id DESC LIMIT 30"),
                           poi_n=poi_n, poi_urls=poi_urls)''',
        '''    try:
        poi_n = one("SELECT COUNT(*) c FROM poi_employers")["c"]
        poi_urls = one("SELECT COUNT(*) c FROM poi_career_urls")["c"]
    except Exception:
        poi_n, poi_urls = 0, 0
    try:
        ov_n = one("SELECT COUNT(*) c FROM overture_employers")["c"]
        ov_urls = one("SELECT COUNT(*) c FROM overture_career_urls")["c"]
    except Exception:
        ov_n, ov_urls = 0, 0
    return render_template("admin.html", stats=stats, pend=rows("SELECT * FROM employers WHERE status='pending'"),
                           reps=rows("SELECT r.*, v.title FROM reports r JOIN vacancies v ON v.id=r.vacancy_id ORDER BY r.id DESC LIMIT 30"),
                           poi_n=poi_n, poi_urls=poi_urls, ov_n=ov_n, ov_urls=ov_urls)''',
    ),
]


def main():
    if not os.path.exists("app.py"):
        sys.exit("ERROR: run in the project folder where app.py lives.")

    # Write new files
    if not os.path.exists("overture_poi_seeds.py"):
        open("overture_poi_seeds.py", "w", encoding="utf-8").write(OVERTURE_SEEDS)
        print("  [created] overture_poi_seeds.py")
    else:
        print("  [skip] overture_poi_seeds.py exists")

    if not os.path.exists("run_overture_poi.py"):
        open("run_overture_poi.py", "w", encoding="utf-8").write(RUN_OVERTURE)
        print("  [created] run_overture_poi.py")
    else:
        print("  [skip] run_overture_poi.py exists")

    # Patch app.py
    s = open("app.py", encoding="utf-8").read()
    if MARKER in s:
        print("  [skip] app.py already patched")
    else:
        orig = s
        errors = []
        for desc, old, new in APP_PATCHES:
            if old not in s:
                errors.append(desc)
                continue
            s = s.replace(old, new, 1)
            print(f"  [patched] app.py: {desc}")
        if errors:
            print("\nERROR: some anchors missing — app.py NOT written. Missing:")
            for e in errors: print("  -", e)
            return
        s += f"\n# {MARKER}\n"
        shutil.copy2("app.py", "app.py" + SUFFIX)
        open("app.py", "w", encoding="utf-8").write(s)

    print("\nDone. Next steps:")
    print("  1. Install duckdb if not already:  pip install duckdb")
    print("  2. Test from CLI:  python run_overture_poi.py 50")
    print("     (50 = max employers to probe; omit for all)")
    print("  3. Or click 'Run Overture POI pipeline' in /admin")
    print("  4. Check /vacancies for new crawled jobs")


if __name__ == "__main__":
    main()