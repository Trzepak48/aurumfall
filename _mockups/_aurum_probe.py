from PIL import Image
import _space_scenes as S
art = S.aurum_hero(760)
print("hero", art.size)
bg = Image.new("RGB", (1100, 860), (8, 6, 3))
for i, (dx, tint) in enumerate(((0, None),)):
    pass
panel = Image.new("RGB", (1100, 860), (8, 6, 3))
# duży podgląd na ciemnym tle
big = Image.new("RGB", (860, 860), (10, 7, 3))
big.paste(art, (50, 50), art)
# podgląd na tle kosmicznym
bg2 = S.background("aurum", (860, 860)).point(lambda v: int(v * 0.55))
bg2 = bg2.convert("RGBA"); bg2.alpha_composite(art, (50, 50))
panel.paste(big, (0, 0))
panel.paste(bg2.convert("RGB").resize((240, 240)), (860, 0))
small = art.resize((240, 240), Image.LANCZOS)
panel.paste(bg2.convert("RGB").crop((0,0,240,240)), (860, 240))
panel.save("shots/_aurum_big.png")
print("ok")
