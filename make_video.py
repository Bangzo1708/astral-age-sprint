#!/usr/bin/env python3
"""Astral Age Sprint - one minute (36s) of 80s New Age star magic.

Generates every visual and sound from scratch: Pillow renders eight
vertical scenes of a hooded traveller crossing a nebula, a small synth
writes an Am-F-C-G pad with sparkle arpeggios, and ffmpeg encodes the
result as H.264 + AAC video.mp4. Fully deterministic (fixed seeds).
"""
import math
import random
import struct
import subprocess
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
W, H = 540, 960
FPS = 12
SCENE_SECONDS = 4.5
SCENES = 8
DURATION = SCENE_SECONDS * SCENES  # 36 seconds

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"

# Palette: deep-space indigo, nebula violet/teal, chrome silver,
# sigil gold, scarf magenta. High contrast so stills read small.
INDIGO = (16, 10, 46)
VIOLET = (88, 28, 135)
TEAL = (0, 190, 200)
CYAN = (120, 240, 255)
MAGENTA = (255, 45, 170)
GOLD = (255, 205, 80)
CHROME = (225, 235, 245)
ROBE = (8, 70, 84)
HOOD = (10, 14, 44)
FACE = (4, 4, 18)


def font(path, size):
    return ImageFont.truetype(path, size)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def background(top, bottom, nebula_colors, seed):
    """Vertical gradient sky with soft nebula clouds and stars."""
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        c = lerp(top, bottom, y / H)
        for x in range(0, W, 4):
            for dx in range(4):
                if x + dx < W:
                    px[x + dx, y] = c
    rng = random.Random(seed)
    cloud = Image.new("RGB", (W, H), (0, 0, 0))
    cd = ImageDraw.Draw(cloud)
    for i in range(26):
        cx, cy = rng.uniform(-80, W + 80), rng.uniform(-40, H)
        r = rng.uniform(60, 210)
        col = nebula_colors[i % len(nebula_colors)]
        cd.ellipse([cx - r, cy - r * 0.55, cx + r, cy + r * 0.55], fill=col)
    cloud = cloud.filter(ImageFilter.GaussianBlur(46))
    img = Image.blend(img, Image.blend(img, cloud, 0.85), 0.55)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(240):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        r = rng.choice([1, 1, 1, 2, 2, 3])
        a = rng.randint(90, 255)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))
        if r == 3:  # four-point sparkle on the brightest stars
            d.line([x - 9, y, x + 9, y], fill=(200, 240, 255, 160), width=2)
            d.line([x, y - 9, x, y + 9], fill=(200, 240, 255, 160), width=2)
    return img


def glow(img, cx, cy, r, color, alpha=150):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(r * 0.55))
    img.paste(Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB"), (0, 0))
    return img


def chrome_ring(d, cx, cy, r, width=14):
    """Concentric chrome portal ring with cyan/magenta rim light."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(90, 100, 130), width=width + 8)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=CHROME, width=width)
    d.arc([cx - r, cy - r, cx + r, cy + r], start=115, end=305, fill=CYAN, width=5)
    d.arc([cx - r, cy - r, cx + r, cy + r], start=-55, end=95, fill=MAGENTA, width=5)
    d.ellipse([cx - r + width, cy - r + width, cx + r - width, cy + r - width],
              outline=(150, 220, 255), width=3)


def sigil(d, cx, cy, r, color=GOLD, width=5):
    """Glowing geometric sigil: ring, triangle, cross spokes, nodes."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=width)
    d.ellipse([cx - r * 0.72, cy - r * 0.72, cx + r * 0.72, cy + r * 0.72],
              outline=color, width=max(2, width - 2))
    pts = []
    for k in range(3):
        ang = -math.pi / 2 + k * 2 * math.pi / 3
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    d.polygon(pts, outline=color, width=width)
    for k in range(6):
        ang = k * math.pi / 3 + 0.26
        x2, y2 = cx + r * 1.22 * math.cos(ang), cy + r * 1.22 * math.sin(ang)
        d.line([cx + r * 0.72 * math.cos(ang), cy + r * 0.72 * math.sin(ang), x2, y2],
               fill=color, width=max(2, width - 2))
        d.ellipse([x2 - 6, y2 - 6, x2 + 6, y2 + 6], fill=color)
    d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(255, 255, 255))


def traveller(d, cx, base_y, height):
    """The hooded traveller: dark hood, teal robe, magenta scarf,
    gold staff with a glowing orb, star eyes in a shadow face.
    Same silhouette in every scene so the viewer remembers them."""
    s = height / 400.0
    head_r = 52 * s
    head_cy = base_y - height + head_r + 6 * s
    # staff behind the body, orb high beside the hood
    staff_x = cx + 92 * s
    d.line([staff_x, base_y - 6 * s, staff_x - 14 * s, head_cy - 66 * s],
           fill=(150, 105, 40), width=max(3, int(9 * s)))
    orb_x, orb_y, orb_r = staff_x - 16 * s, head_cy - 84 * s, 30 * s
    d.ellipse([orb_x - orb_r, orb_y - orb_r, orb_x + orb_r, orb_y + orb_r],
              fill=CYAN, outline=(255, 255, 255), width=max(2, int(4 * s)))
    d.ellipse([orb_x - orb_r * 0.45, orb_y - orb_r * 0.55,
               orb_x + orb_r * 0.1, orb_y - orb_r * 0.05], fill=(255, 255, 255))
    # flowing robe
    robe = [(cx - 30 * s, head_cy + 30 * s), (cx + 34 * s, head_cy + 30 * s),
            (cx + 86 * s, base_y), (cx + 30 * s, base_y - 16 * s),
            (cx - 6 * s, base_y), (cx - 52 * s, base_y - 20 * s),
            (cx - 92 * s, base_y)]
    d.polygon(robe, fill=ROBE, outline=(0, 230, 230), width=max(2, int(4 * s)))
    d.polygon([(cx - 30 * s, head_cy + 30 * s), (cx + 6 * s, head_cy + 30 * s),
               (cx - 6 * s, base_y), (cx - 92 * s, base_y)], fill=(6, 48, 62))
    # gold belt + chest sigil
    belt_y = head_cy + 128 * s
    d.line([cx - 52 * s, belt_y, cx + 56 * s, belt_y - 8 * s], fill=GOLD,
           width=max(3, int(10 * s)))
    sigil(d, cx + 2 * s, head_cy + 82 * s, 26 * s, color=GOLD, width=max(2, int(4 * s)))
    # magenta scarf streaming sideways
    d.polygon([(cx - 34 * s, head_cy + 34 * s), (cx + 40 * s, head_cy + 26 * s),
               (cx + 44 * s, head_cy + 52 * s), (cx - 30 * s, head_cy + 60 * s)],
              fill=MAGENTA)
    d.polygon([(cx - 34 * s, head_cy + 40 * s), (cx - 138 * s, head_cy + 78 * s),
               (cx - 122 * s, head_cy + 112 * s), (cx - 30 * s, head_cy + 62 * s)],
              fill=(205, 25, 130))
    # hood: big dark cowl with teal rim
    hood = [(cx - head_r - 16 * s, head_cy + 52 * s),
            (cx - head_r - 6 * s, head_cy - head_r * 0.55),
            (cx, head_cy - head_r - 34 * s),
            (cx + head_r + 10 * s, head_cy - head_r * 0.5),
            (cx + head_r + 14 * s, head_cy + 52 * s),
            (cx + 30 * s, head_cy + 34 * s), (cx - 32 * s, head_cy + 34 * s)]
    d.polygon(hood, fill=HOOD, outline=TEAL, width=max(2, int(5 * s)))
    # shadow face with two star eyes
    d.ellipse([cx - head_r * 0.68, head_cy - head_r * 0.78,
               cx + head_r * 0.68, head_cy + head_r * 0.72], fill=FACE)
    for ex in (-0.3, 0.3):
        x, y = cx + ex * head_r, head_cy - head_r * 0.08
        r = max(3.0, 7 * s)
        d.polygon([(x, y - r * 1.7), (x + r * 0.45, y - r * 0.45), (x + r * 1.7, y),
                   (x + r * 0.45, y + r * 0.45), (x, y + r * 1.7),
                   (x - r * 0.45, y + r * 0.45), (x - r * 1.7, y),
                   (x - r * 0.45, y - r * 0.45)], fill=(255, 240, 180))
    return orb_x, orb_y


def chrome_text(d, cx, y, text, size, serif=False):
    """Big chrome-gradient title with magenta/cyan offset shadows."""
    f = font(FONT_SERIF if serif else FONT_BOLD, size)
    box = d.textbbox((0, 0), text, font=f)
    x = cx - (box[2] - box[0]) / 2 - box[0]
    d.text((x + 4, y + 4), text, font=f, fill=MAGENTA)
    d.text((x - 4, y - 3), text, font=f, fill=(0, 160, 200))
    d.text((x, y), text, font=f, fill=(245, 250, 255),
           stroke_width=2, stroke_fill=(40, 30, 90))
    return box[3] - box[1]


def grid_horizon(d, horizon_y):
    """80s synthwave perspective grid floor."""
    for i in range(-8, 9):
        d.line([W / 2 + i * 26, horizon_y, W / 2 + i * 130, H],
               fill=(255, 45, 170, 170), width=3)
    y = horizon_y
    step = 10
    while y < H:
        d.line([0, y, W, y], fill=(0, 220, 255, 150), width=3)
        y += step
        step = int(step * 1.45)


def vignette_and_grain(img, seed):
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([-W * 0.45, -H * 0.28, W * 1.45, H * 1.28], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(90))
    dark = Image.new("RGB", (W, H), (2, 0, 14))
    img = Image.composite(img, dark, mask)
    rng = random.Random(seed + 777)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(900):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        v = rng.randint(0, 255)
        d.point((x, y), fill=(v, v, v, 26))
    return img


# ---------------------------------------------------------------- scenes
def scene1():
    img = background((24, 6, 64), (4, 30, 66), [(90, 20, 140), (0, 90, 130), (150, 20, 110)], 11)
    img = glow(img, 270, 430, 230, (0, 150, 220), 120)
    d = ImageDraw.Draw(img, "RGBA")
    chrome_ring(d, 270, 430, 205, width=16)
    sigil(d, 270, 430, 128, color=(255, 220, 130), width=4)
    grid_horizon(d, 800)
    traveller(d, 258, 880, 470)
    chrome_text(d, 270, 56, "ASTRAL", 86, serif=True)
    chrome_text(d, 270, 148, "AGE", 86, serif=True)
    return vignette_and_grain(img, 11)


def scene2():
    img = background((8, 24, 72), (52, 8, 84), [(0, 110, 150), (110, 30, 160)], 22)
    img = glow(img, 270, 420, 200, (140, 60, 255), 110)
    d = ImageDraw.Draw(img, "RGBA")
    # floating chrome pyramid, faceted
    apex, left, right, base_c = (270, 190), (80, 560), (460, 560), (270, 640)
    d.polygon([apex, left, base_c], fill=(150, 180, 215), outline=CHROME, width=4)
    d.polygon([apex, base_c, right], fill=(70, 95, 150), outline=CHROME, width=4)
    d.polygon([apex, (205, 560), base_c], fill=(205, 230, 250))
    d.line([apex, (270, 640)], fill=CYAN, width=4)
    for t in (0.35, 0.55, 0.75):  # chrome strata lines
        y = 190 + (560 - 190) * t
        half = 190 * t
        d.line([270 - half, y, 270 + half, y], fill=(240, 250, 255), width=3)
    sigil(d, 270, 120, 62, color=GOLD, width=6)
    # levitating chrome spheres + shards
    for cx, cy, r in [(86, 250, 30), (458, 300, 24), (110, 700, 20), (440, 720, 34)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(170, 200, 230),
                   outline=CHROME, width=3)
        d.ellipse([cx - r * 0.5, cy - r * 0.6, cx, cy - r * 0.1], fill=(255, 255, 255))
    traveller(d, 270, 920, 300)
    chrome_text(d, 270, 838, "CHROME PYRAMID", 40)
    return vignette_and_grain(img, 22)


def scene3():
    img = background((6, 10, 58), (10, 60, 80), [(60, 20, 130), (0, 120, 140)], 33)
    img = glow(img, 360, 240, 190, (255, 220, 160), 130)
    d = ImageDraw.Draw(img, "RGBA")
    # huge ringed moon
    d.ellipse([190, 70, 530, 410], fill=(240, 235, 210), outline=GOLD, width=5)
    for cx, cy, r in [(300, 180, 34), (420, 300, 26), (350, 330, 18), (455, 165, 20)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(205, 198, 175))
    d.arc([120, 150, 600, 400], start=15, end=165, fill=CYAN, width=8)
    d.arc([120, 150, 600, 400], start=195, end=345, fill=MAGENTA, width=8)
    # staircase of light climbing to the moon
    for i in range(9):
        x = 60 + i * 44
        y = 880 - i * 52
        d.rectangle([x, y, x + 120, y + 20], fill=(255, 230, 160),
                    outline=GOLD, width=3)
        d.rectangle([x, y + 20, x + 120, y + 34], fill=(120, 80, 200, 160))
    traveller(d, 250, 640, 330)
    sigil(d, 105, 150, 52, color=CYAN, width=5)
    chrome_text(d, 270, 884, "STAIRS OF LIGHT", 42)
    return vignette_and_grain(img, 33)


def scene4():
    img = background((20, 4, 70), (0, 46, 84), [(140, 30, 150), (0, 130, 160), (200, 60, 40)], 44)
    img = glow(img, 270, 470, 220, (255, 120, 60), 80)
    d = ImageDraw.Draw(img, "RGBA")
    # crystal star-whale sailing the nebula
    body = [(60, 520), (130, 420), (300, 380), (440, 430), (500, 500),
            (430, 580), (260, 620), (120, 590)]
    d.polygon(body, fill=(40, 130, 190), outline=CHROME, width=5)
    d.polygon([(60, 520), (130, 420), (300, 380), (260, 620), (120, 590)],
              fill=(70, 175, 220))
    d.polygon([(500, 500), (545, 400), (520, 520), (548, 610)], fill=(30, 100, 170),
              outline=CYAN, width=4)  # tail fluke
    d.polygon([(250, 600), (330, 600), (300, 700)], fill=(30, 100, 170),
              outline=CYAN, width=4)  # fin
    for x in (170, 250, 330, 405):  # chrome bands
        d.arc([x - 55, 385, x + 55, 625], start=300, end=60, fill=CHROME, width=6)
    for cx, cy in [(190, 480), (280, 450), (360, 490), (240, 540), (330, 550)]:
        sigil(d, cx, cy, 24, color=(255, 240, 190), width=3)
    d.ellipse([105, 475, 145, 515], fill=(255, 255, 255))
    d.ellipse([118, 486, 138, 506], fill=(10, 10, 40))
    # traveller riding on its back, big enough to read in a still
    traveller(d, 292, 414, 278)
    chrome_ring(d, 105, 185, 74, width=10)
    sigil(d, 448, 150, 48, color=GOLD, width=5)
    chrome_text(d, 270, 800, "STAR WHALE", 56, serif=True)
    chrome_text(d, 270, 866, "OF THE NEBULA", 36)
    return vignette_and_grain(img, 44)


def scene5():
    img = background((4, 34, 54), (36, 6, 70), [(0, 140, 150), (120, 30, 170)], 55)
    d = ImageDraw.Draw(img, "RGBA")
    rng = random.Random(55)
    # crystal forest: tall faceted shards
    shards = [(40, 300, 90), (110, 180, 70), (180, 360, 60), (380, 220, 76),
              (455, 330, 88), (320, 420, 52), (70, 520, 56), (480, 560, 60)]
    cols = [(0, 200, 220), (150, 80, 255), (255, 90, 200), (80, 255, 210)]
    for i, (cx, top, half) in enumerate(shards):
        col = cols[i % len(cols)]
        d.polygon([(cx, top), (cx + half, 960), (cx, 960)], fill=col + (200,),
                  outline=(255, 255, 255), width=3)
        d.polygon([(cx, top), (cx, 960), (cx - half, 960)],
                  fill=tuple(int(c * 0.45) for c in col) + (220,),
                  outline=(255, 255, 255), width=3)
    for cx, cy, r in [(150, 140, 44), (395, 120, 54), (270, 230, 36)]:
        sigil(d, cx, cy, r, color=GOLD, width=5)
    img = glow(img, 270, 700, 170, (0, 220, 220), 90)
    d = ImageDraw.Draw(img, "RGBA")
    traveller(d, 270, 930, 380)
    chrome_text(d, 270, 48, "CRYSTAL WOOD", 48, serif=True)
    return vignette_and_grain(img, 55)


def scene6():
    img = background((30, 4, 60), (6, 20, 70), [(170, 30, 120), (40, 60, 180)], 66)
    img = glow(img, 270, 400, 240, (255, 180, 60), 120)
    d = ImageDraw.Draw(img, "RGBA")
    # colossal sigil gate between chrome pillars
    for x in (52, 440):
        d.rectangle([x, 210, x + 48, 900], fill=(120, 140, 180), outline=CHROME, width=4)
        d.rectangle([x - 10, 180, x + 58, 225], fill=GOLD, outline=CHROME, width=3)
        d.polygon([(x + 24, 90), (x + 58, 185), (x - 10, 185)], fill=(170, 200, 235),
                   outline=CHROME, width=3)
    chrome_ring(d, 270, 410, 185, width=18)
    sigil(d, 270, 410, 150, color=(255, 225, 140), width=7)
    grid_horizon(d, 820)
    traveller(d, 270, 940, 320)
    chrome_text(d, 270, 40, "THE SIGIL GATE", 46, serif=True)
    return vignette_and_grain(img, 66)


def scene7():
    img = background((10, 6, 54), (44, 10, 80), [(80, 40, 170), (0, 100, 160)], 77)
    d = ImageDraw.Draw(img, "RGBA")
    # constellation dragon winding across the sky
    pts = [(70, 760), (140, 640), (120, 520), (210, 440), (330, 460),
           (400, 360), (360, 250), (450, 180), (470, 90)]
    img = glow(img, 300, 430, 210, (120, 80, 255), 90)
    d = ImageDraw.Draw(img, "RGBA")
    d.line(pts, fill=(160, 230, 255), width=6)
    for i, (x, y) in enumerate(pts):
        r = 16 if i in (0, 4, 8) else 11
        d.polygon([(x, y - r * 1.8), (x + r * 0.45, y - r * 0.45), (x + r * 1.8, y),
                   (x + r * 0.45, y + r * 0.45), (x, y + r * 1.8),
                   (x - r * 0.45, y + r * 0.45), (x - r * 1.8, y),
                   (x - r * 0.45, y - r * 0.45)], fill=(255, 245, 200),
                  outline=GOLD, width=2)
    # dragon head at the top star: horns + eye
    hx, hy = pts[-1]
    d.polygon([(hx - 34, hy + 6), (hx - 78, hy - 52), (hx - 8, hy - 26)], fill=CYAN)
    d.polygon([(hx + 20, hy - 16), (hx + 44, hy - 72), (hx + 52, hy - 6)], fill=MAGENTA)
    d.ellipse([hx - 10, hy - 34, hx + 14, hy - 10], fill=(255, 255, 255))
    d.ellipse([hx - 3, hy - 28, hx + 8, hy - 16], fill=(20, 0, 40))
    # wing of light mid-body, two feather layers
    d.polygon([(330, 460), (485, 505), (415, 585), (355, 535)], fill=(255, 90, 200, 170),
              outline=MAGENTA, width=4)
    d.polygon([(345, 500), (460, 565), (395, 640), (360, 565)], fill=(160, 80, 255, 170),
              outline=CYAN, width=4)
    traveller(d, 150, 950, 300)
    sigil(d, 440, 770, 56, color=GOLD, width=5)
    chrome_text(d, 270, 40, "DRAGON OF STARS", 44, serif=True)
    return vignette_and_grain(img, 77)


def scene8():
    img = background((26, 6, 66), (2, 36, 70), [(120, 30, 160), (0, 140, 170), (190, 40, 120)], 88)
    img = glow(img, 270, 430, 250, (0, 190, 230), 120)
    d = ImageDraw.Draw(img, "RGBA")
    chrome_ring(d, 270, 430, 238, width=14)
    sigil(d, 270, 430, 205, color=(255, 220, 140, 170), width=4)
    # close-up: the traveller fills the frame, remembered
    traveller(d, 258, 1010, 760)
    chrome_text(d, 270, 52, "THE STAR", 62, serif=True)
    chrome_text(d, 270, 122, "REMEMBERS", 62, serif=True)
    return vignette_and_grain(img, 88)


SCENE_BUILDERS = [scene1, scene2, scene3, scene4, scene5, scene6, scene7, scene8]


def animate(base, scene_index, t):
    """Slow push-in plus rising sparkles so every shot truly moves."""
    inset_x = int(16 * t)
    inset_y = int(28 * t)
    frame = base.crop((inset_x, inset_y, W - inset_x, H - inset_y)).resize(
        (W, H), Image.LANCZOS)
    d = ImageDraw.Draw(frame, "RGBA")
    # one slow shooting star per shot, drifting down-left
    sx = W * 0.85 - t * W * 0.55
    sy = 90 + t * 260 + scene_index * 18
    d.line([sx, sy, sx + 90, sy - 42], fill=(255, 255, 255, 200), width=4)
    d.line([sx, sy, sx + 55, sy - 26], fill=(150, 240, 255, 160), width=7)
    d.ellipse([sx - 6, sy - 6, sx + 6, sy + 6], fill=(255, 255, 255, 255))
    rng = random.Random(1000 + scene_index)
    for _ in range(46):
        x0 = rng.uniform(0, W)
        speed = rng.uniform(40, 130)
        y = (rng.uniform(0, H) - t * speed * SCENE_SECONDS) % H
        x = x0 + 14 * math.sin(t * 6 + x0)
        r = rng.choice([2, 3, 4])
        col = rng.choice([(255, 240, 190), (150, 240, 255), (255, 160, 220)])
        d.polygon([(x, y - r * 2), (x + r * 0.5, y - r * 0.5), (x + r * 2, y),
                   (x + r * 0.5, y + r * 0.5), (x, y + r * 2),
                   (x - r * 0.5, y + r * 0.5), (x - r * 2, y),
                   (x - r * 0.5, y - r * 0.5)], fill=col + (215,))
    return frame


def synth_audio(path):
    """Am - F - C - G synth pad with a gentle sparkle arpeggio."""
    sr = 22050
    total = int(sr * DURATION)
    chords = [[110.00, 164.81, 261.63, 329.63],   # Am
              [87.31, 174.61, 261.63, 349.23],    # F
              [130.81, 196.00, 261.63, 392.00],   # C
              [98.00, 196.00, 293.66, 392.00]]    # G
    sparkle = [880.00, 1046.50, 1318.51, 1567.98, 1318.51, 1046.50]
    chord_len = DURATION / 8.0  # each chord lasts one scene
    samples = []
    for n in range(total):
        t = n / sr
        chord = chords[int(t // chord_len) % 4]
        local = (t % chord_len) / chord_len
        env = min(1.0, local * 5) * min(1.0, (1 - local) * 5 + 0.25)
        v = 0.0
        for f in chord:
            v += 0.16 * math.sin(2 * math.pi * f * t)
            v += 0.05 * math.sin(2 * math.pi * f * 2 * t + 0.4)
            v += 0.02 * math.sin(2 * math.pi * f * 3 * t + 0.9)
        v *= env
        # sparkle note every 0.75s, soft decay
        step = int(t / 0.75)
        note_t = t - step * 0.75
        f = sparkle[step % len(sparkle)]
        v += 0.07 * math.sin(2 * math.pi * f * t) * math.exp(-note_t * 4.5)
        # master fade in/out
        master = min(1.0, t / 1.2, (DURATION - t) / 1.6)
        v *= max(0.0, master)
        samples.append(max(-1.0, min(1.0, v)))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(b"".join(struct.pack("<h", int(s * 30000)) for s in samples))


def main():
    bases = [build() for build in SCENE_BUILDERS]
    audio_path = HERE / "_pad.wav"
    synth_audio(audio_path)
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-",
           "-i", str(audio_path),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium", "-c:a", "aac", "-b:a", "128k",
           "-shortest", str(HERE / "video.mp4")]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    frames_per_scene = int(FPS * SCENE_SECONDS)
    for idx, base in enumerate(bases):
        for f in range(frames_per_scene):
            frame = animate(base, idx, f / frames_per_scene)
            proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    proc.wait()
    audio_path.unlink(missing_ok=True)
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg failed with {proc.returncode}")
    print(f"wrote {HERE / 'video.mp4'} ({DURATION:.0f}s, {W}x{H})")


if __name__ == "__main__":
    main()
