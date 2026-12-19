"""Run the full POI -> career pages -> crawler pipeline.
   Usage:  python run_poi_pipeline.py [max_employers]"""
import sys, sqlite3, os
import poi_seeds, crawler

def main():
    max_emp = int(sys.argv[1]) if len(sys.argv) > 1 else None
    print("=== Stage 1: POI discovery + career page probing ===")
    n_emp, n_url = poi_seeds.run(append_to_sources=True, max_employers=max_emp)
    print(f"  {n_emp} employers, {n_url} career URLs")

    if n_url == 0:
        print("No career URLs discovered. Skipping crawler stage.")
        return

    print("\n=== Stage 2: crawling discovered career pages ===")
    added = crawler.run()
    print(f"\nDone. {added} new vacancies added.")

    # Print summary
    con = sqlite3.connect(os.environ.get("DB_PATH", "labour.db"), timeout=30)
    con.row_factory = sqlite3.Row
    n_v = con.execute("SELECT COUNT(*) c FROM vacancies WHERE source='crawler' AND status='open'").fetchone()["c"]
    n_e = con.execute("SELECT COUNT(*) c FROM poi_employers").fetchone()["c"]
    n_u = con.execute("SELECT COUNT(*) c FROM poi_career_urls").fetchone()["c"]
    con.close()
    print(f"Summary: {n_e} POI employers, {n_u} career URLs, {n_v} open crawled vacancies.")

if __name__ == "__main__":
    main()
