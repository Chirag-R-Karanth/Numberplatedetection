"""Regenerate original synthetic test scenes and raster template bank.
Runs on Linux with DejaVu, Liberation and Noto Sans fonts installed.
No downloaded images or vehicle identities are used.
"""
import csv
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"python"))
from anpr import normalize

FONTS = Path("/usr/share/fonts/truetype")
TEMPLATES = [
    FONTS/"dejavu/DejaVuSans-Bold.ttf",
    FONTS/"liberation/LiberationSans-Bold.ttf",
    FONTS/"liberation/LiberationSans-Regular.ttf",
    FONTS/"dejavu/DejaVuSansMono-Bold.ttf",
    FONTS/"noto/NotoSans-Regular.ttf",
]
CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def bank():
    with (ROOT/"shared/templates.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["label", "font", "bits"])
        for path in TEMPLATES:
            font = ImageFont.truetype(str(path), 64)
            for ch in CHARS:
                tile = Image.new("L", (100, 100))
                ImageDraw.Draw(tile).text((10, 0), ch, fill=255, font=font)
                glyph = normalize(np.array(tile) >= 128)
                writer.writerow([ch, path.stem, "".join("1" if v else "0" for v in glyph.ravel())])


def scene(text, exposure, seed, name):
    w, h = 600, 340
    im = Image.new("RGB", (w,h), "#313d48")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 230,w,h), fill="#353a40")
    d.rounded_rectangle((105, 96,495,315), radius=37, fill="#19252e")
    d.rounded_rectangle((125, 75,475,272), radius=49, fill="#526775", outline="#7a8c96",width=3)
    d.polygon([(170,81),(430,81),(466,156),(134,156)],fill="#233945")
    d.line((169,82,430,82),fill="#748a98",width=3)
    d.rounded_rectangle((122,155,478,266),radius=26,fill="#425765")
    d.rounded_rectangle((145,179,224,202),radius=6,fill="#9aa8ae")
    d.rounded_rectangle((376,179,455,202),radius=6,fill="#9aa8ae")
    d.rounded_rectangle((212,203,388,264),radius=8,fill="#17252d")
    for y in range(208,260,8):
        d.line((220,y,380,y),fill="#344750",width=2)
    d.rounded_rectangle((139,266,461,288),radius=8,fill="#2c3e49")
    if text:
        box = (180,217,420,268)
        d.rectangle((box[0],box[1],box[2]-1,box[3]-1), fill="#f4f3e8")
        font = ImageFont.truetype(str(FONTS/"noto/NotoSans-Bold.ttf"), 34)
        widths = [font.getlength(c) for c in text]
        gap = (box[2]-box[0]-20-sum(widths))/(len(text)-1)
        x = box[0]+10
        for ch, width in zip(text,widths):
            d.text((int(x), box[1]+1),ch,font=font, fill="#15191c")
            x += width+gap
    else:
        box = ("","","","")
    a=np.asarray(im.filter(ImageFilter.GaussianBlur(.45)),dtype=float)
    rng=np.random.default_rng(seed)
    a=np.clip(a*exposure + rng.normal(0,1.3 if exposure>.5 else 1.0,a.shape),0,255).astype(np.uint8)
    Image.fromarray(a).quantize(colors=64).save(ROOT/"shared/fixtures"/name)
    return (name,text,*box)


if __name__=="__main__":
    bank()
    rows=[scene("KA05KE1234",1.0,17,"day.png"),
          scene("MH12AB5678",.34,29,"night.png"),
          scene("DL08CP2046",.72,33,"overcast.png"),
          scene("",1.0,41,"negative.png")]
    with (ROOT/"shared/fixtures/manifest.csv").open("w",newline="") as f:
        wr=csv.writer(f); wr.writerow(["file","expected","x0","y0","x1","y1"]); wr.writerows(rows)
