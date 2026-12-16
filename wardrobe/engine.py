"""Recommendation engine (occasion + colour rules + text parsing) and collage preview."""
import random, re
from itertools import combinations
from django.core.files.base import ContentFile
from io import BytesIO
from PIL import Image, ImageDraw
from .models import Occasion, ColorRule, Outfit, OutfitItem

NEUTRAL = {"black", "white", "grey", "beige", "navy"}
FAMILIES = ["black", "white", "grey", "beige", "navy", "brown", "red", "pink", "orange", "yellow", "green", "blue", "purple"]

def eff(i):  # item formality: user's value if changed, else the category default
    return i.formality if i.formality != 3 else i.category.formality

def rules():
    d = {}
    for r in ColorRule.objects.all(): d[(r.family_a, r.family_b)] = d[(r.family_b, r.family_a)] = r.score
    return d

def pair_score(a, b, R):
    if (a, b) in R: return R[(a, b)]
    if a == b: return 78
    if a in NEUTRAL or b in NEUTRAL: return 85
    return 50

def detect_occasion(text, chosen):
    if chosen: return chosen
    t = text.lower()
    for o in Occasion.objects.all():
        if any(k.strip() and k.strip() in t for k in o.keywords.split(",")): return o
    return Occasion.objects.filter(name="Casual").first() or Occasion.objects.first()

def parse_colors(text):
    t = text.lower()
    wanted = [f for f in FAMILIES if re.search(rf"\b{f}\b", t)]
    strict = bool(re.search(r"\b(all|only|full|complete|completely|head to toe)\b", t))
    return wanted, strict

def score_set(items, occ, wanted, R):
    fams = [i.color_family for i in items]
    pairs = [pair_score(a, b, R) for a, b in combinations(fams, 2)] or [75]
    s = sum(pairs) / len(pairs)
    if sum(i.pattern == "printed" for i in items) > 1: s -= 10
    s -= sum(abs(eff(i) - occ.formality) for i in items) / len(items) * 14
    if wanted:
        s += 10 * sum(f in wanted for f in fams)
        s -= 12 * sum(f not in wanted and f not in NEUTRAL for f in fams)
    return max(0, min(100, round(s)))

def generate(user, occasion, text, exclude=()):
    """Returns (outfit_or_None, [warnings])."""
    occ = detect_occasion(text, occasion); R = rules(); wanted, strict = parse_colors(text)
    by = {}
    for i in user.items.select_related("category"): by.setdefault(i.category.slot, []).append(i)
    by.pop("none", None); warn = []
    for slot in list(by):
        lst = by[slot]
        close = [i for i in lst if abs(eff(i) - occ.formality) <= 2]
        lst = close or lst
        if strict and wanted:
            col = [i for i in lst if i.color_family in wanted]
            if col: lst = col
            elif slot in ("top", "bottom", "dress"): warn.append(f"No {'/'.join(wanted)} {slot} found, so I used another colour.")
            else: lst = []; warn.append(f"No {'/'.join(wanted)} {slot} in your wardrobe, so I left it out.")
        by[slot] = lst
    has_base = (by.get("top") and by.get("bottom")) or by.get("dress")
    if not has_base:
        return None, ["You need at least a top + bottom (or a dress) in your wardrobe (and categories set) to build an outfit."]
    for slot, label in (("shoes", "shoes"), ("bag", "a bag")):
        if not by.get(slot): warn.append(f"No suitable {label} found for this request, so the look is incomplete.")
    best, seen = None, set(exclude)
    for _ in range(120):
        use_dress = by.get("dress") and (not (by.get("top") and by.get("bottom")) or random.random() < .3)
        pick = {"dress": random.choice(by["dress"])} if use_dress else {"top": random.choice(by["top"]), "bottom": random.choice(by["bottom"])}
        for slot in ("shoes", "bag", "accessory", "hijab"):
            if by.get(slot) and (slot != "accessory" or random.random() < .6): pick[slot] = random.choice(by[slot])
        if by.get("outer") and (occ.formality >= 4 or random.random() < .3): pick["outer"] = random.choice(by["outer"])
        sig = frozenset(i.id for i in pick.values())
        if sig in seen: continue
        seen.add(sig)
        sc = score_set(list(pick.values()), occ, wanted, R)
        if not best or sc > best[0]: best = (sc, pick)
    if not best: return None, ["No more new combinations - add more clothes or change the request."]
    sc, pick = best
    out = Outfit.objects.create(user=user, occasion=occ, request_text=text[:200], match_score=sc, name=f"{occ.name} look")
    for slot, it in pick.items(): OutfitItem.objects.create(outfit=out, item=it, slot_type=slot)
    try: make_collage(out)
    except Exception: pass
    return out, warn

def make_collage(out):
    parts = list(out.parts.select_related("item"))
    n = len(parts); cols = 2 if n <= 4 else 3; rows = -(-n // cols)
    W, pad, head = 1000, 30, 110
    cell = (W - pad * (cols + 1)) // cols; H = head + pad + rows * (cell + pad + 28)
    img = Image.new("RGB", (W, H), "#f7ece3"); d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, head], fill="#5e0f2b")
    d.text((pad, 40), f"WiseWardrobe  |  {out.name}  |  Match {out.match_score}%", fill="#f1d9a0")
    for k, p in enumerate(parts):
        x = pad + (k % cols) * (cell + pad); y = head + pad + (k // cols) * (cell + pad + 28)
        d.rounded_rectangle([x, y, x + cell, y + cell], 18, fill="white", outline="#c9a24b", width=3)
        try:
            im = Image.open(p.item.image.path).convert("RGBA"); im.thumbnail((cell - 30, cell - 30))
            img.paste(im, (x + (cell - im.width) // 2, y + (cell - im.height) // 2), im)
        except Exception: pass
        d.text((x + 6, y + cell + 8), p.slot_type.upper() + ": " + p.item.name[:28], fill="#5e0f2b")
    buf = BytesIO(); img.save(buf, "JPEG", quality=88)
    out.preview.save(f"outfit_{out.id}.jpg", ContentFile(buf.getvalue()), save=True)
