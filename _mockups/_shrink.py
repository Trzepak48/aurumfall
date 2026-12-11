from PIL import Image
import sys, os
for name in sys.argv[1:]:
    im = Image.open(name).convert("RGB")
    im.thumbnail((1400, 1400), Image.LANCZOS)
    base = os.path.basename(name).replace(".png", "")
    out = os.path.join("_mockups/shots/_view", base + ".jpg")
    im.save(out, quality=86, optimize=True)
    print(out, im.size, f"{os.path.getsize(out)//1024} KB")
