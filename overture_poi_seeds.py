"""Overture Maps POI -> career page pipeline for Spane.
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
