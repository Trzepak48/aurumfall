from PIL import Image
import _space_scenes as S
r = S.ring_system(400)
bg = Image.new("RGBA", (r.width+40, r.height+40), (24,24,30,255))
bg.alpha_composite(r, (20,20))
bg.save("shots/_ring_raw.png")
h = S.saturn_hero(600)
bg2 = Image.new("RGBA", h.size, (24,24,30,255))
bg2.alpha_composite(h)
bg2.convert("RGB").save("shots/_ring_hero.png")
print("ok", r.size, h.size)
