"""Uygulama logosu: referans (beyaz kesikli) ve sapmış test (renkli) tarama gövdesi + açı yayı."""
import math
from PIL import Image, ImageDraw, ImageFilter

S = 4096  # süper örnekleme
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
k = S / 1024
def P(x, y): return (x * k, y * k)
# arka plan (dikey gradyan, yuvarlak kare)
bg = Image.new("RGBA", (S, S))
bd = ImageDraw.Draw(bg)
for y in range(S):
    t = y / S
    c = (int(34 + (11 - 34) * t), int(52 + (19 - 52) * t), int(92 + (38 - 92) * t), 255)
    bd.line([(0, y), (S, y)], fill=c)
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([P(100, 100), P(924, 924)], radius=185 * k, fill=255)
img.paste(bg, (0, 0), mask)
d = ImageDraw.Draw(img)

def cyl(cx, base_y, w, h, ang, fill, outline, width, dash=False):
    a = math.radians(ang)
    def rot(x, y):
        x0, y0 = x - cx, y - base_y
        return (cx + x0 * math.cos(a) - y0 * math.sin(a), base_y + x0 * math.sin(a) + y0 * math.cos(a))
    pts = [rot(cx - w / 2, base_y), rot(cx - w / 2, base_y - h), rot(cx + w / 2, base_y - h), rot(cx + w / 2, base_y)]
    pts = [P(*p) for p in pts]
    if fill:
        d.polygon(pts, fill=fill)
    if dash:
        for i in range(4):
            p0, p1 = pts[i], pts[(i + 1) % 4]
            L = math.dist(p0, p1); n = int(L / (30 * k))
            for j in range(0, n, 2):
                q0 = (p0[0] + (p1[0] - p0[0]) * j / n, p0[1] + (p1[1] - p0[1]) * j / n)
                q1 = (p0[0] + (p1[0] - p0[0]) * (j + 1) / n, p0[1] + (p1[1] - p0[1]) * (j + 1) / n)
                d.line([q0, q1], fill=outline, width=int(width * k))
    else:
        d.line(pts + [pts[0]], fill=outline, width=int(width * k), joint="curve")
    return rot

# taban (dişeti / model)
d.rounded_rectangle([P(230, 700), P(794, 800)], radius=40 * k, fill=(232, 205, 196, 255))
# test (renkli, eğik)
grad_cols = [(47, 107, 255), (25, 195, 230), (79, 214, 124), (243, 210, 63), (242, 96, 58)]
cyl(512, 705, 210, 430, 9, (242, 120, 70, 235), (255, 255, 255, 255), 9)
# referans (kesikli beyaz, dik)
cyl(512, 705, 210, 430, 0, None, (255, 255, 255, 255), 10, dash=True)
# eksenler
d.line([P(512, 230), P(512, 760)], fill=(120, 230, 140, 255), width=int(9 * k))
a = math.radians(9)
d.line([P(512, 705), P(512 + 520 * math.sin(a), 705 - 520 * math.cos(a))], fill=(255, 80, 70, 255), width=int(9 * k))
# açı yayı
d.arc([P(512 - 330, 705 - 330), P(512 + 330, 705 + 330)], start=-90, end=-81, fill=(255, 255, 255, 255), width=int(10 * k))
img = img.resize((1024, 1024), Image.LANCZOS)
img.save("icon_1024.png")
for s in (512, 256, 128, 64):
    img.resize((s, s), Image.LANCZOS).save(f"icon_{s}.png")
img.save("icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
img.save("icon.icns")
print("ok")
