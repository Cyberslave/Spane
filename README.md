# Spane - Lesotho national labour platform
    pip install -r requirements.txt
    export SECRET_KEY=long-random-text ADMIN_USERNAME=admin ADMIN_PASSWORD=choose-a-strong-one   # Windows: use "set"
    python app.py                     # http://localhost:5000
Roles: jobseeker (ID / passport sign-up), employer (verified by admin), admin (/admin).
Crawler: add sites to sources.txt; it runs every CRAWL_HOURS (default 6) or from the admin page.
Population register: set NPR_API_URL and NPR_API_KEY, then adapt npr.py to the real API fields.
Production: FLASK_ENV=production, HTTPS, gunicorn app:app, back up labour.db and the uploads folder.
