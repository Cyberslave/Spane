import duckdb

con = duckdb.connect()
con.execute("INSTALL spatial;")
con.execute("LOAD spatial;")
con.execute("INSTALL httpfs;")
con.execute("LOAD httpfs;")
con.execute("SET s3_region='us-west-2';")

# Now run your query
rows = con.execute("""
    SELECT names.primary, websites[1]
    FROM read_parquet('s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*')
    WHERE bbox.xmin BETWEEN 27.0 AND 29.5
    LIMIT 5
""").fetchall()
print(rows)