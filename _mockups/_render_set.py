"""Podgląd światów w rozdzielczości kart (build-time)."""
import sys, time
sys.path.insert(0, 'tools'); sys.path.insert(0, '.')
from PIL import Image
from spacegen import hero

worlds = sys.argv[1:] or ['aurum', 'dream', 'void', 'singularity']
for w in worlds:
    t = time.time()
    im = hero(w, 620)
    bg = Image.new('RGB', (620, 620), (12, 16, 26))
    bg.paste(im, (0, 0), im)
    bg.save(f'_mockups/shots/_view/x_{w}.jpg', quality=92)
    print(w, f'{time.time() - t:.1f}s')
