"""Patch 1 for Mosebetsi: email + SMS notifications, job alerts, Sesotho language option.
Run once in the project folder:  python patch1_notifications_alerts_language.py   (creates notify.py and lang_st.py, edits app.py)"""
import sys
s = open("app.py", encoding="utf-8").read()
if "notify.register" in s: sys.exit("Patch already applied.")
def rep(a, b):
    global s
    if a not in s: sys.exit("Anchor not found, nothing changed:\n  " + a[:80])
    s = s.replace(a, b, 1)
rep("from werkzeug.security import generate_password_hash, check_password_hash", "from werkzeug.security import generate_password_hash, check_password_hash\nimport notify")
rep('flash("Application sent.")', 'flash("Application sent."); notify.event("applied", vid, g.user["id"])')
rep('run("UPDATE applications SET status=? WHERE id=?", (status, aid)); return', 'run("UPDATE applications SET status=? WHERE id=?", (status, aid)); notify.event("status", aid, status); return')
rep('("approved" if act == "approve" else "rejected", uid)); return', '("approved" if act == "approve" else "rejected", uid)); notify.event("employer", uid, act); return')
rep('\ninit_db()\nif not os.environ.get("NO_BG")', '\nnotify.register(app)\ninit_db()\nif not os.environ.get("NO_BG")')
open("app.py", "w", encoding="utf-8").write(s)

open("lang_st.py", "w", encoding="utf-8").write(r'''"""Sesotho translations. Keys are the exact English text shown on the page. EDIT FREELY: have a Sesotho speaker review these.
Never add text that is submitted by a form (district names, document types) - the server expects the English value."""
import re
ST = {
 "Vacancies": "Mesebetsi e teng", "My matches": "Mesebetsi e nkloketseng", "My account": "Akhaonto ea ka", "Employer portal": "Setsi sa bahiri",
 "Logout": "Tsoa", "Log in": "Kena", "Sign up": "Ingolise", "Employers": "Bahiri",
 "Mosebetsi - Lesotho Department of Labour. Never pay anyone to get a job. Report suspicious vacancies.": "Mosebetsi - Lefapha la Mesebetsi la Lesotho. U se ke ua lefa motho ho fumana mosebetsi. Tlaleha mesebetsi e belaetsang.",
 "Work. Skills. Future. Lesotho's national jobs platform.": "Mosebetsi. Bokhoni. Bokamoso. Sethala sa naha sa mesebetsi Lesotho.",
 "Jobseeker sign up": "Ingolisa ha u batla mosebetsi", "Post a vacancy": "Phatlalatsa mosebetsi o teng", "Latest vacancies": "Mesebetsi e mecha", "No vacancies yet.": "Ha ho mesebetsi hajoale.",
 "Search": "Batla", "Nothing found.": "Ha ho letho le fumanoeng.", "&laquo; Prev": "&laquo; Ea morao", "Next &raquo;": "Ea pele &raquo;", "external": "ea kantle",
 "Skills:": "Bokhoni:", "Minimum qualification:": "Boemo ba thuto bo hlokahalang:", "Apply on the original site": "Ikopele ho sebaka sa pele", "You have applied": "U se u ikopetse",
 "Apply now": "Ikopele hona joale", "Note to employer (optional)": "Molaetsa ho mohiri (ha u rata)", "Report this vacancy": "Tlaleha mosebetsi ona", "Report": "Tlaleha",
 "Create your account": "Bula akhaonto ea hau", "I am a": "Ke", "Mosotho citizen (use national ID)": "Mosotho (sebelisa ID ea naha)", "Foreign national (use passport)": "Moeng (sebelisa pasepoto)",
 "National ID number (12 digits)": "Nomoro ea ID ea naha (lipalo tse 12)", "Password (8+ characters)": "Phasewete (litlhaku tse 8 kapa ho feta)", "Repeat password": "Pheta phasewete", "Password": "Phasewete",
 "I agree that the Department of Labour may process my details to match me with jobs and share my profile with employers I apply to.": "Ke lumela hore Lefapha la Mesebetsi le sebetse lintlha tsa ka ho nkenya mesebetsi e nkloketseng le ho arolelana lenaneo la ka le bahiri bao ke ba kopang.",
 "Employer registration": "Ngoliso ea mohiri", "The Labour Department verifies each organisation before it can post.": "Lefapha la Mesebetsi le netefatsa mokhatlo o mong le o mong pele o ka phatlalatsa.",
 "Organisation name": "Lebitso la mokhatlo", "Business registration number": "Nomoro ea ngoliso ea khoebo", "Contact email (your login)": "Imeile ea ho ikopanya (eo u kenang ka eona)", "Phone": "Mohala", "District": "Setereke",
 "I confirm this organisation is registered and will post genuine vacancies only.": "Ke netefatsa hore mokhatlo ona o ngolisitsoe 'me o tla phatlalatsa mesebetsi ea 'nete feela.", "Register": "Ingolisa",
 "National ID / passport number / employer email": "Nomoro ea ID / pasepoto / imeile ea mohiri",
 "Your profile": "Lenaneo la hau", "Fill from the national population register": "Tlatsa ho tsoa ngoliso ea naha ea baahi", "Name": "Lebitso", "Surname": "Fane", "Date of birth": "Letsatsi la tsoalo",
 "Email": "Imeile", "Town": "Toropo", "Street (if applicable)": "Seterata (haeba ho hlokahala)", "House number (if applicable)": "Nomoro ea ntlo (haeba ho hlokahala)",
 "Highest qualification": "Boemo bo phahameng ba thuto", "Field of study": "Lebala la thuto", "Years of experience": "Lilemo tsa boiphihlelo", "Skills (comma separated)": "Bokhoni (arohane ka koma)",
 "About you": "Ka uena", "Save profile": "Boloka lenaneo", "No formal qualification": "Ha ke na boemo ba thuto ba semmuso", "Primary": "Sekolo sa mathomo", "Secondary (LGCSE)": "Sekondari (LGCSE)",
 "High school (COSC / A-level)": "Sekolo se phahameng (COSC / A-level)", "Certificate": "Setifikeiti", "Diploma": "Diploma", "Bachelor&#39;s degree": "Digiri ea pele", "Postgraduate": "Ka mora digiri",
 "Edit profile": "Fetola lenaneo", "Download CV (PDF)": "Khoasolla CV (PDF)", "Download CV (Word)": "Khoasolla CV (Word)", "Documents": "Litokomane", "Upload": "Kenya", "Delete": "Hlakola",
 "Top matches": "Mesebetsi e nkloketseng ka ho fetisisa", "See all matches": "Sheba tsohle", "My applications": "Likopo tsa ka", "None yet.": "Ha ho letho le ntseng le le teng.",
 "Delete my account and data": "Hlakola akhaonto le lintlha tsa ka", "Complete your profile to see matches.": "Tlatsa lenaneo la hau ho bona mesebetsi e u loketseng.",
 "Notifications and language": "Litsebiso le puo", "Awaiting verification by the Labour Department.": "E emetse netefatso ea Lefapha la Mesebetsi.", "Close": "Koala",
 "Job title": "Sehlooho sa mosebetsi", "Description": "Tlhaloso", "District (Lesotho)": "Setereke (Lesotho)", "Minimum qualification": "Boemo ba thuto bo tlase ka ho fetisisa", "Closing date": "Letsatsi la ho koala",
 "Required skills (comma separated)": "Bokhoni bo hlokahalang (arohane ka koma)", "Publish": "Phatlalatsa", "Shortlisted": "Khethiloe", "Rejected": "Hanoe", "Hired": "Hirilwe", "No applicants yet.": "Ha ho bakopi ba ntseng ba le teng.",
 "Email me about my applications and updates": "Ntsebise ka imeile ka likopo tsa ka le litaba", "SMS me about my applications and updates": "Ntsebise ka SMS ka likopo tsa ka le litaba",
 "Send me job alerts for new vacancies that match me": "Nthomele litsebiso tsa mesebetsi e mecha e nkloketseng", "Extra alert keywords (comma separated)": "Mantsoe a mang a litsebiso (arohane ka koma)",
 "Language": "Puo", "Save settings": "Boloka liphetoho", "Profile saved.": "Lenaneo le bolokiloe.", "Application sent.": "Kopo e romeloe.", "You already applied.": "U se u ikopetse pele.",
 "Document uploaded.": "Tokomane e kentsoe.", "Wrong username or password.": "Lebitso la mosebelisi kapa phasewete ha li nepahale.", "Complete your profile first.": "Tlatsa lenaneo la hau pele.",
 "Thanks, the Labour Department will review it.": "Kea leboha, Lefapha la Mesebetsi le tla e hlahloba.", "Settings saved.": "Liphetoho li bolokiloe.", "Please accept the data-protection notice.": "Ka kopo amohela tsebiso ea ts&#39;ireletso ea lintlha.",
}
PATTERNS = [(re.compile(a), b) for a, b in [
 (r"^Welcome, (.+)$", r"Rea u amohela, \1"), (r"^Search (\d+) vacancies$", r"Batla mesebetsi e \1"), (r"^Page (\d+) of (\d+)$", r"Leqephe la \1 ho \2"),
 (r"^(\d+)% match$", r"\1% e lumellana"), (r"^(\d+) applicants$", r"Bakopi ba \1"), (r"^Vacancies in Lesotho \((\d+)\)$", r"Mesebetsi e teng Lesotho (\1)"),
 (r"^Vacancies matching your skills and qualifications \((\d+)\)$", r"Mesebetsi e lumellanang le bokhoni le boemo ba hau ba thuto (\1)")]]

# Messages sent by email/SMS: key -> (subject, email body, sms). {placeholders} are filled in by notify.py.
MSG = {
 "en": {
  "applied_seeker": ("Application received: {title}", "Hello {name},\n\nWe received your application for {title} at {company}. You can follow its status in your Mosebetsi account.", "Mosebetsi: your application for {title} was received."),
  "applied_employer": ("New applicant for {title}", "{name} applied for {title}. Log in to Mosebetsi to review the application.", "Mosebetsi: new applicant for {title}."),
  "status": ("Application update: {title}", "Hello {name},\n\nYour application for {title} at {company} is now: {status}.", "Mosebetsi: {title} - {status}."),
  "employer_approve": ("Your organisation is approved on Mosebetsi", "Your organisation has been verified. You can now post vacancies.", "Mosebetsi: your organisation is approved. You can post vacancies."),
  "employer_reject": ("Your Mosebetsi registration was not approved", "The Labour Department could not approve your organisation. Please contact the department.", "Mosebetsi: your organisation was not approved."),
  "alert": ("{n} new job(s) for you on Mosebetsi", "Hello {name},\n\nNew vacancies that match you:\n{lines}\n\nLog in to apply: {url}", "Mosebetsi: {n} new job(s) match you. Log in to see them."),
  "words": {"shortlisted": "shortlisted", "rejected": "not successful", "hired": "hired"}},
 "st": {
  "applied_seeker": ("Kopo ea hau e amohetsoe: {title}", "Lumela {name},\n\nRe amohetse kopo ea hau bakeng sa {title} ho {company}. U ka sheba boemo ba eona akhaonteng ea hau ea Mosebetsi.", "Mosebetsi: kopo ea hau bakeng sa {title} e amohetsoe."),
  "applied_employer": ("Mokopi e mocha bakeng sa {title}", "{name} o kopile mosebetsi oa {title}. Kena ho Mosebetsi ho sheba kopo.", "Mosebetsi: ho na le mokopi e mocha bakeng sa {title}."),
  "status": ("Boemo ba kopo: {title}", "Lumela {name},\n\nKopo ea hau bakeng sa {title} ho {company} hona joale ke: {status}.", "Mosebetsi: {title} - {status}."),
  "employer_approve": ("Mokhatlo oa hau o amohetsoe ho Mosebetsi", "Mokhatlo oa hau o netefalitsoe. Hona joale u ka phatlalatsa mesebetsi.", "Mosebetsi: mokhatlo oa hau o amohetsoe. U ka phatlalatsa mesebetsi."),
  "employer_reject": ("Ngoliso ea hau ho Mosebetsi ha ea amoheloa", "Lefapha la Mesebetsi ha lea khona ho amohela mokhatlo oa hau. Ka kopo ikopanye le lefapha.", "Mosebetsi: mokhatlo oa hau ha oa amoheloa."),
  "alert": ("Mesebetsi e mecha e {n} e u loketseng ho Mosebetsi", "Lumela {name},\n\nMesebetsi e mecha e u loketseng:\n{lines}\n\nKena ho ikopela: {url}", "Mosebetsi: mesebetsi e mecha e {n} e u loketse. Kena u e bone."),
  "words": {"shortlisted": "u kentsoe lethathamong le khutšoanyane", "rejected": "ha ea atleha", "hired": "u hirilwe"}}}
''')

open("notify.py", "w", encoding="utf-8").write(r'''"""Email + SMS notifications (queued, sent by a background worker), job alerts, language switch, notification settings."""
import os, re, smtplib, sqlite3, sys, threading, time, logging
from email.message import EmailMessage
import requests
from flask import session, g, request, redirect, render_template, abort, flash
from lang_st import ST, PATTERNS, MSG

log = logging.getLogger("notify")
DB = os.environ.get("DB_PATH", "labour.db"); BASE_URL = os.environ.get("BASE_URL", "http://localhost:5000").rstrip("/")
SMTP = {k: os.environ.get(k) for k in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASS", "SMTP_FROM")}
SMS_URL, SMS_KEY, SMS_SENDER = os.environ.get("SMS_API_URL"), os.environ.get("SMS_API_KEY"), os.environ.get("SMS_SENDER", "Mosebetsi")
ALERT_HOURS = float(os.environ.get("ALERT_HOURS", "24"))
SCHEMA = """CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY, user_id INTEGER, channel TEXT, to_addr TEXT, subject TEXT, body TEXT,
  status TEXT DEFAULT 'queued', err TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS prefs(user_id INTEGER PRIMARY KEY, email_on INTEGER DEFAULT 1, sms_on INTEGER DEFAULT 0, alerts_on INTEGER DEFAULT 0,
  alert_keywords TEXT DEFAULT '', alert_last_id INTEGER, lang TEXT DEFAULT 'en');
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v REAL);"""

def connect():
    c = sqlite3.connect(DB, timeout=30); c.row_factory = sqlite3.Row; c.executescript(SCHEMA); return c

def prefs(c, uid):
    r = c.execute("SELECT * FROM prefs WHERE user_id=?", (uid,)).fetchone()
    return dict(r) if r else dict(user_id=uid, email_on=1, sms_on=0, alerts_on=0, alert_keywords="", alert_last_id=None, lang="en")

def phone_e164(n):
    d = re.sub(r"\D", "", n or ""); return None if not d else ("+266" + d if len(d) == 8 else "+" + d)

def send(c, uid, key, email, phone, **kw):
    """Queue a message in the user's language; email/SMS only if their settings allow."""
    p = prefs(c, uid); lang = p["lang"] if p["lang"] in MSG else "en"; m = MSG[lang]
    if "status" in kw: kw["status"] = m["words"].get(kw["status"], kw["status"])
    subj, body, sms = (t.format(**kw) for t in m[key])
    if email and p["email_on"]: c.execute("INSERT INTO outbox(user_id,channel,to_addr,subject,body) VALUES(?,?,?,?,?)", (uid, "email", email, subj, body))
    if phone and p["sms_on"] and phone_e164(phone): c.execute("INSERT INTO outbox(user_id,channel,to_addr,subject,body) VALUES(?,?,?,?,?)", (uid, "sms", phone_e164(phone), "", sms[:300]))
    c.commit()

def event(kind, *a):
    """Called by app.py after an application, a status change or an employer decision. Never raises."""
    try:
        c = connect()
        if kind == "applied":
            vid, uid = a; v = c.execute("SELECT * FROM vacancies WHERE id=?", (vid,)).fetchone(); p = c.execute("SELECT * FROM profiles WHERE user_id=?", (uid,)).fetchone()
            if v and p:
                send(c, uid, "applied_seeker", p["email"], p["phone"], title=v["title"], company=v["company"], name=p["name"])
                if v["employer_id"]:
                    u = c.execute("SELECT username FROM users WHERE id=?", (v["employer_id"],)).fetchone(); e = c.execute("SELECT phone FROM employers WHERE user_id=?", (v["employer_id"],)).fetchone()
                    send(c, v["employer_id"], "applied_employer", u["username"].lower(), e["phone"] if e else None, title=v["title"], name=f"{p['name']} {p['surname']}")
        elif kind == "status":
            aid, status = a; r = c.execute("SELECT a.user_id, v.title, v.company FROM applications a JOIN vacancies v ON v.id=a.vacancy_id WHERE a.id=?", (aid,)).fetchone()
            p = r and c.execute("SELECT * FROM profiles WHERE user_id=?", (r["user_id"],)).fetchone()
            if p: send(c, r["user_id"], "status", p["email"], p["phone"], title=r["title"], company=r["company"], name=p["name"], status=status)
        elif kind == "employer":
            uid, act = a; u = c.execute("SELECT username FROM users WHERE id=?", (uid,)).fetchone(); e = c.execute("SELECT phone FROM employers WHERE user_id=?", (uid,)).fetchone()
            if u and e: send(c, uid, "employer_" + act, u["username"].lower(), e["phone"])
        c.close()
    except Exception: log.exception("notification failed")

def deliver(r):
    if r["channel"] == "email":
        if not SMTP["SMTP_HOST"]: return "not_configured"
        m = EmailMessage(); m["Subject"], m["From"], m["To"] = r["subject"], SMTP["SMTP_FROM"] or SMTP["SMTP_USER"], r["to_addr"]; m.set_content(r["body"])
        port = int(SMTP["SMTP_PORT"] or 587)
        with (smtplib.SMTP_SSL if port == 465 else smtplib.SMTP)(SMTP["SMTP_HOST"], port, timeout=20) as s:
            if port != 465: s.starttls()
            if SMTP["SMTP_USER"]: s.login(SMTP["SMTP_USER"], SMTP["SMTP_PASS"] or "")
            s.send_message(m)
        return "sent"
    if not SMS_URL: return "not_configured"
    # Generic JSON gateway. Adapt this call to your SMS provider's API (Vodacom/Econet bulk SMS, Africa's Talking, Twilio, ...).
    requests.post(SMS_URL, json={"to": r["to_addr"], "message": r["body"], "from": SMS_SENDER}, headers={"Authorization": "Bearer " + (SMS_KEY or "")}, timeout=20).raise_for_status()
    return "sent"

def send_pending():
    c = connect()
    for r in c.execute("SELECT * FROM outbox WHERE status='queued' ORDER BY id LIMIT 20").fetchall():
        try: st, err = deliver(r), None
        except Exception as e: st, err = "failed", str(e)[:200]
        c.execute("UPDATE outbox SET status=?, err=? WHERE id=?", (st, err, r["id"])); c.commit()
    c.close()

def claim(key, seconds):
    c = connect(); now = time.time(); c.execute("INSERT OR IGNORE INTO kv VALUES(?,0)", (key,))
    ok = c.execute("UPDATE kv SET v=? WHERE k=? AND v<=?", (now, key, now - seconds)).rowcount == 1; c.commit(); c.close(); return ok

def run_alerts(score, OPEN):
    """Daily digest of NEW vacancies that match each opted-in jobseeker (profile match >= 40%, or their extra keywords)."""
    c = connect(); top = c.execute("SELECT COALESCE(MAX(id),0) FROM vacancies").fetchone()[0]
    for pr in c.execute("SELECT * FROM prefs WHERE alerts_on=1").fetchall():
        p = c.execute("SELECT * FROM profiles WHERE user_id=?", (pr["user_id"],)).fetchone()
        if not p: continue
        if pr["alert_last_id"] is None: c.execute("UPDATE prefs SET alert_last_id=? WHERE user_id=?", (top, pr["user_id"])); continue
        kws = [k.strip().lower() for k in (pr["alert_keywords"] or "").split(",") if k.strip()]; hits = []
        for v in c.execute(f"SELECT * FROM vacancies WHERE id>? AND {OPEN} ORDER BY id DESC", (pr["alert_last_id"],)).fetchall():
            if v["min_qual"] is not None and (p["qual_level"] or 0) < v["min_qual"]: continue
            text = " ".join(str(v[k] or "") for k in ("title", "description", "skills")).lower()
            if score(p, v) >= 40 or any(k in text for k in kws): hits.append(v)
        if hits: send(c, pr["user_id"], "alert", p["email"], p["phone"], n=len(hits), name=p["name"], url=BASE_URL + "/matches",
                      lines="\n".join(f"- {v['title']} ({v['company']}, {v['district']})" for v in hits[:10]))
        c.execute("UPDATE prefs SET alert_last_id=? WHERE user_id=?", (top, pr["user_id"])); c.commit()
    c.close()

SETTINGS = """{% extends "base.html" %}{% block body %}<div class="card"><h2>Notifications and language</h2><form method="post"><input type="hidden" name="csrf" value="{{ csrf }}">
<p><label style="font-weight:400"><input type="checkbox" name="email_on" style="width:auto" {{ 'checked' if p.email_on }}> Email me about my applications and updates</label></p>
<p><label style="font-weight:400"><input type="checkbox" name="sms_on" style="width:auto" {{ 'checked' if p.sms_on }}> SMS me about my applications and updates</label></p>
{% if user.role=='seeker' %}<p><label style="font-weight:400"><input type="checkbox" name="alerts_on" style="width:auto" {{ 'checked' if p.alerts_on }}> Send me job alerts for new vacancies that match me</label></p>
<label>Extra alert keywords (comma separated)</label><input name="alert_keywords" value="{{ p.alert_keywords }}">{% endif %}
<label>Language</label><select name="lang"><option value="en" {{ 'selected' if p.lang=='en' }}>English</option><option value="st" {{ 'selected' if p.lang=='st' }}>Sesotho</option></select><br><button>Save settings</button></form></div>{% endblock %}"""
OUTBOX = """{% extends "base.html" %}{% block body %}<h2>Outbox</h2><p class="meta">{{ counts }}. Messages stay "not_configured" until SMTP_HOST / SMS_API_URL are set.</p>
{% for m in rows %}<div class="card"><b>{{ m.channel }}</b> to {{ m.to_addr }} <span class="pill">{{ m.status }}</span> {{ m.created_at }}<br>{{ m.subject }}<p style="white-space:pre-wrap">{{ m.body }}</p>{% if m.err %}<span class="meta">{{ m.err }}</span>{% endif %}</div>{% endfor %}{% endblock %}"""

def register(app):
    mod = sys.modules[app.import_name]; T = app.jinja_loader.mapping; T["settings.html"], T["outbox.html"] = SETTINGS, OUTBOX
    def edit(name, old, new):
        if old in T[name]: T[name] = T[name].replace(old, new, 1)
        else: print(f"warning: could not update template {name}")
    edit("base.html", "</header>", "<a href=\"/lang/{{ 'en' if lang=='st' else 'st' }}\">{{ 'English' if lang=='st' else 'Sesotho' }}</a></header>")
    edit("dashboard.html", '<a class="btn" href="/profile">Edit profile</a>', '<a class="btn" href="/profile">Edit profile</a> <a class="btn" href="/settings">Notifications and language</a>')
    edit("employer.html", "{% block body %}", '{% block body %}<p><a class="btn" href="/settings">Notifications and language</a></p>')
    edit("admin.html", "<h2>Labour Department dashboard</h2>", '<h2>Labour Department dashboard</h2><p><a class="btn" href="/admin/outbox">Outbox</a></p>')

    @app.context_processor
    def _lang(): return dict(lang=session.get("lang", "en"))

    @app.before_request
    def _load_lang():
        if "lang" not in session and g.get("user"):
            c = connect(); session["lang"] = prefs(c, g.user["id"])["lang"]; c.close()

    @app.after_request
    def _translate(r):
        if session.get("lang") != "st" or r.mimetype != "text/html" or r.direct_passthrough: return r
        def one(m):
            t = m.group(2).strip(); x = ST.get(t) or next((p.sub(rep, t) for p, rep in PATTERNS if p.match(t)), None)
            return m.group(1) + (m.group(2).replace(t, x, 1) if x else m.group(2)) + m.group(3)
        h = re.sub(r"(>)([^<>]+)(<)", one, r.get_data(as_text=True))
        h = re.sub(r'placeholder="([^"]+)"', lambda m: 'placeholder="' + ST.get(m.group(1), m.group(1)) + '"', h).replace('<html lang="en">', '<html lang="st">', 1)
        r.set_data(h); return r

    @app.route("/lang/<code>")
    def set_lang(code):
        if code not in MSG: abort(404)
        session["lang"] = code
        if g.get("user"):
            c = connect(); c.execute("INSERT INTO prefs(user_id,lang) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET lang=excluded.lang", (g.user["id"], code)); c.commit(); c.close()
        return redirect(request.referrer or "/")

    @app.route("/settings", methods=["GET", "POST"])
    def settings():
        if not g.user or g.user["role"] not in ("seeker", "employer"): return redirect("/login")
        c = connect(); p = prefs(c, g.user["id"])
        if request.method == "POST":
            f = request.form; alerts = 1 if f.get("alerts_on") and g.user["role"] == "seeker" else 0
            last = p["alert_last_id"] if p["alert_last_id"] is not None else (c.execute("SELECT COALESCE(MAX(id),0) FROM vacancies").fetchone()[0] if alerts else None)
            lang = f.get("lang") if f.get("lang") in MSG else "en"
            c.execute("INSERT INTO prefs(user_id,email_on,sms_on,alerts_on,alert_keywords,alert_last_id,lang) VALUES(?,?,?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET "
                      "email_on=excluded.email_on, sms_on=excluded.sms_on, alerts_on=excluded.alerts_on, alert_keywords=excluded.alert_keywords, alert_last_id=excluded.alert_last_id, lang=excluded.lang",
                      (g.user["id"], 1 if f.get("email_on") else 0, 1 if f.get("sms_on") else 0, alerts, (f.get("alert_keywords") or "")[:200], last, lang))
            c.commit(); c.close(); session["lang"] = lang; flash("Settings saved."); return redirect("/settings")
        c.close(); return render_template("settings.html", p=p)

    @app.route("/admin/outbox")
    def outbox():
        if not g.user or g.user["role"] != "admin": abort(403)
        c = connect(); rows = c.execute("SELECT * FROM outbox ORDER BY id DESC LIMIT 50").fetchall()
        counts = ", ".join(f"{r[0]}: {r[1]}" for r in c.execute("SELECT status, COUNT(*) FROM outbox GROUP BY status")) or "empty"; c.close()
        return render_template("outbox.html", rows=rows, counts=counts)

    def loop():
        time.sleep(15)
        while True:
            try:
                send_pending()
                if claim("alerts", ALERT_HOURS * 3600): run_alerts(mod.score, mod.OPEN)
            except Exception: log.exception("notify loop")
            time.sleep(60)
    if not os.environ.get("NO_BG"): threading.Thread(target=loop, daemon=True).start()
''')
print("Patch applied. Restart the app. See README notes for SMTP_* and SMS_API_URL settings.")
