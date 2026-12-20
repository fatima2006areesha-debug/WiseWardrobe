"""Basic computer vision: dominant colour (K-Means in numpy) + keyword based category guess."""
import colorsys
import numpy as np
from PIL import Image

def dominant_color(img, k=4):
    im = img.convert("RGBA"); im.thumbnail((120, 120))
    a = np.array(im).astype(float); h, w = a.shape[:2]
    alpha = a[:, :, 3] > 128
    rgb = a[:, :, :3]
    # estimate plain background from the border; remove pixels close to it
    m = max(2, int(min(h, w) * 0.08))
    border = np.concatenate([rgb[:m].reshape(-1, 3), rgb[-m:].reshape(-1, 3), rgb[:, :m].reshape(-1, 3), rgb[:, -m:].reshape(-1, 3)])
    keep = alpha.copy()
    if border.std(axis=0).mean() < 28:
        bgc = np.median(border, axis=0)
        keep &= np.sqrt(((rgb - bgc) ** 2).sum(2)) > 55
    # focus on the centre of the picture
    cy, cx = int(h * .12), int(w * .12)
    cm = np.zeros_like(keep); cm[cy:h - cy, cx:w - cx] = True
    px = rgb[keep & cm]
    if len(px) < 40: px = rgb[alpha]
    if len(px) == 0: return "#888888"
    rng = np.random.default_rng(1)
    cent = px[rng.choice(len(px), min(k, len(px)), replace=False)]
    for _ in range(12):
        lab = np.argmin(((px[:, None] - cent[None]) ** 2).sum(2), axis=1)
        for i in range(len(cent)):
            if (lab == i).any(): cent[i] = px[lab == i].mean(0)
    big = np.bincount(lab, minlength=len(cent)).argmax()
    r, g, b = [int(x) for x in cent[big]]
    return "#%02x%02x%02x" % (r, g, b)

def legacy_family(hexv):  # old rule, only used to tell which items were never corrected by hand
    r, g, b = [int(hexv[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    h, s, v = colorsys.rgb_to_hsv(r, g, b); h *= 360
    if v < 0.2: return "black"
    if s < 0.15: return "white" if v > 0.8 else "grey"
    if 15 <= h < 60 and s < 0.42 and v > 0.65: return "beige"
    if 12 <= h < 50 and v < 0.62: return "brown"
    if h < 12 or h >= 340: return "pink" if (s < 0.5 and v > 0.7) else "red"
    if h < 42: return "orange"
    if h < 70: return "yellow"
    if h < 170: return "green"
    if h < 255: return "navy" if v < 0.4 else "blue"
    if h < 290: return "purple"
    return "pink"

def color_family(hexv):
    r, g, b = [int(hexv[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    h, s, v = colorsys.rgb_to_hsv(r, g, b); h *= 360
    if v < 0.10: return "black"
    if s < 0.15: return "white" if v > 0.8 else ("black" if v < 0.22 else "grey")
    if v < 0.30 and s < 0.25: return "black"          # charcoal / near-black
    if (h < 12 or h >= 345) and v < 0.55 and s < 0.62: return "brown"   # dark reddish brown
    if 15 <= h < 60 and s < 0.42 and v > 0.65: return "beige"
    if 12 <= h < 50 and v < 0.62: return "brown"
    if h < 12 or h >= 345: return "pink" if (s < 0.5 and v > 0.7) else "red"
    if h < 42: return "orange"
    if h < 70: return "yellow"
    if h < 170: return "green"
    if h < 255: return "navy" if v < 0.4 else "blue"
    if h < 300: return "purple"
    return "pink"

KEYWORDS = [("sunglass", "Sunglasses"), ("glasses", "Sunglasses"), ("shades", "Sunglasses"), ("cap", "Cap"), ("hat", "Cap"),
    ("bracelet", "Bracelet"), ("bangle", "Bracelet"), ("necklace", "Necklace"), ("earring", "Earrings"), ("ring", "Ring"),
    ("belt", "Belt"), ("watch", "Watch"), ("jewel", "Jewellery"), ("hijab", "Hijab"), ("scarf", "Hijab"), ("dupatta", "Dupatta"),
    ("sneaker", "Sneakers"), ("shoe", "Sneakers"), ("heel", "Heels"), ("sandal", "Sandals"), ("bag", "Handbag"), ("purse", "Handbag"),
    ("backpack", "Backpack"), ("trouser", "Trouser"), ("jean", "Jeans"), ("pant", "Trouser"), ("skirt", "Skirt"), ("shalwar", "Shalwar"),
    ("kurta", "Kurta"), ("blouse", "Blouse"), ("tee", "T-Shirt"), ("shirt", "Shirt"), ("top", "Shirt"), ("abaya", "Abaya"),
    ("dress", "Dress"), ("jacket", "Jacket"), ("coat", "Coat")]

def guess_category(filename, img=None):
    low = filename.lower()
    for key, name in KEYWORDS:
        if key in low: return name
    return "Unsorted"   # unknown: the user confirms on the review page
