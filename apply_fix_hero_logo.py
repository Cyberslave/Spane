"""apply_fix_hero_logo.py — Removes the "Spane" heading under the homepage logo and enlarges the logo.
Run once in the project folder: python apply_fix_hero_logo.py
"""
import os, sys, shutil
from datetime import datetime

MARKER = "# HERO_LOGO_FIX_APPLIED"

def main():
    if not os.path.exists("app.py"):
        sys.exit("ERROR: run in project folder where app.py lives.")

    s = open("app.py", encoding="utf-8").read()
    if MARKER in s:
        print("Already patched. Nothing to do.")
        return

    orig = s

    # 1. Replace the hero block: bigger transparent logo, remove <h1>Spane</h1>
    # Current in home.html:
    # <div class="hero"><img src="/static/logo.svg" width="90" alt=""><h1>{{ site }}</h1><p>{{ tagline }} Lesotho's national jobs platform.</p>
    # After prior patches it may look like:
    # <div class="hero"><img src="/static/logo.jpg" width="90" alt=""><h1>Spane</h1>
    # We handle both forms.

    candidates = [
        '<div class="hero"><img src="/static/logo.svg" width="90" alt=""><h1>{{ site }}</h1><p>{{ tagline }} Lesotho\'s national jobs platform.</p>',
        '<div class="hero"><img src="/static/logo.svg" width="90" alt=""><h1>{{ site }}</h1>',
        '<div class="hero"><img src="/static/logo.jpg" width="90" alt=""><h1>{{ site }}</h1>',
        '<div class="hero"><img src="/static/logo.jpg" width="90" alt=""><h1>Spane</h1>',
        '<div class="hero"><img src="/static/logo.png" width="90" alt=""><h1>Spane</h1>',
    ]

    replacement = '<div class="hero"><img src="/static/logo.png" width="220" alt="{{ site }}">'

    replaced = False
    for old in candidates:
        if old in s:
            s = s.replace(old, replacement, 1)
            replaced = True
            break

    if not replaced:
        # Fallback: if HTML was already changed manually to a different string, do a targeted two-step:
        if '<div class="hero"><img src="/static/logo.jpg" width="90" alt="">' in s:
            s = s.replace(
                '<div class="hero"><img src="/static/logo.jpg" width="90" alt="">',
                '<div class="hero"><img src="/static/logo.png" width="220" alt="{{ site }}">', 1)
            # remove any <h1> immediately after inside hero
            s = s.replace('<img src="/static/logo.png" width="220" alt="{{ site }}"><h1>Spane</h1>',
                          '<img src="/static/logo.png" width="220" alt="{{ site }}">', 1)
            s = s.replace('<img src="/static/logo.png" width="220" alt="{{ site }}"><h1>{{ site }}</h1>',
                          '<img src="/static/logo.png" width="220" alt="{{ site }}">', 1)
            replaced = True

    if not replaced:
        print("WARNING: could not find the hero block. Please check app.py's home.html template manually.")
    else:
        print("Hero logo updated: larger, transparent PNG, Spane heading removed.")

    # 2. Ensure CSS .hero img allows larger render and stays blended
    if ".hero img{mix-blend-mode:multiply;display:inline-block}" in s and "max-height:160px" not in s:
        s = s.replace(
            ".hero img{mix-blend-mode:multiply;display:inline-block}",
            ".hero img{mix-blend-mode:multiply;display:inline-block;max-height:160px;width:auto}",
            1)
        print("CSS: hero image max-height set for a balanced large logo.")

    if MARKER not in s:
        s += f"\n{MARKER}\n"

    if s != orig:
        shutil.copy2("app.py", "app.py" + f".bak-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
        open("app.py", "w", encoding="utf-8").write(s)
        print("Saved app.py. Restart the server.")
    else:
        print("No changes were written.")

if __name__ == "__main__":
    main()