import sys
from pathlib import Path
sys.path.insert(0, str(Path("_mockups").resolve()))
from PIL import Image
import _space_art as A

tex = A.tex_earth(1200)
tex.save("_mockups/shots/dbg_earth_tex.png")
print("tex", tex.size, tex.getextrema())

dims = (1200, 600)
cont = A.fbm(dims, 21, octaves=6, base=6, persistence=0.62, blur=1.6)
print("cont extrema", cont.getextrema())
hist = cont.histogram()
total = sum(hist)
print("powyżej 118:", sum(hist[119:]) / total, "powyżej 132:", sum(hist[133:]) / total)
cont.save("_mockups/shots/dbg_cont.png")

sp = A.sphere(tex, 520)
sp.save("_mockups/shots/dbg_earth_sphere.png")
