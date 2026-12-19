"""patch_replace_logo.py — Replaces all logos/icons with spane_logo.jpg,
makes the background transparent and blends it with the page background,
and removes the text below the homepage logo.
Run once in the project folder: python patch_replace_logo.py
"""
import os, sys, shutil
from datetime import datetime

BACKUP_SUFFIX = f".bak-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
MARKER = "LOGO_REPLACE_APPLIED"

def backup(path):
    if os.path.exists(path):
        shutil.copy2(path, path + BACKUP_SUFFIX)

def make_transparent_png(src_path, dst_path, threshold=245):
    """Convert near-white background of the logo JPG to transparent PNG.
    Falls back to copying the file if Pillow is not installed."""
    try:
        from PIL import Image
    except ImportError:
        print("  [warn] Pillow not installed. Copying JPG as-is. pip install pillow for transparent blending.")
        shutil.copy2(src_path, dst_path)
        return

    im = Image.open(src_path).convert("RGBA")
    px = im.load()
    w, h = im.size
    # Sample corners to get background RGB
    corners = [px[0, 0], px[w-1, 0], px[0, h-1], px[w-1, h-1]]
    bg = tuple(sum(c[i] for c in corners) // 4 for i in range(3))

    # Make pixels close to background color transparent (with soft edge)
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            # distance from background
            d = abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])
            if d < 30:
                px[x, y] = (r, g, b, 0)
            elif d < 80:
                # feather edge
                alpha = int(255 * (d - 30) / 50)
                px[x, y] = (r, g, b, alpha)

    im.save(dst_path, "PNG")
    print(f"  [transparent] {src_path} -> {dst_path} (bg RGB {bg})")


def main():
    if not os.path.exists("app.py"):
        sys.exit("ERROR: Run this script in the project folder (where app.py is).")

    src_img = "spane_logo.jpg"
    if not os.path.exists(src_img):
        sys.exit("ERROR: Please save the attached image as 'spane_logo.jpg' in this folder first.")

    os.makedirs("static", exist_ok=True)

    # 1. Create transparent PNG from logo
    logo_png = os.path.join("static", "logo.png")
    if os.path.exists(logo_png):
        backup(logo_png)
    make_transparent_png(src_img, logo_png)

    # 2. Also copy raw JPG as logo.jpg (for favicon fallback etc.)
    logo_jpg = os.path.join("static", "logo.jpg")
    if os.path.exists(logo_jpg):
        backup(logo_jpg)
    shutil.copy2(src_img, logo_jpg)
    print(f"  [copied] {src_img} -> {logo_jpg}")

    # 3. Patch app.py
    app_path = "app.py"
    txt = open(app_path, encoding="utf-8").read()
    if MARKER in txt:
        print("  [skip] app.py already patched")
    else:
        orig = txt

        # Favicon -> logo.jpg
        txt = txt.replace('<link rel="icon" href="/static/logo.svg">',
                          '<link rel="icon" href="/static/logo.jpg">')

        # Header brand -> transparent PNG logo
        txt = txt.replace('<a class="brand" href="/"><img src="/static/logo.svg" height="40" alt=""> {{ site }}</a>',
                          '<a class="brand" href="/"><img src="/static/logo.png" height="40" alt="{{ site }}"></a>')

        # Homepage hero -> transparent PNG, larger, NO text below
        old_hero = '<div class="hero"><img src="/static/logo.svg" width="90" alt=""><h1>{{ site }}</h1><p>{{ tagline }} Lesotho\'s national jobs platform.</p>'
        new_hero = '<div class="hero"><img src="/static/logo.png" width="200" alt="{{ site }}">'
        txt = txt.replace(old_hero, new_hero)

        # Fallback if template whitespace differs
        if old_hero not in orig:
            txt = txt.replace('<div class="hero"><img src="/static/logo.svg" width="90" alt=""><h1>{{ site }}</h1>',
                              '<div class="hero"><img src="/static/logo.png" width="200" alt="{{ site }}">')
            txt = txt.replace("<p>{{ tagline }} Lesotho's national jobs platform.</p>", "")

        # CSS: blend the logo with page bg + soften hero
        # Replace the existing .hero style with blending-friendly styles
        old_css = ".hero{text-align:center;padding:1.5rem 0}.hero h1{margin:.3rem 0;color:var(--b)}"
        new_css = (
            ".hero{text-align:center;padding:1.5rem 0;"
            "background:radial-gradient(circle at center, #ffffff 0%, var(--bg) 65%);"
            "border-radius:12px}"
            ".hero img{mix-blend-mode:multiply;display:inline-block}"
        )
        txt = txt.replace(old_css, new_css)

        # Also ensure header brand logo blends with header white background
        txt = txt.replace(".brand{display:flex;align-items:center;gap:.5rem;font-size:1.4rem;font-weight:800;margin-right:auto}",
                          ".brand{display:flex;align-items:center;gap:.5rem;font-size:1.4rem;font-weight:800;margin-right:auto}"
                          " .brand img{mix-blend-mode:multiply}")

        if "# " + MARKER not in txt:
            txt += f"\n# {MARKER}\n"

        if txt != orig:
            backup(app_path)
            open(app_path, "w", encoding="utf-8").write(txt)
            print("  [patched] app.py (logo replaced, homepage text removed, blend CSS added)")
        else:
            print("  [warning] app.py unchanged — check template strings manually")

    print("\nDone! Restart your app. Logo is now blended seamlessly (transparent PNG + CSS multiply).")

if __name__ == "__main__":
    main()