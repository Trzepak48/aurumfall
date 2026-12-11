"""Podgląd świata bez wypiekania assetów: python _mockups/_preview.py galaxy ..."""
import sys
import time

sys.path.insert(0, 'tools')
sys.path.insert(0, '.')

from PIL import Image  # noqa: E402

from spacegen import hero  # noqa: E402

SIZE = int(sys.argv[1]) if sys.argv[1].isdigit() else 560
worlds = [a for a in sys.argv[1:] if not a.isdigit()] or ['galaxy']
for world in worlds:
    start = time.time()
    art = hero(world, SIZE)
    flat = Image.new('RGB', (SIZE, SIZE), (13, 16, 24))
    flat.paste(art, (0, 0), art)
    flat.save(f'_mockups/shots/_view/p_{world}.jpg', quality=94)
    print(f'{world} {SIZE}px {time.time() - start:.1f}s')
