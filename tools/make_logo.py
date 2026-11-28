"""Draws the Viet Hoa Manager logo: SVG (for the UI) + PNG/ICO (for Windows) from the same geometry."""
import math, os
from PIL import Image, ImageDraw

OUT = r"D:\viethoagame\app\web"
STAR = [(95 + (19 if i % 2 == 0 else 7.6) * math.cos(math.radians(-90 + i * 36)),
         38 + (19 if i % 2 == 0 else 7.6) * math.sin(math.radians(-90 + i * 36))) for i in range(10)]
V = [(32, 38), (56, 91)]                       # left arm
V_BOTTOM = [(56, 91), (60.5, 99), (65, 91)]    # rounded vertex
V_RIGHT = [(65, 91), (82, 60)]                 # right arm (the star crowns it)

def pts(p): return " ".join(f"{x:.1f},{y:.1f}" for x, y in p)

SVG = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" role="img" aria-label="VietHoaGame">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4ADE80"/><stop offset="1" stop-color="#047857"/></linearGradient>
    <linearGradient id="s" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FEF08A"/><stop offset="1" stop-color="#F59E0B"/></linearGradient>
    <radialGradient id="h"><stop offset="0" stop-color="#fff" stop-opacity=".34"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
    <clipPath id="c"><rect x="4" y="4" width="120" height="120" rx="30"/></clipPath>
  </defs>
  <rect x="4" y="4" width="120" height="120" rx="30" fill="url(#g)"/>
  <circle clip-path="url(#c)" cx="36" cy="18" r="78" fill="url(#h)"/>
  <path d="M32 38L56 91Q60.5 101 65 91L82 60" fill="none" stroke="#fff" stroke-width="13" stroke-linecap="round" stroke-linejoin="round"/>
  <polygon points="{pts(STAR)}" fill="url(#s)" stroke="#fff" stroke-width="2.5" stroke-linejoin="round"/>
</svg>
'''
open(os.path.join(OUT, "logo.svg"), "w", encoding="utf-8").write(SVG)

# ---- raster version (same geometry) ----
N, S = 1024, 8
def sc(p): return (p[0] * S, p[1] * S)
grad = Image.new("RGB", (256, 256))
a, b = (74, 222, 128), (4, 120, 87)
grad.putdata([tuple(int(a[k] + (b[k] - a[k]) * ((x + y) / 510)) for k in range(3)) for y in range(256) for x in range(256)])
grad = grad.resize((N, N), Image.BICUBIC).convert("RGBA")
mask = Image.new("L", (N, N), 0)
ImageDraw.Draw(mask).rounded_rectangle([4 * S, 4 * S, 124 * S, 124 * S], radius=30 * S, fill=255)
img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
img.paste(grad, (0, 0), mask)

# soft radial highlight (top-left), clipped to the squircle - matches the SVG <circle r=78 at 36,18>
glow = Image.radial_gradient("L").point(lambda v: int(max(0, 255 - v * 1.42) * 0.34))  # centre bright -> 0 at the circle edge
glow = glow.resize((156 * S, 156 * S), Image.BICUBIC)
layer = Image.new("L", (N, N), 0)
layer.paste(glow, ((36 - 78) * S, (18 - 78) * S))
white = Image.new("RGBA", (N, N), (255, 255, 255, 255))
white.putalpha(Image.composite(layer, Image.new("L", (N, N), 0), mask))
img.alpha_composite(white)

d = ImageDraw.Draw(img)
W = 13 * S
def stroke(poly):
    for i in range(len(poly) - 1):
        d.line([sc(poly[i]), sc(poly[i + 1])], fill="white", width=W)
    for p in poly:
        x, y = sc(p); d.ellipse([x - W / 2, y - W / 2, x + W / 2, y + W / 2], fill="white")
stroke(V + V_BOTTOM[1:2] + V_BOTTOM[2:] + V_RIGHT[1:])
# star: white outline + gold fill (vertical gradient approximated with two tones)
star = [sc(p) for p in STAR]
d.polygon(star, fill="white", outline="white")
cx, cy = sc((95, 38))
inner = [(cx + (x - cx) * 0.86, cy + (y - cy) * 0.86) for x, y in star]
d.polygon(inner, fill=(250, 190, 40, 255))
img = img.resize((512, 512), Image.LANCZOS)
img.save(os.path.join(OUT, "logo-512.png"))
img.save(os.path.join(OUT, "favicon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("done")
