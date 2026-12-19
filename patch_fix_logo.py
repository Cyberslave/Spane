"""patch_fix_logo.py — Ensures static/logo.png exists (from logo.jpg) and app.py references it.
Run once: python patch_fix_logo.py
"""
import os, sys, shutil
from datetime import datetime

SUFFIX = f".bak-{datetime.now().strftime('%Y%m%d-%H%M%S')}"

def main():
    if not os.path.exists("app.py"):
        sys.exit("ERROR: Run this in your project folder (where app.py is).")

    os.makedirs("static", exist_ok=True)

    jpg = None
    for cand in ("static/logo.jpg", "logo.jpg", "spane_logo.jpg"):
        if os.path.exists(cand):
            jpg = cand
            break

    if not jpg:
        sys.exit("ERROR: No logo.jpg found. Put your logo as logo.jpg or static/logo.jpg and re-run.")

    dst_png = "static/logo.png"
    if os.path.exists(dst_png):
        shutil.copy2(dst_png, dst_png + SUFFIX)

    try:
        from PIL import Image
        im = Image.open(jpg).convert("RGBA")
        px = im.load()
        w, h = im.size
        corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
        bg = tuple(sum(c[i] for c in corners) // 4 for i in range(3))
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                d = abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])
                if d < 30:
                    px[x, y] = (r, g, b, 0)
                elif d < 80:
                    px[x, y] = (r, g, b, int(255 * (d - 30) / 50))
        im.save(dst_png, "PNG")
        print(f"  [converted] {jpg} -> {dst_png} (transparent background removed)")
    except ImportError:
        shutil.copy2(jpg, dst_png)
        print(f"  [copied] {jpg} -> {dst_png} (Pillow not installed; JPG copied as PNG)")
        print("  Tip: pip install pillow for transparent background")

    # Ensure app.py uses /static/logo.png everywhere
    app = "app.py"
    s = open(app, encoding="utf-8").read()
    orig = s
    s = s.replace("/static/logo.jpg", "/static/logo.png")
    if s != orig:
        shutil.copy2(app, app + SUFFIX)
        open(app, "w", encoding="utf-8").write(s)
        print(f"  [patched] {app} (all /static/logo.jpg -> /static/logo.png)")
    else:
        print(f"  [ok] {app} already uses /static/logo.png")

    print("\nDone. Restart the server.")

if __name__ == "__main__":
    main()