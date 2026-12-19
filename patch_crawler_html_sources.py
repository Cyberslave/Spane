"""patch_crawler_html_sources.py
Upgrades crawler.py to scrape HTML listing pages (Lesotho YP, Selibeng) in addition to RSS/JSON-LD.
Also writes a populated sources.txt.
Run once in project folder: python patch_crawler_html_sources.py
"""
import os, sys, shutil
from datetime import datetime

SUFFIX = f".bak-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
MARKER = "# HTML_SCRAPER_PATCH"

NEW_CRAWLER = r'''"""Vacancy crawler: RSS feeds, JSON-LD and HTML listing pages (Lesotho YP, Selibeng).
Keeps only Lesotho jobs, stores title/company/location/summary + link.
Obeys robots.txt, waits between requests.   python crawler.py"""
import os, re, json, time, sqlite3, urllib.robotparser as rp
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup

DB = os.environ.get("DB_PATH", "labour.db")
UA = "SpaneBot/1.0 (Lesotho vacancy aggregator)"
DISTRICTS = ["Berea", "Butha-Buthe", "Leribe", "Mafeteng", "Maseru", "Mohale's Hoek",
             "Mokhotlong", "Qacha's Nek", "Quthing", "Thaba-Tseka"]
TOWNS = {"Hlotse": "Leribe", "Teyateyaneng": "Berea", "Roma": "Maseru",
         "Maputsoe": "Leribe", "Mapoteng": "Berea"}
_rob, _last = {}, [0.0]

# HTML_SCRAPER_PATCH: selectors for known listing pages
SITE_RULES = {
    "lesothoyp.com": {
        # Lesotho YP job cards: anchors inside listing containers
        "link_sel": "a[href*='/job/'], a[href*='/jobs/']",
        "card_sel": "article, .job-card, .listing, .card, li",
    },
    "selibeng.com": {
        "link_sel": "a[href*='/job'], a[href*='vacanc']",
        "card_sel": "article, .job-item, .listing, .card, li",
    },
}

def ok(url):
    h = "{0.scheme}://{0.netloc}".format(urlparse(url))
    if h not in _rob:
        r = rp.RobotFileParser(h + "/robots.txt")
        try: r.read()
        except Exception: r = None
        _rob[h] = r
    return _rob[h] is not None and _rob[h].can_fetch(UA, url)

def get(url):
    if not ok(url): return None
    time.sleep(max(0, 2 - (time.time() - _last[0]))); _last[0] = time.time()
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=20)
        return r.text if r.ok else None
    except requests.RequestException:
        return None

def district_of(text):
    t = (text or "").lower()
    for d in DISTRICTS:
        if d.lower() in t: return d
    for town, d in TOWNS.items():
        if town.lower() in t: return d
    return "Maseru" if ("lesotho" in t or "+266" in t) else None

def lesotho_only(text, country=""):
    c = (country or "").strip().lower()
    if c and c not in ("ls", "lso", "lesotho"): return False
    return (c in ("ls", "lso", "lesotho")
            or bool(re.search(r"lesotho|\+266|\bmaseru\b|\.ls\b", text, re.I))
            or (district_of(text) is not None and "south africa" not in text.lower()))

def from_jsonld(html, url):
    out = []
    for tag in BeautifulSoup(html, "html.parser").find_all("script", type="application/ld+json"):
        try: data = json.loads(tag.string or "")
        except ValueError: continue
        for o in (data.get("@graph", [data]) if isinstance(data, dict) else data):
            if not isinstance(o, dict) or "JobPosting" not in str(o.get("@type")): continue
            loc = o.get("jobLocation")
            loc = loc[0] if isinstance(loc, list) and loc else loc
            a = (loc or {}).get("address", {}) if isinstance(loc, dict) else {}
            org = o.get("hiringOrganization")
            org = org.get("name", "") if isinstance(org, dict) else str(org or "")
            out.append(dict(
                title=o.get("title", ""), company=org,
                desc=BeautifulSoup(o.get("description", ""), "html.parser").get_text(" ")[:600],
                country=(a.get("addressCountry") or {}).get("name", "") if isinstance(a.get("addressCountry"), dict) else a.get("addressCountry", ""),
                place=" ".join([str(a.get("addressLocality", "")), str(a.get("addressRegion", ""))]),
                until=str(o.get("validThrough", ""))[:10],
                url=o.get("url") or url))
    return out

def from_rss(xml):
    try: root = ET.fromstring(xml)
    except ET.ParseError: return []
    out = []
    for it in root.iter():
        if it.tag.split("}")[-1] in ("item", "entry"):
            g = lambda n: next((c for c in it if c.tag.split("}")[-1] == n), None)
            link = g("link")
            link = (link.get("href") or link.text) if link is not None else ""
            t, d = g("title"), g("description") or g("summary")
            out.append(dict(
                title=(t.text or "") if t is not None else "", company="",
                desc=BeautifulSoup((d.text or "") if d is not None else "", "html.parser").get_text(" ")[:600],
                country="", place="", until="", url=link))
    return out

def from_html_listing(html, base_url):
    """Scrape a plain-HTML listing page for job cards/links. Returns list of partial job dicts."""
    host = urlparse(base_url).netloc.lower().replace("www.", "")
    rule = next((v for k, v in SITE_RULES.items() if k in host), {"link_sel": "a[href*='job'], a[href*='vacanc']", "card_sel": "article, .card, li"})
    soup = BeautifulSoup(html, "html.parser")
    jobs, seen = [], set()
    for a in soup.select(rule["link_sel"]):
        href = a.get("href")
        if not href: continue
        url = urljoin(base_url, href)
        if url in seen or url.rstrip("/") == base_url.rstrip("/"): continue
        seen.add(url)
        title = (a.get_text(" ", strip=True) or "").strip()
        if len(title) < 4: continue
        # Try to find the nearest card wrapper for company/location text
        card = a.find_parent(rule["card_sel"].split(",")[0].strip()) or a.parent
        ctx = card.get_text(" ", strip=True) if card else title
        jobs.append(dict(title=title[:150], company="", desc=ctx[:600], country="",
                         place=ctx[:120], until="", url=url))
        if len(jobs) >= 60: break  # cap per listing page
    return jobs

def fetch_job_details(url):
    """Fetch an individual job page and extract JSON-LD if present; else use meta description."""
    body = get(url)
    if not body: return None
    ld = from_jsonld(body, url)
    if ld:
        ld[0]["url"] = url
        return ld[0]
    soup = BeautifulSoup(body, "html.parser")
    title = (soup.find("h1").get_text(" ", strip=True) if soup.find("h1") else "")
    desc_tag = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
    desc = desc_tag.get("content", "")[:600] if desc_tag else soup.get_text(" ", strip=True)[:600]
    company = ""
    for sel in ["[itemprop=hiringOrganization]", ".company", ".employer"]:
        el = soup.select_one(sel)
        if el: company = el.get_text(" ", strip=True); break
    return dict(title=title[:150], company=company[:120], desc=desc, country="",
                place=desc[:120], until="", url=url)

def save(con, j):
    text = " ".join([j.get("title",""), j.get("company",""), j.get("desc",""), j.get("place","")])
    if not j.get("title") or not j.get("url") or not lesotho_only(text, j.get("country","")):
        return 0
    d = district_of(text) or "Maseru"
    until = j.get("until") if re.match(r"\d{4}-\d\d-\d\d$", j.get("until","") or "") else str(date.today() + timedelta(days=30))
    return con.execute(
        "INSERT OR IGNORE INTO vacancies(title,company,description,district,town,skills,closing_date,apply_url,source,source_url,status) "
        "VALUES(?,?,?,?,?,?,?,?,'crawler',?,'open')",
        (j["title"][:150], j.get("company","")[:120], j.get("desc",""),
         d, (j.get("place","") or "").strip()[:60], "", until,
         j["url"], j["url"])
    ).rowcount

def run():
    if not os.path.exists("sources.txt"): return 0
    con = sqlite3.connect(DB, timeout=30); n = 0
    for line in open("sources.txt", encoding="utf-8"):
        src = line.strip()
        if not src or src.startswith("#"): continue
        body = get(src)
        if not body:
            print(f"  [skip] {src} (fetch failed / robots.txt blocked)")
            continue
        jobs = []
        # Try RSS, then JSON-LD
        if body.lstrip().startswith("<?xml") or "<rss" in body[:500]:
            jobs = from_rss(body)
        else:
            jobs = from_jsonld(body, src)
        # If no structured data, treat as HTML listing page
        if not jobs and "<html" in body[:2000].lower():
            jobs = from_html_listing(body, src)
            print(f"  [html] {src}: {len(jobs)} candidate links")
            # Optionally follow each link to enrich (limit to keep it fast)
            enriched = []
            for j in jobs[:20]:
                d = fetch_job_details(j["url"])
                if d: enriched.append(d)
            jobs = enriched or jobs
        added = sum(save(con, j) for j in jobs)
        n += added
        con.commit()
        print(f"  [ok] {src}: +{added} saved")
    con.execute("UPDATE vacancies SET status='closed' WHERE source='crawler' AND closing_date < date('now')")
    con.commit(); con.close()
    return n

if __name__ == "__main__":
    print("Added", run(), "new Lesotho vacancies")
'''

NEW_SOURCES = """# Vacancy sources for the crawler: one RSS feed, JSON-LD page or HTML listing URL per line.
# Only add sites whose terms and robots.txt allow automated reading.
https://www.lesothoyp.com/jobs
https://www.lesothoyp.com/it-jobs
https://selibeng.com/jobs
https://selibeng.com/
"""

def main():
    if not os.path.exists("app.py"):
        sys.exit("ERROR: run in project folder where app.py lives.")

    # 1. Replace crawler.py
    if os.path.exists("crawler.py"):
        s = open("crawler.py", encoding="utf-8").read()
        if MARKER in s:
            print("  [skip] crawler.py already patched")
        else:
            shutil.copy2("crawler.py", "crawler.py" + SUFFIX)
            open("crawler.py", "w", encoding="utf-8").write(NEW_CRAWLER)
            print("  [patched] crawler.py (HTML listing scraper added)")
    else:
        open("crawler.py", "w", encoding="utf-8").write(NEW_CRAWLER)
        print("  [created] crawler.py")

    # 2. Write sources.txt
    if os.path.exists("sources.txt"):
        shutil.copy2("sources.txt", "sources.txt" + SUFFIX)
    open("sources.txt", "w", encoding="utf-8").write(NEW_SOURCES)
    print("  [written] sources.txt (Lesotho YP + Selibeng)")

    print("\nDone. Run: python crawler.py")

if __name__ == "__main__":
    main()