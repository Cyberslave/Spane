"""patch_rename_to_spane.py — Renames Mosebetsi to Spane and updates the logo.
Run once in the project folder: python patch_rename_to_spane.py
"""
import os, sys, shutil
from datetime import datetime

BACKUP_SUFFIX = f".bak-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
MARKER = "SPANE_RENAME_APPLIED"

def backup(path):
    if os.path.exists(path):
        shutil.copy2(path, path + BACKUP_SUFFIX)

def patch_file(path, replacements, marker_check=True):
    if not os.path.exists(path):
        print(f"  [skip] {path} not found")
        return
    txt = open(path, encoding="utf-8").read()
    if marker_check and MARKER in txt:
        print(f"  [skip] {path} already patched")
        return
    orig = txt
    for old, new in replacements:
        txt = txt.replace(old, new)
    if txt != orig:
        backup(path)
        if marker_check and path.endswith(".py") and "# " + MARKER not in txt:
            txt += f"\n# {MARKER}\n"
        open(path, "w", encoding="utf-8").write(txt)
        print(f"  [patched] {path}")
    else:
        print(f"  [no change] {path}")

def main():
    if not os.path.exists("app.py"):
        sys.exit("ERROR: Run this script in the project root (where app.py is).")

    print("1. Patching Python files...")

    # app.py
    patch_file("app.py", [
        ('"""Mosebetsi - Lesotho national labour platform', '"""Spane - Lesotho national labour platform'),
        ('SITE, TAGLINE = "Mosebetsi", "Work. Skills. Future."', 'SITE, TAGLINE = "Spane", "Work. Skills. Future."'),
        ('Mosebetsi - Lesotho Department of Labour.', 'Spane - Lesotho Department of Labour.'),
        ('/static/logo.svg', '/static/logo.svg'), # keep path; svg will be replaced
    ])

    # notify.py
    patch_file("notify.py", [
        ('SMS_SENDER = os.environ.get("SMS_SENDER", "Mosebetsi")', 'SMS_SENDER = os.environ.get("SMS_SENDER", "Spane")'),
        ('Mosebetsi:', 'Spane:'),
        ('ho Mosebetsi', 'ho Spane'),
        ('on Mosebetsi', 'on Spane'),
    ])

    # lang_st.py
    patch_file("lang_st.py", [
        ('Mosebetsi - Lefapha', 'Spane - Lefapha'),
        ('Mosebetsi:', 'Spane:'),
        ('Mosebetsi.', 'Spane.'),
        ('ho Mosebetsi', 'ho Spane'),
        ('akhaonteng ea hau ea Mosebetsi', 'akhaonteng ea hau ea Spane'),
    ])

    # crawler.py
    patch_file("crawler.py", [
        ('MosebetsiBot/1.0', 'SpaneBot/1.0'),
    ])

    # npr.py (no changes usually, but safe)
    patch_file("npr.py", [
        ('Mosebetsi', 'Spane'),
    ])

    print("2. Patching README.md and sources.txt...")
    patch_file("README.md", [('Mosebetsi', 'Spane')], marker_check=False)
    patch_file("sources.txt", [('Mosebetsi', 'Spane')], marker_check=False)

    print("3. Writing new Spane SVG logo...")
    # Create static folder if missing
    os.makedirs("static", exist_ok=True)
    svg_path = os.path.join("static", "logo.svg")
    if os.path.exists(svg_path):
        backup(svg_path)
    # Spane logo: mountain peak, blue/green, golden sun/arrow arc, clean wordmark
    new_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 220 220">
  <defs>
    <linearGradient id="blueGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#00209F"/>
      <stop offset="100%" stop-color="#0044CC"/>
    </linearGradient>
    <linearGradient id="greenGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#009543"/>
      <stop offset="100%" stop-color="#00B85C"/>
    </linearGradient>
  </defs>
  <!-- Sun -->
  <circle cx="110" cy="42" r="16" fill="#E5A93B"/>
  <g stroke="#E5A93B" stroke-width="4" stroke-linecap="round">
    <line x1="110" y1="14" x2="110" y2="24"/>
    <line x1="82" y1="24" x2="90" y2="32"/>
    <line x1="138" y1="24" x2="130" y2="32"/>
  </g>
  <!-- Mountain peak -->
  <polygon points="110,52 50,150 170,150" fill="url(#blueGrad)"/>
  <polygon points="110,52 110,150 170,150" fill="url(#greenGrad)" opacity="0.92"/>
  <!-- Snow cap -->
  <polygon points="110,52 94,82 104,78 110,86 118,76 126,82" fill="#ffffff"/>
  <!-- Hands / cradle -->
  <path d="M30,150 Q65,190 110,180 Q155,190 190,150 Q165,165 110,168 Q55,165 30,150 Z" fill="url(#blueGrad)"/>
  <path d="M110,180 Q155,190 190,150 Q165,165 110,168 Z" fill="url(#greenGrad)" opacity="0.85"/>
  <!-- Upward arc / arrow -->
  <path d="M128,135 Q165,110 182,70" fill="none" stroke="#E5A93B" stroke-width="6" stroke-linecap="round"/>
  <polygon points="186,62 174,72 186,82 188,74 196,70" fill="#E5A93B"/>
  <!-- Text -->
  <text x="110" y="206" text-anchor="middle" font-family="system-ui,Arial,sans-serif" font-weight="900" font-size="34" fill="#00209F" letter-spacing="4">SPANE</text>
</svg>
"""
    open(svg_path, "w", encoding="utf-8").write(new_svg)
    print(f"  [written] {svg_path}")

    # Optional: also copy the provided raster logo.jpg if user places it in project root as spane_logo.jpg
    src_img = "spane_logo.jpg"
    dst_img = os.path.join("static", "logo.jpg")
    if os.path.exists(src_img):
        if os.path.exists(dst_img):
            backup(dst_img)
        shutil.copy2(src_img, dst_img)
        print(f"  [copied] {src_img} -> {dst_img}")
    else:
        print("  [note] Place your Spane image file in the project folder as 'spane_logo.jpg' and re-run to also copy it to static/logo.jpg")

    # Update app.py base template to use logo.jpg for main brand/hero if it exists, else keep svg
    app_path = "app.py"
    txt = open(app_path, encoding="utf-8").read()
    if "logo.jpg" not in txt:
        old_base = '<a class="brand" href="/"><img src="/static/logo.svg" height="40" alt=""> {{ site }}</a>'
        new_base = '<a class="brand" href="/"><img src="/static/logo.svg" height="40" alt=""> {{ site }}</a>'
        # leave svg in header; update hero to use raster logo if desired:
        if 'src="/static/logo.svg" width="90"' in txt:
            txt = txt.replace('src="/static/logo.svg" width="90"', 'src="/static/logo.jpg" width="90"')
        open(app_path, "w", encoding="utf-8").write(txt)
        print("  [updated] hero image to /static/logo.jpg in app.py")

    print("\nDone! Restart your app to see Spane.")
    print("If you want the exact uploaded image used as the site logo, save it as 'spane_logo.jpg' in this folder and re-run.")

if __name__ == "__main__":
    main()