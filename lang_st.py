"""Sesotho translations. Keys are the exact English text shown on the page. EDIT FREELY: have a Sesotho speaker review these.
Never add text that is submitted by a form (district names, document types) - the server expects the English value."""
import re
ST = {
 "Vacancies": "Mesebetsi e teng", "My matches": "Mesebetsi e nkloketseng", "My account": "Akhaonto ea ka", "Employer portal": "Setsi sa bahiri",
 "Logout": "Tsoa", "Log in": "Kena", "Sign up": "Ingolise", "Employers": "Bahiri",
 "Mosebetsi - Lesotho Department of Labour. Never pay anyone to get a job. Report suspicious vacancies.": "Spane - Lefapha la Mesebetsi la Lesotho. U se ke ua lefa motho ho fumana mosebetsi. Tlaleha mesebetsi e belaetsang.",
 "Work. Skills. Future. Lesotho's national jobs platform.": "Spane. Bokhoni. Bokamoso. Sethala sa naha sa mesebetsi Lesotho.",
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
  "applied_seeker": ("Application received: {title}", "Hello {name},\n\nWe received your application for {title} at {company}. You can follow its status in your Mosebetsi account.", "Spane: your application for {title} was received."),
  "applied_employer": ("New applicant for {title}", "{name} applied for {title}. Log in to Mosebetsi to review the application.", "Spane: new applicant for {title}."),
  "status": ("Application update: {title}", "Hello {name},\n\nYour application for {title} at {company} is now: {status}.", "Spane: {title} - {status}."),
  "employer_approve": ("Your organisation is approved on Mosebetsi", "Your organisation has been verified. You can now post vacancies.", "Spane: your organisation is approved. You can post vacancies."),
  "employer_reject": ("Your Mosebetsi registration was not approved", "The Labour Department could not approve your organisation. Please contact the department.", "Spane: your organisation was not approved."),
  "alert": ("{n} new job(s) for you on Mosebetsi", "Hello {name},\n\nNew vacancies that match you:\n{lines}\n\nLog in to apply: {url}", "Spane: {n} new job(s) match you. Log in to see them."),
  "words": {"shortlisted": "shortlisted", "rejected": "not successful", "hired": "hired"}},
 "st": {
  "applied_seeker": ("Kopo ea hau e amohetsoe: {title}", "Lumela {name},\n\nRe amohetse kopo ea hau bakeng sa {title} ho {company}. U ka sheba boemo ba eona akhaonteng ea hau ea Spane.", "Spane: kopo ea hau bakeng sa {title} e amohetsoe."),
  "applied_employer": ("Mokopi e mocha bakeng sa {title}", "{name} o kopile mosebetsi oa {title}. Kena ho Spane ho sheba kopo.", "Spane: ho na le mokopi e mocha bakeng sa {title}."),
  "status": ("Boemo ba kopo: {title}", "Lumela {name},\n\nKopo ea hau bakeng sa {title} ho {company} hona joale ke: {status}.", "Spane: {title} - {status}."),
  "employer_approve": ("Mokhatlo oa hau o amohetsoe ho Spane", "Mokhatlo oa hau o netefalitsoe. Hona joale u ka phatlalatsa mesebetsi.", "Spane: mokhatlo oa hau o amohetsoe. U ka phatlalatsa mesebetsi."),
  "employer_reject": ("Ngoliso ea hau ho Spane ha ea amoheloa", "Lefapha la Mesebetsi ha lea khona ho amohela mokhatlo oa hau. Ka kopo ikopanye le lefapha.", "Spane: mokhatlo oa hau ha oa amoheloa."),
  "alert": ("Mesebetsi e mecha e {n} e u loketseng ho Spane", "Lumela {name},\n\nMesebetsi e mecha e u loketseng:\n{lines}\n\nKena ho ikopela: {url}", "Spane: mesebetsi e mecha e {n} e u loketse. Kena u e bone."),
  "words": {"shortlisted": "u kentsoe lethathamong le khutšoanyane", "rejected": "ha ea atleha", "hired": "u hirilwe"}}}

# SPANE_RENAME_APPLIED
