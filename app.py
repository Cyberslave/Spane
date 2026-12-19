"""Spane - Lesotho national labour platform (jobseekers, employers, admin, vacancy crawler)."""
import os, re, io, sqlite3, secrets, hmac, time, uuid, threading
from datetime import date, datetime
from urllib.parse import urlencode
from functools import wraps
from flask import Flask, request, redirect, render_template, g, abort, session, flash, send_file, jsonify
from jinja2 import DictLoader
from werkzeug.security import generate_password_hash, check_password_hash
import notify

DB = os.environ.get("DB_PATH", "labour.db"); UPLOADS = os.environ.get("UPLOAD_DIR", "uploads")
SITE, TAGLINE = "Spane", "Work. Skills. Future."
CRAWL_HOURS = float(os.environ.get("CRAWL_HOURS", "6"))
DISTRICTS = ["Berea", "Butha-Buthe", "Leribe", "Mafeteng", "Maseru", "Mohale's Hoek", "Mokhotlong", "Qacha's Nek", "Quthing", "Thaba-Tseka"]
QUALS = ["No formal qualification", "Primary", "Secondary (LGCSE)", "High school (COSC / A-level)", "Certificate", "Diploma", "Bachelor's degree", "Postgraduate"]
DOC_TYPES = ["National ID / Passport", "Driver's licence", "Qualification certificate", "CV", "Other"]
MAGIC = {"pdf": b"%PDF", "png": b"\x89PNG", "jpg": b"\xff\xd8", "jpeg": b"\xff\xd8"}
OPEN = "status='open' AND (closing_date IS NULL OR closing_date='' OR closing_date>=date('now'))"

app = Flask(__name__); app.secret_key = os.environ.get("SECRET_KEY", "dev-change-me")
app.config.update(MAX_CONTENT_LENGTH=8 * 1024 * 1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("FLASK_ENV") == "production")
if os.environ.get("FLASK_ENV") == "production" and app.secret_key == "dev-change-me": raise SystemExit("Set SECRET_KEY")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, pw TEXT NOT NULL, role TEXT NOT NULL,
  nat TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS profiles(user_id INTEGER PRIMARY KEY, name TEXT, surname TEXT, dob TEXT, email TEXT, phone TEXT, district TEXT,
  town TEXT, street TEXT, house_no TEXT, qual_level INTEGER, qual_field TEXT, experience_years INTEGER, skills TEXT, summary TEXT);
CREATE TABLE IF NOT EXISTS documents(id INTEGER PRIMARY KEY, user_id INTEGER, doc_type TEXT, filename TEXT, stored TEXT, uploaded_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS employers(user_id INTEGER PRIMARY KEY, company TEXT, reg_no TEXT, phone TEXT, district TEXT, status TEXT DEFAULT 'pending');
CREATE TABLE IF NOT EXISTS vacancies(id INTEGER PRIMARY KEY, employer_id INTEGER, title TEXT, company TEXT, description TEXT, district TEXT, town TEXT,
  skills TEXT, min_qual INTEGER, closing_date TEXT, apply_url TEXT, source TEXT DEFAULT 'employer', source_url TEXT UNIQUE,
  status TEXT DEFAULT 'open', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY, vacancy_id INTEGER, user_id INTEGER, note TEXT, status TEXT DEFAULT 'submitted',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(vacancy_id, user_id));
CREATE TABLE IF NOT EXISTS reports(id INTEGER PRIMARY KEY, vacancy_id INTEGER, reason TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v REAL);
"""
def db():
    if "db" not in g: g.db = sqlite3.connect(DB, timeout=30); g.db.row_factory = sqlite3.Row
    return g.db
@app.teardown_appcontext
def _close(_):
    d = g.pop("db", None)
    if d: d.close()
def rows(sql, a=()): return db().execute(sql, a).fetchall()
def one(sql, a=()): return db().execute(sql, a).fetchone()
def run(sql, a=()): c = db().execute(sql, a); db().commit(); return c

def init_db():
    c = sqlite3.connect(DB); c.executescript(SCHEMA)
    u, p = os.environ.get("ADMIN_USERNAME"), os.environ.get("ADMIN_PASSWORD")
    if u and p: c.execute("INSERT OR IGNORE INTO users(username,pw,role,nat) VALUES(?,?,'admin','citizen')", (u.upper(), generate_password_hash(p)))
    c.execute("""CREATE TABLE IF NOT EXISTS poi_employers(
      id INTEGER PRIMARY KEY AUTOINCREMENT, osm_id TEXT UNIQUE, name TEXT, website TEXT,
      phone TEXT, email TEXT, category TEXT, lat REAL, lng REAL,
      last_seen TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE IF NOT EXISTS overture_employers(
      id INTEGER PRIMARY KEY AUTOINCREMENT, overture_id TEXT UNIQUE, name TEXT, website TEXT,
      phone TEXT, email TEXT, category TEXT, lat REAL, lng REAL,
      last_seen TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE IF NOT EXISTS overture_career_urls(
      id INTEGER PRIMARY KEY AUTOINCREMENT, employer_id INTEGER, url TEXT UNIQUE,
      discovered_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.execute("""CREATE TABLE IF NOT EXISTS poi_career_urls(
      id INTEGER PRIMARY KEY AUTOINCREMENT, employer_id INTEGER, url TEXT UNIQUE,
      discovered_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    c.commit(); c.close(); os.makedirs(UPLOADS, exist_ok=True)

_fails = {}
@app.before_request
def _pre():
    if "csrf" not in session: session["csrf"] = secrets.token_hex(16)
    if request.method == "POST" and not hmac.compare_digest(request.form.get("csrf") or request.headers.get("X-CSRF", ""), session["csrf"]): abort(403)
    g.user = one("SELECT * FROM users WHERE id=?", (session["uid"],)) if "uid" in session else None

@app.after_request
def _headers(r):
    r.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "same-origin"}); return r

@app.context_processor
def _ctx():
    def page_url(n): a = request.args.to_dict(); a["page"] = n; return request.path + "?" + urlencode(a)
    return dict(site=SITE, tagline=TAGLINE, user=g.get("user"), csrf=session.get("csrf", ""), districts=DISTRICTS, quals=QUALS, doc_types=DOC_TYPES, page_url=page_url)

def need(role=None):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            if not g.user: return redirect("/login")
            if role and g.user["role"] != role: abort(403)
            return f(*a, **k)
        return w
    return deco

def S(v, n): return (v or "").strip()[:n]
def age(dob):
    try: d = date.fromisoformat(dob); t = date.today(); return t.year - d.year - ((t.month, t.day) < (d.month, d.day))
    except (TypeError, ValueError): return None
def words(s): return {w for w in re.findall(r"[a-z0-9+#]{3,}", (s or "").lower())}

def score(p, v):
    """0-100 match between a profile and a vacancy; 0 if the person lacks the minimum qualification."""
    if v["min_qual"] is not None and (p["qual_level"] or 0) < v["min_qual"]: return 0
    have, need_ = words(p["skills"]) | words(p["qual_field"]), words(v["skills"])
    s = (60 * len(have & need_) / len(need_)) if need_ else 0
    s += min(30, 6 * len(have & words(v["title"] + " " + v["description"]))) + (10 if p["district"] == v["district"] else 0)
    return min(100, round(s))

def matches(uid, limit=50):
    p = one("SELECT * FROM profiles WHERE user_id=?", (uid,))
    if not p: return []
    out = [(score(p, v), v) for v in rows(f"SELECT * FROM vacancies WHERE {OPEN} ORDER BY id DESC LIMIT 500")]
    return sorted([x for x in out if x[0] > 0], key=lambda x: -x[0])[:limit]

# ---------- public ----------
@app.route("/")
def home():
    return render_template("home.html", latest=rows(f"SELECT * FROM vacancies WHERE {OPEN} ORDER BY id DESC LIMIT 6"),
                           n=one(f"SELECT COUNT(*) c FROM vacancies WHERE {OPEN}")["c"])

@app.route("/vacancies")
def vacancies():
    q, d, page = S(request.args.get("q"), 80), request.args.get("district", ""), max(1, request.args.get("page", 1, type=int))
    w, a = OPEN, []
    if q: w += " AND (title LIKE ? OR company LIKE ? OR description LIKE ? OR skills LIKE ?)"; a += [f"%{q}%"] * 4
    if d in DISTRICTS: w += " AND district=?"; a.append(d)
    total = one(f"SELECT COUNT(*) c FROM vacancies WHERE {w}", a)["c"]
    items = [(None, v) for v in rows(f"SELECT * FROM vacancies WHERE {w} ORDER BY id DESC LIMIT 20 OFFSET ?", a + [(page - 1) * 20])]
    return render_template("vacancies.html", items=items, total=total, page=page, pages=max(1, -(-total // 20)), q=q, d=d, title="Vacancies in Lesotho")

@app.route("/matches")
@need("seeker")
def my_matches():
    m = matches(g.user["id"])
    return render_template("vacancies.html", items=m, total=len(m), page=1, pages=1, q="", d="", title="Vacancies matching your skills and qualifications", match=True,
                           noprofile=not one("SELECT 1 FROM profiles WHERE user_id=?", (g.user["id"],)))

@app.route("/vacancies/<int:vid>")
def vacancy(vid):
    v = one("SELECT * FROM vacancies WHERE id=? AND status='open'", (vid,)) or abort(404)
    applied = g.user and one("SELECT 1 FROM applications WHERE vacancy_id=? AND user_id=?", (vid, g.user["id"]))
    prof = g.user and one("SELECT 1 FROM profiles WHERE user_id=?", (g.user["id"],))
    return render_template("vacancy.html", v=v, applied=applied, prof=prof)

@app.post("/vacancies/<int:vid>/apply")
@need("seeker")
def apply(vid):
    v = one(f"SELECT * FROM vacancies WHERE id=? AND {OPEN} AND source='employer'", (vid,)) or abort(404)
    if not one("SELECT 1 FROM profiles WHERE user_id=?", (g.user["id"],)): flash("Complete your profile first."); return redirect("/profile")
    try: run("INSERT INTO applications(vacancy_id,user_id,note) VALUES(?,?,?)", (vid, g.user["id"], S(request.form.get("note"), 1000))); flash("Application sent."); notify.event("applied", vid, g.user["id"])
    except sqlite3.IntegrityError: flash("You already applied.")
    return redirect(f"/vacancies/{vid}")

@app.post("/vacancies/<int:vid>/report")
def report(vid):
    run("INSERT INTO reports(vacancy_id,reason) VALUES(?,?)", (vid, S(request.form.get("reason"), 300))); flash("Thanks, the Labour Department will review it."); return redirect(f"/vacancies/{vid}")

# ---------- accounts ----------
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        f = request.form; kind = f.get("kind"); u = re.sub(r"\s", "", f.get("username", "")).upper()
        if kind == "citizen" and not re.fullmatch(r"\d{12}", u): flash("A Mosotho national ID has 12 digits."); return redirect("/signup")
        if kind == "foreign" and not re.fullmatch(r"[A-Z0-9]{6,12}", u): flash("Enter your passport number (6-12 letters/digits)."); return redirect("/signup")
        if kind not in ("citizen", "foreign"): abort(400)
        if len(f.get("password", "")) < 8 or f.get("password") != f.get("password2"): flash("Password must be 8+ characters and match."); return redirect("/signup")
        if not f.get("consent"): flash("Please accept the data-protection notice."); return redirect("/signup")
        try: c = run("INSERT INTO users(username,pw,role,nat) VALUES(?,?,'seeker',?)", (u, generate_password_hash(f["password"]), kind))
        except sqlite3.IntegrityError: flash("That ID / passport number is already registered. Please log in."); return redirect("/login")
        session.clear(); session["uid"] = c.lastrowid; session.permanent = True; return redirect("/profile")
    return render_template("signup.html")

@app.route("/employer/signup", methods=["GET", "POST"])
def employer_signup():
    if request.method == "POST":
        f = request.form; u = S(f.get("email"), 120).lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", u) or len(f.get("password", "")) < 8 or not S(f.get("company"), 120) or not f.get("consent"):
            flash("Please fill all fields (valid email, 8+ character password, consent)."); return redirect("/employer/signup")
        try: c = run("INSERT INTO users(username,pw,role,nat) VALUES(?,?,'employer','citizen')", (u.upper(), generate_password_hash(f["password"])))
        except sqlite3.IntegrityError: flash("That email is already registered."); return redirect("/login")
        run("INSERT INTO employers(user_id,company,reg_no,phone,district) VALUES(?,?,?,?,?)",
            (c.lastrowid, S(f.get("company"), 120), S(f.get("reg_no"), 60), S(f.get("phone"), 40), f.get("district") if f.get("district") in DISTRICTS else "Maseru"))
        session.clear(); session["uid"] = c.lastrowid; session.permanent = True; return redirect("/employer")
    return render_template("employer_signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        ip, now = request.remote_addr, time.time(); _fails[ip] = [t for t in _fails.get(ip, []) if now - t < 900]
        if len(_fails[ip]) >= 8: flash("Too many attempts. Try again in 15 minutes."); return redirect("/login")
        u = one("SELECT * FROM users WHERE username=?", (re.sub(r"\s", "", request.form.get("username", "")).upper(),))
        if u and check_password_hash(u["pw"], request.form.get("password", "")):
            session.clear(); session["uid"] = u["id"]; session.permanent = True
            return redirect({"employer": "/employer", "admin": "/admin"}.get(u["role"], "/dashboard"))
        _fails[ip].append(now); flash("Wrong username or password.")
    return render_template("login.html")

@app.route("/logout")
def logout(): session.clear(); return redirect("/")

@app.post("/account/delete")
@need("seeker")
def delete_account():
    uid = g.user["id"]
    for d in rows("SELECT stored FROM documents WHERE user_id=?", (uid,)):
        try: os.remove(os.path.join(UPLOADS, str(uid), d["stored"]))
        except OSError: pass
    for t in ("documents", "applications", "profiles"): run(f"DELETE FROM {t} WHERE user_id=?", (uid,))
    run("DELETE FROM users WHERE id=?", (uid,)); session.clear(); flash("Your account and documents were deleted."); return redirect("/")

# ---------- jobseeker ----------
@app.route("/profile", methods=["GET", "POST"])
@need("seeker")
def profile():
    if request.method == "POST":
        f = request.form; email, phone = S(f.get("email"), 120), S(f.get("phone"), 20)
        lvl, exp = request.form.get("qual_level", type=int), request.form.get("experience_years", type=int)
        a = age(f.get("dob"))
        checks = [(not S(f.get("name"), 60) or not S(f.get("surname"), 60), "Name and surname are required."),
                  (a is None or not 15 <= a <= 90, "Enter a valid date of birth."),
                  (not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email), "Enter a valid email address."),
                  (not re.fullmatch(r"\+?[\d ]{7,16}", phone), "Enter a valid phone number."),
                  (f.get("district") not in DISTRICTS, "Choose your district."), (not S(f.get("town"), 60), "Enter your town."),
                  (lvl is None or not 0 <= lvl < len(QUALS), "Choose your highest qualification.")]
        err = next((m for bad, m in checks if bad), None)
        if err: flash(err); return redirect("/profile")
        vals = (S(f["name"], 60), S(f["surname"], 60), f["dob"], email, phone, f["district"], S(f["town"], 60), S(f.get("street"), 100), S(f.get("house_no"), 20),
                lvl, S(f.get("qual_field"), 100), max(0, min(60, exp or 0)), S(f.get("skills"), 400), S(f.get("summary"), 800))
        run("INSERT OR REPLACE INTO profiles VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (g.user["id"],) + vals); flash("Profile saved."); return redirect("/dashboard")
    p = one("SELECT * FROM profiles WHERE user_id=?", (g.user["id"],))
    return render_template("profile.html", p=dict(p) if p else {}, age=age(p["dob"]) if p else None)

@app.post("/api/npr")
@need("seeker")
def api_npr():
    """Auto-fill from the national population register - only ever for the logged-in citizen's OWN ID number."""
    if g.user["nat"] != "citizen": return jsonify(available=False)
    import npr; d = npr.lookup(g.user["username"]); return jsonify(available=bool(d), data=d or {})

@app.route("/dashboard")
@need("seeker")
def dashboard():
    uid = g.user["id"]
    return render_template("dashboard.html", prof=one("SELECT * FROM profiles WHERE user_id=?", (uid,)), docs=rows("SELECT * FROM documents WHERE user_id=?", (uid,)),
                           apps=rows("SELECT a.*, v.title, v.company FROM applications a JOIN vacancies v ON v.id=a.vacancy_id WHERE a.user_id=? ORDER BY a.id DESC", (uid,)),
                           top=matches(uid, 3))

@app.post("/documents")
@need("seeker")
def upload():
    f, t = request.files.get("file"), request.form.get("doc_type")
    ext = (f.filename.rsplit(".", 1)[-1].lower() if f and "." in f.filename else "")
    head = f.read(8) if f else b""; f and f.seek(0)
    if not f or t not in DOC_TYPES or ext not in MAGIC or not head.startswith(MAGIC[ext]): flash("Upload a PDF, JPG or PNG file (max 8 MB) and choose its type."); return redirect("/dashboard")
    if one("SELECT COUNT(*) c FROM documents WHERE user_id=?", (g.user["id"],))["c"] >= 15: flash("Document limit reached."); return redirect("/dashboard")
    stored = uuid.uuid4().hex + "." + ext; os.makedirs(os.path.join(UPLOADS, str(g.user["id"])), exist_ok=True)
    f.save(os.path.join(UPLOADS, str(g.user["id"]), stored))
    run("INSERT INTO documents(user_id,doc_type,filename,stored) VALUES(?,?,?,?)", (g.user["id"], t, S(os.path.basename(f.filename), 120), stored)); flash("Document uploaded."); return redirect("/dashboard")

@app.route("/doc/<int:did>")
@need()
def doc(did):
    d = one("SELECT * FROM documents WHERE id=?", (did,)) or abort(404); u = g.user
    allowed = u["id"] == d["user_id"] or u["role"] == "admin" or (u["role"] == "employer" and one(
        "SELECT 1 FROM applications a JOIN vacancies v ON v.id=a.vacancy_id WHERE a.user_id=? AND v.employer_id=?", (d["user_id"], u["id"])))
    if not allowed: abort(403)
    return send_file(os.path.abspath(os.path.join(UPLOADS, str(d["user_id"]), d["stored"])), as_attachment=True, download_name=d["filename"])

@app.post("/doc/<int:did>/delete")
@need("seeker")
def doc_delete(did):
    d = one("SELECT * FROM documents WHERE id=? AND user_id=?", (did, g.user["id"])) or abort(404)
    try: os.remove(os.path.join(UPLOADS, str(g.user["id"]), d["stored"]))
    except OSError: pass
    run("DELETE FROM documents WHERE id=?", (did,)); return redirect("/dashboard")

def cv_data():
    p = one("SELECT * FROM profiles WHERE user_id=?", (g.user["id"],)) or abort(400, "Complete your profile first.")
    return dict(p), rows("SELECT doc_type, filename FROM documents WHERE user_id=? AND doc_type='Qualification certificate'", (g.user["id"],))

@app.route("/cv.pdf")
@need("seeker")
def cv_pdf():
    from reportlab.lib.pagesizes import A4; from reportlab.lib.styles import getSampleStyleSheet; from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from xml.sax.saxutils import escape as x
    p, certs = cv_data(); st = getSampleStyleSheet(); buf = io.BytesIO()
    el = [Paragraph(x(f"{p['name']} {p['surname']}"), st["Title"]), Paragraph(x(f"{p['email']} | {p['phone']} | {p['town']}, {p['district']}, Lesotho"), st["Normal"]), Spacer(1, 14)]
    for h, b in [("Profile", p["summary"]), ("Highest qualification", f"{QUALS[p['qual_level']]} {p['qual_field'] or ''}"), ("Experience", f"{p['experience_years']} years"),
                 ("Skills", p["skills"]), ("Certificates on file", ", ".join(c["filename"] for c in certs))]:
        if b and b.strip(): el += [Paragraph(h, st["Heading2"]), Paragraph(x(b), st["Normal"])]
    SimpleDocTemplate(buf, pagesize=A4).build(el); buf.seek(0)
    return send_file(buf, mimetype="application/pdf", as_attachment=True, download_name="CV.pdf")

@app.route("/cv.docx")
@need("seeker")
def cv_docx():
    import docx
    p, certs = cv_data(); d = docx.Document(); d.add_heading(f"{p['name']} {p['surname']}", 0)
    d.add_paragraph(f"{p['email']} | {p['phone']} | {p['town']}, {p['district']}, Lesotho")
    for h, b in [("Profile", p["summary"]), ("Highest qualification", f"{QUALS[p['qual_level']]} {p['qual_field'] or ''}"), ("Experience", f"{p['experience_years']} years"),
                 ("Skills", p["skills"]), ("Certificates on file", ", ".join(c["filename"] for c in certs))]:
        if b and b.strip(): d.add_heading(h, 2); d.add_paragraph(b)
    buf = io.BytesIO(); d.save(buf); buf.seek(0)
    return send_file(buf, mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document", as_attachment=True, download_name="CV.docx")

# ---------- employer ----------
def emp(): return one("SELECT * FROM employers WHERE user_id=?", (g.user["id"],))

@app.route("/employer")
@need("employer")
def employer():
    vs = rows("SELECT v.*, (SELECT COUNT(*) FROM applications WHERE vacancy_id=v.id) n FROM vacancies v WHERE employer_id=? ORDER BY id DESC", (g.user["id"],))
    return render_template("employer.html", e=emp(), vs=vs)

@app.route("/employer/post", methods=["GET", "POST"])
@need("employer")
def post_vacancy():
    e = emp()
    if e["status"] != "approved": flash("Your organisation is awaiting approval by the Labour Department."); return redirect("/employer")
    if request.method == "POST":
        f = request.form; ql = f.get("min_qual", type=int)
        if not S(f.get("title"), 150) or not S(f.get("description"), 4000) or f.get("district") not in DISTRICTS: flash("Title, description and a Lesotho district are required."); return redirect("/employer/post")
        run("INSERT INTO vacancies(employer_id,title,company,description,district,town,skills,min_qual,closing_date,source,status) VALUES(?,?,?,?,?,?,?,?,?,'employer','open')",
            (g.user["id"], S(f["title"], 150), e["company"], S(f["description"], 4000), f["district"], S(f.get("town"), 60), S(f.get("skills"), 300),
             ql if ql is not None and 0 <= ql < len(QUALS) else None, S(f.get("closing_date"), 10) or None)); flash("Vacancy published."); return redirect("/employer")
    return render_template("post.html")

@app.route("/employer/vacancy/<int:vid>")
@need("employer")
def applicants(vid):
    v = one("SELECT * FROM vacancies WHERE id=? AND employer_id=?", (vid, g.user["id"])) or abort(404)
    apps = rows("SELECT a.*, p.* FROM applications a JOIN profiles p ON p.user_id=a.user_id WHERE a.vacancy_id=?", (vid,))
    docs = {a["user_id"]: rows("SELECT * FROM documents WHERE user_id=?", (a["user_id"],)) for a in apps}
    return render_template("applicants.html", v=v, apps=apps, docs=docs, score=lambda a: score(a, v), age=age)

@app.post("/employer/app/<int:aid>/<status>")
@need("employer")
def app_status(aid, status):
    a = one("SELECT a.* FROM applications a JOIN vacancies v ON v.id=a.vacancy_id WHERE a.id=? AND v.employer_id=?", (aid, g.user["id"])) or abort(404)
    if status not in ("shortlisted", "rejected", "hired"): abort(400)
    run("UPDATE applications SET status=? WHERE id=?", (status, aid)); notify.event("status", aid, status); return redirect(f"/employer/vacancy/{a['vacancy_id']}")

@app.post("/employer/vacancy/<int:vid>/close")
@need("employer")
def close_vacancy(vid): run("UPDATE vacancies SET status='closed' WHERE id=? AND employer_id=?", (vid, g.user["id"])); return redirect("/employer")

# ---------- admin ----------
@app.route("/admin")
@need("admin")
def admin():
    stats = {k: one(q)["c"] for k, q in {"Jobseekers": "SELECT COUNT(*) c FROM users WHERE role='seeker'", "Employers": "SELECT COUNT(*) c FROM employers WHERE status='approved'",
             "Open vacancies": f"SELECT COUNT(*) c FROM vacancies WHERE {OPEN}", "Applications": "SELECT COUNT(*) c FROM applications"}.items()}
    try:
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
                           poi_n=poi_n, poi_urls=poi_urls, ov_n=ov_n, ov_urls=ov_urls)

@app.post("/admin/employer/<int:uid>/<act>")
@need("admin")
def admin_employer(uid, act):
    if act not in ("approve", "reject"): abort(400)
    run("UPDATE employers SET status=? WHERE user_id=?", ("approved" if act == "approve" else "rejected", uid)); notify.event("employer", uid, act); return redirect("/admin")

@app.post("/admin/vacancy/<int:vid>/remove")
@need("admin")
def admin_remove(vid): run("UPDATE vacancies SET status='removed' WHERE id=?", (vid,)); flash("Vacancy removed."); return redirect("/admin")

@app.post("/admin/crawl")
@need("admin")
def admin_crawl():
    import crawler; threading.Thread(target=crawler.run, daemon=True).start(); flash("Crawler started."); return redirect("/admin")

# OVERTURE_POI_PIPELINE_PATCHED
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
@app.post("/admin/poi-pipeline")
@need("admin")
def admin_poi_pipeline():
    def _run():
        try:
            import poi_seeds, crawler
            n_emp, n_url = poi_seeds.run(append_to_sources=True)
            if n_url:
                added = crawler.run()
                print(f"POI pipeline: {n_emp} employers, {n_url} career URLs, +{added} vacancies")
            else:
                print(f"POI pipeline: {n_emp} employers, no career URLs found")
        except Exception as e:
            print("POI pipeline error:", e)
    threading.Thread(target=_run, daemon=True).start()
    flash("POI pipeline started. It finds employers, career pages, and runs the crawler. Check server logs.")
    return redirect("/admin")

def crawl_loop():
    time.sleep(20)
    while True:
        try:
            c = sqlite3.connect(DB, timeout=30); now = time.time(); c.execute("INSERT OR IGNORE INTO kv VALUES('crawl',0)")
            go = c.execute("UPDATE kv SET v=? WHERE k='crawl' AND v<=?", (now, now - CRAWL_HOURS * 3600)).rowcount; c.commit(); c.close()
            if go: import crawler; crawler.run()
        except Exception as e: print("crawl:", e)
        time.sleep(600)

# ---------- templates ----------
T = {}
T["base.html"] = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{% block title %}{{ site }} - {{ tagline }}{% endblock %}</title>
<link rel="icon" href="/static/logo.png"><style>
:root{--b:#00209F;--g:#009543;--bg:#f4f6fb}*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,sans-serif;background:var(--bg);color:#1b1f2a}
header{background:#fff;border-bottom:3px solid var(--g);padding:.5rem 1rem;display:flex;gap:1rem;align-items:center;flex-wrap:wrap}header a{color:var(--b);text-decoration:none;font-weight:600}
.brand{display:flex;align-items:center;gap:.5rem;font-size:1.4rem;font-weight:800;margin-right:auto} .brand img{mix-blend-mode:multiply}main{max-width:1000px;margin:auto;padding:1rem}
.card{background:#fff;border-radius:10px;padding:1rem;margin:0 0 .8rem;box-shadow:0 1px 3px #0002}.meta{color:#555;font-size:.9rem}
input,select,textarea,button{font:inherit;padding:.5rem;border:1px solid #bbb;border-radius:6px;max-width:100%}input,select,textarea{width:100%}label{display:block;margin:.6rem 0 .2rem;font-weight:600}
button,.btn{background:var(--b);color:#fff;border:0;border-radius:6px;padding:.5rem 1rem;cursor:pointer;text-decoration:none;display:inline-block}.btn.g{background:var(--g)}.btn.r{background:#b00020}
.flash{background:#fff3cd;padding:.6rem 1rem;border-radius:6px;margin-bottom:.8rem}.row{display:grid;grid-template-columns:1fr 1fr;gap:.8rem}@media(max-width:700px){.row{grid-template-columns:1fr}}
.pill{background:#e6f4ec;color:#066;border-radius:99px;padding:.1rem .6rem;font-size:.8rem;font-weight:700}.hero{text-align:center;padding:1.5rem 0;background:radial-gradient(circle at center, #ffffff 0%, var(--bg) 65%);border-radius:12px}.hero img{mix-blend-mode:multiply;display:inline-block;max-height:160px;width:auto}footer{text-align:center;color:#666;padding:2rem}
</style></head><body><header><a class="brand" href="/"><img src="/static/logo.png" height="40" alt="{{ site }}"></a><a href="/vacancies">Vacancies</a>
{% if user %}{% if user.role=='seeker' %}<a href="/matches">My matches</a><a href="/dashboard">My account</a>{% elif user.role=='employer' %}<a href="/employer">Employer portal</a>{% else %}<a href="/admin">Admin</a>{% endif %}<a href="/logout">Logout</a>
{% else %}<a href="/login">Log in</a><a href="/signup">Sign up</a><a href="/employer/signup">Employers</a>{% endif %}</header>
<main>{% for m in get_flashed_messages() %}<div class="flash">{{ m }}</div>{% endfor %}{% block body %}{% endblock %}</main>
<footer>{{ site }} - Lesotho Department of Labour. Never pay anyone to get a job. Report suspicious vacancies.</footer></body></html>"""
def hid(): return '<input type="hidden" name="csrf" value="{{ csrf }}">'
T["home.html"] = """{% extends "base.html" %}{% block body %}<div class="hero"><img src="/static/logo.png" width="220" alt="{{ site }}">
<form action="/vacancies"><input name="q" placeholder="Job title or skill, e.g. driver, accountant" style="max-width:420px"> <button>Search {{ n }} vacancies</button></form>
<p><a class="btn g" href="/signup">Jobseeker sign up</a> <a class="btn" href="/employer/signup">Post a vacancy</a></p></div>
<h2>Latest vacancies</h2>{% for v in latest %}<div class="card"><a href="/vacancies/{{ v.id }}"><b>{{ v.title }}</b></a> <span class="meta">{{ v.company }} &middot; {{ v.district }}</span></div>{% else %}<p>No vacancies yet.</p>{% endfor %}{% endblock %}"""
T["vacancies.html"] = """{% extends "base.html" %}{% block body %}<h2>{{ title }} ({{ total }})</h2>
{% if not match %}<form class="card" action="/vacancies"><div class="row"><input name="q" value="{{ q }}" placeholder="Search"><select name="district"><option value="">All districts</option>{% for x in districts %}<option {{ 'selected' if x==d }}>{{ x }}</option>{% endfor %}</select></div><br><button>Search</button></form>{% endif %}
{% if noprofile %}<div class="flash">Complete your <a href="/profile">profile</a> to see matches.</div>{% endif %}
{% for s, v in items %}<div class="card"><a href="/vacancies/{{ v.id }}"><b>{{ v.title }}</b></a> {% if s %}<span class="pill">{{ s }}% match</span>{% endif %}{% if v.source=='crawler' %}<span class="pill">external</span>{% endif %}
<div class="meta">{{ v.company }} &middot; {{ v.district }}{% if v.town %}, {{ v.town }}{% endif %}{% if v.closing_date %} &middot; closes {{ v.closing_date }}{% endif %}</div></div>{% else %}<p>Nothing found.</p>{% endfor %}
{% if pages>1 %}<p>{% if page>1 %}<a class="btn" href="{{ page_url(page-1) }}">&laquo; Prev</a>{% endif %} Page {{ page }} of {{ pages }} {% if page<pages %}<a class="btn" href="{{ page_url(page+1) }}">Next &raquo;</a>{% endif %}</p>{% endif %}{% endblock %}"""
T["vacancy.html"] = """{% extends "base.html" %}{% block body %}<div class="card"><h2>{{ v.title }}</h2><p class="meta">{{ v.company }} &middot; {{ v.district }}{% if v.town %}, {{ v.town }}{% endif %}{% if v.closing_date %} &middot; closes {{ v.closing_date }}{% endif %}</p>
<p style="white-space:pre-wrap">{{ v.description }}</p>{% if v.skills %}<p><b>Skills:</b> {{ v.skills }}</p>{% endif %}{% if v.min_qual is not none %}<p><b>Minimum qualification:</b> {{ quals[v.min_qual] }}</p>{% endif %}
{% if v.source=='crawler' %}<p><a class="btn g" rel="nofollow noopener" target="_blank" href="{{ v.apply_url }}">Apply on the original site</a></p>
{% elif applied %}<p class="pill">You have applied</p>
{% elif user and user.role=='seeker' %}<form method="post" action="/vacancies/{{ v.id }}/apply">""" + hid() + """<label>Note to employer (optional)</label><textarea name="note" rows="3"></textarea><br><button class="g">Apply now</button></form>
{% elif not user %}<p><a class="btn g" href="/login">Log in</a> or <a href="/signup">sign up</a> to apply.</p>{% endif %}</div>
<form method="post" action="/vacancies/{{ v.id }}/report" class="card">""" + hid() + """<b>Report this vacancy</b> (scam, fake or not in Lesotho)<input name="reason" maxlength="300" placeholder="What is wrong?"><br><button class="r">Report</button></form>{% endblock %}"""
T["signup.html"] = """{% extends "base.html" %}{% block body %}<div class="card"><h2>Create your account</h2><form method="post">""" + hid() + """
<label>I am a</label><select name="kind" id="k"><option value="citizen">Mosotho citizen (use national ID)</option><option value="foreign">Foreign national (use passport)</option></select>
<label id="ul">National ID number (12 digits)</label><input name="username" required maxlength="14" autocomplete="off" inputmode="text">
<div class="row"><div><label>Password (8+ characters)</label><input type="password" name="password" required></div><div><label>Repeat password</label><input type="password" name="password2" required></div></div>
<label style="font-weight:400"><input type="checkbox" name="consent" style="width:auto"> I agree that the Department of Labour may process my details to match me with jobs and share my profile with employers I apply to.</label><br><button>Sign up</button></form></div>
<script>k.onchange=()=>ul.textContent=k.value=='citizen'?'National ID number (12 digits)':'Passport number'</script>{% endblock %}"""
T["employer_signup.html"] = """{% extends "base.html" %}{% block body %}<div class="card"><h2>Employer registration</h2><p class="meta">The Labour Department verifies each organisation before it can post.</p><form method="post">""" + hid() + """
<label>Organisation name</label><input name="company" required><label>Business registration number</label><input name="reg_no"><div class="row"><div><label>Contact email (your login)</label><input name="email" type="email" required></div><div><label>Phone</label><input name="phone"></div></div>
<label>District</label><select name="district">{% for x in districts %}<option>{{ x }}</option>{% endfor %}</select><label>Password (8+ characters)</label><input type="password" name="password" required>
<label style="font-weight:400"><input type="checkbox" name="consent" style="width:auto"> I confirm this organisation is registered and will post genuine vacancies only.</label><br><button>Register</button></form></div>{% endblock %}"""
T["login.html"] = """{% extends "base.html" %}{% block body %}<div class="card"><h2>Log in</h2><form method="post">""" + hid() + """<label>National ID / passport number / employer email</label><input name="username" required>
<label>Password</label><input type="password" name="password" required><br><button>Log in</button></form></div>{% endblock %}"""
T["profile.html"] = """{% extends "base.html" %}{% block body %}<div class="card"><h2>Your profile</h2>{% if user.nat=='citizen' %}<button type="button" class="g btn" id="npr">Fill from the national population register</button> <span class="meta" id="nprmsg"></span>{% endif %}
<form method="post">""" + hid() + """<div class="row"><div><label>Name</label><input name="name" value="{{ p.name or '' }}" required></div><div><label>Surname</label><input name="surname" value="{{ p.surname or '' }}" required></div>
<div><label>Date of birth</label><input type="date" name="dob" value="{{ p.dob or '' }}" required>{% if age is not none %}<span class="meta">Age: {{ age }}</span>{% endif %}</div><div><label>Phone</label><input name="phone" value="{{ p.phone or '' }}" required></div>
<div><label>Email</label><input type="email" name="email" value="{{ p.email or '' }}" required></div><div><label>District</label><select name="district">{% for x in districts %}<option {{ 'selected' if x==p.district }}>{{ x }}</option>{% endfor %}</select></div>
<div><label>Town</label><input name="town" value="{{ p.town or '' }}" required></div><div><label>Street (if applicable)</label><input name="street" value="{{ p.street or '' }}"></div><div><label>House number (if applicable)</label><input name="house_no" value="{{ p.house_no or '' }}"></div>
<div><label>Highest qualification</label><select name="qual_level">{% for q in quals %}<option value="{{ loop.index0 }}" {{ 'selected' if loop.index0==p.qual_level }}>{{ q }}</option>{% endfor %}</select></div>
<div><label>Field of study</label><input name="qual_field" value="{{ p.qual_field or '' }}"></div><div><label>Years of experience</label><input type="number" min="0" max="60" name="experience_years" value="{{ p.experience_years or 0 }}"></div></div>
<label>Skills (comma separated)</label><input name="skills" value="{{ p.skills or '' }}" placeholder="driving, bookkeeping, welding"><label>About you</label><textarea name="summary" rows="3">{{ p.summary or '' }}</textarea><br><button>Save profile</button></form></div>
<script>const b=document.getElementById('npr');if(b)b.onclick=()=>fetch('/api/npr',{method:'POST',headers:{'X-CSRF':'{{ csrf }}'}}).then(r=>r.json()).then(r=>{nprmsg.textContent=r.available?'Details filled in. Please check them.':'The population register is not connected yet. Please type your details.';
if(r.available)for(const [k,v] of Object.entries(r.data)){const e=document.querySelector('[name='+k+']');if(e&&!e.value)e.value=v}})</script>{% endblock %}"""
T["dashboard.html"] = """{% extends "base.html" %}{% block body %}<h2>Welcome{% if prof %}, {{ prof.name }}{% endif %}</h2>{% if not prof %}<div class="flash">Please <a href="/profile">complete your profile</a>.</div>{% endif %}
<div class="card"><a class="btn" href="/profile">Edit profile</a> <a class="btn g" href="/cv.pdf">Download CV (PDF)</a> <a class="btn g" href="/cv.docx">Download CV (Word)</a></div>
<div class="card"><h3>Documents</h3><form method="post" action="/documents" enctype="multipart/form-data">""" + hid() + """<div class="row"><select name="doc_type">{% for t in doc_types %}<option>{{ t }}</option>{% endfor %}</select><input type="file" name="file" accept=".pdf,.jpg,.jpeg,.png" required></div><br><button>Upload</button></form>
{% for d in docs %}<p>{{ d.doc_type }}: <a href="/doc/{{ d.id }}">{{ d.filename }}</a> <form method="post" action="/doc/{{ d.id }}/delete" style="display:inline">""" + hid() + """<button class="r">Delete</button></form></p>{% endfor %}</div>
<div class="card"><h3>Top matches</h3>{% for s, v in top %}<p><a href="/vacancies/{{ v.id }}">{{ v.title }}</a> <span class="pill">{{ s }}%</span> <span class="meta">{{ v.company }}</span></p>{% else %}<p class="meta">Complete your profile to see matches.</p>{% endfor %}<a href="/matches">See all matches</a></div>
<div class="card"><h3>My applications</h3>{% for a in apps %}<p>{{ a.title }} <span class="meta">{{ a.company }}</span> <span class="pill">{{ a.status }}</span></p>{% else %}<p class="meta">None yet.</p>{% endfor %}</div>
<form method="post" action="/account/delete" onsubmit="return confirm('Delete your account and all documents permanently?')">""" + hid() + """<button class="r">Delete my account and data</button></form>{% endblock %}"""
T["employer.html"] = """{% extends "base.html" %}{% block body %}<h2>{{ e.company }} <span class="pill">{{ e.status }}</span></h2>{% if e.status=='approved' %}<a class="btn g" href="/employer/post">Post a vacancy</a>{% else %}<div class="flash">Awaiting verification by the Labour Department.</div>{% endif %}
{% for v in vs %}<div class="card"><b>{{ v.title }}</b> <span class="pill">{{ v.status }}</span> <a href="/employer/vacancy/{{ v.id }}">{{ v.n }} applicants</a>
{% if v.status=='open' %}<form method="post" action="/employer/vacancy/{{ v.id }}/close" style="display:inline">""" + hid() + """<button>Close</button></form>{% endif %}</div>{% endfor %}{% endblock %}"""
T["post.html"] = """{% extends "base.html" %}{% block body %}<div class="card"><h2>Post a vacancy</h2><form method="post">""" + hid() + """<label>Job title</label><input name="title" required maxlength="150"><label>Description</label><textarea name="description" rows="6" required></textarea>
<div class="row"><div><label>District (Lesotho)</label><select name="district">{% for x in districts %}<option>{{ x }}</option>{% endfor %}</select></div><div><label>Town</label><input name="town"></div>
<div><label>Minimum qualification</label><select name="min_qual"><option value="">None</option>{% for q in quals %}<option value="{{ loop.index0 }}">{{ q }}</option>{% endfor %}</select></div><div><label>Closing date</label><input type="date" name="closing_date"></div></div>
<label>Required skills (comma separated)</label><input name="skills"><br><button class="g">Publish</button></form></div>{% endblock %}"""
T["applicants.html"] = """{% extends "base.html" %}{% block body %}<h2>{{ v.title }}: applicants</h2>{% for a in apps %}<div class="card"><b>{{ a.name }} {{ a.surname }}</b> <span class="pill">{{ score(a) }}% match</span> <span class="pill">{{ a.status }}</span>
<div class="meta">Age {{ age(a.dob) }} &middot; {{ quals[a.qual_level] }} {{ a.qual_field or '' }} &middot; {{ a.experience_years }} yrs &middot; {{ a.phone }} &middot; {{ a.email }} &middot; {{ a.town }}, {{ a.district }}</div><p>{{ a.skills }}</p><p style="white-space:pre-wrap">{{ a.note or '' }}</p>
{% for d in docs[a.user_id] %}<a href="/doc/{{ d.id }}">{{ d.doc_type }}</a> &nbsp;{% endfor %}<br>{% for s in ['shortlisted','rejected','hired'] %}<form method="post" action="/employer/app/{{ a.id }}/{{ s }}" style="display:inline">""" + hid() + """<button>{{ s|capitalize }}</button></form> {% endfor %}</div>{% else %}<p>No applicants yet.</p>{% endfor %}{% endblock %}"""
T["admin.html"] = """{% extends "base.html" %}{% block body %}<h2>Labour Department dashboard</h2><div class="row">{% for k, n in stats.items() %}<div class="card"><b style="font-size:1.6rem">{{ n }}</b><br>{{ k }}</div>{% endfor %}</div>
<form method="post" action="/admin/crawl" class="card">""" + hid() + """<button>Run vacancy crawler now</button> <span class="meta">Sources are listed in sources.txt. The crawler also runs automatically.</span></form>
<form method="post" action="/admin/poi-pipeline" class="card">""" + hid() + """<button class="g">Run POI pipeline (OSM employers &rarr; career pages &rarr; crawler)</button>
<span class="meta">Finds Lesotho businesses on OpenStreetMap with websites, probes for career pages, and crawls them.</span></form>
<form method="post" action="/admin/overture-poi-pipeline" class="card">""" + hid() + """<button class="g">Run Overture POI pipeline (Overture employers &rarr; career pages &rarr; crawler)</button>
<span class="meta">Finds Lesotho businesses from Overture Maps (Meta/Microsoft/Foursquare data), probes career pages, and crawls them.</span></form>
<h3>Employers awaiting approval</h3>{% for e in pend %}<div class="card"><b>{{ e.company }}</b> <span class="meta">Reg {{ e.reg_no }} &middot; {{ e.phone }} &middot; {{ e.district }}</span>
{% for a in ['approve','reject'] %}<form method="post" action="/admin/employer/{{ e.user_id }}/{{ a }}" style="display:inline">""" + hid() + """<button>{{ a|capitalize }}</button></form> {% endfor %}</div>{% else %}<p class="meta">None.</p>{% endfor %}
<h3>Reported vacancies</h3>{% for r in reps %}<div class="card"><a href="/vacancies/{{ r.vacancy_id }}">{{ r.title }}</a>: {{ r.reason }}<form method="post" action="/admin/vacancy/{{ r.vacancy_id }}/remove" style="display:inline">""" + hid() + """<button class="r">Remove vacancy</button></form></div>{% else %}<p class="meta">None.</p>{% endfor %}{% endblock %}"""
app.jinja_loader = DictLoader(T)

notify.register(app)
init_db()
if not os.environ.get("NO_BG"): threading.Thread(target=crawl_loop, daemon=True).start()
if __name__ == "__main__": app.run(debug=True)

# SPANE_RENAME_APPLIED

# LOGO_REPLACE_APPLIED

# HERO_LOGO_FIX_APPLIED

# # POI_PIPELINE_PATCHED

# # OVERTURE_POI_PIPELINE_PATCHED
