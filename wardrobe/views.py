from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.files.base import ContentFile
from django.urls import reverse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from io import BytesIO
from PIL import Image
from . import vision, engine
from .models import WardrobeItem, Category, Occasion, Outfit, Feedback, ColorRule

MAX_MB = 8

def home(request): return render(request, "wardrobe/home.html")

def register(request):
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save()); return redirect("upload")
    return render(request, "wardrobe/register.html", {"form": form})

@login_required
def wardrobe(request):
    items = request.user.items.select_related("category")
    cat = request.GET.get("cat")
    if cat: items = items.filter(category__slot=cat)
    from .models import SLOTS
    return render(request, "wardrobe/wardrobe.html", {"items": items, "slots": SLOTS, "cat": cat})

@login_required
def upload(request):
    if request.method == "POST":
        made = 0; new_ids = []
        for f in request.FILES.getlist("images"):
            if f.size > MAX_MB * 1024 * 1024:
                messages.error(request, f"{f.name} is bigger than {MAX_MB} MB."); continue
            try:
                img = Image.open(f); img.verify(); f.seek(0); img = Image.open(f)
                img.load(); hexv = vision.dominant_color(img)
                cat = Category.objects.filter(name=vision.guess_category(f.name, img)).first() or Category.objects.first()
                img.thumbnail((900, 900)); buf = BytesIO()
                (img.convert("RGBA") if img.mode in ("RGBA", "P", "LA") else img.convert("RGB")).save(buf, "PNG" if img.mode in ("RGBA", "P", "LA") else "JPEG")
                ext = "png" if img.mode in ("RGBA", "P", "LA") else "jpg"
                it = WardrobeItem(user=request.user, name=f.name.rsplit(".", 1)[0][:60], category=cat, color_hex=hexv,
                                  color_family=vision.color_family(hexv))
                it.image.save(f"{request.user.id}_{f.name.rsplit('.',1)[0][:20]}.{ext}", ContentFile(buf.getvalue()), save=True)
                made += 1; new_ids.append(it.id)
            except Exception:
                messages.error(request, f"{f.name} is not a valid image.")
        if made:
            messages.success(request, f"{made} item(s) added. Please confirm category and colour below.")
            return redirect(reverse("review") + "?ids=" + ",".join(map(str, new_ids)))
        return redirect("wardrobe")
    return render(request, "wardrobe/upload.html")

@login_required
@require_POST
def recolor(request):
    n = 0
    for it in request.user.items.all():
        if vision.legacy_family(it.color_hex) == it.color_family:   # never corrected by hand
            new = vision.color_family(it.color_hex)
            if new != it.color_family: it.color_family = new; it.save(); n += 1
    messages.success(request, f"Re-checked colours: {n} item(s) updated. Items you fixed by hand were not touched.")
    return redirect("wardrobe")

@login_required
def review(request):
    ids = [int(x) for x in request.GET.get("ids", "").split(",") if x.isdigit()]
    items = request.user.items.filter(id__in=ids)
    if request.method == "POST":
        for it in items:
            c = Category.objects.filter(pk=request.POST.get(f"cat_{it.id}")).first()
            if c: it.category = c
            fam = request.POST.get(f"fam_{it.id}")
            if fam in engine.FAMILIES: it.color_family = fam
            it.save()
        messages.success(request, "Saved. Your wardrobe is updated."); return redirect("wardrobe")
    return render(request, "wardrobe/review.html", {"items": items, "cats": Category.objects.all(), "families": engine.FAMILIES})

@login_required
def item_edit(request, pk):
    it = get_object_or_404(WardrobeItem, pk=pk, user=request.user)
    if request.method == "POST":
        p = request.POST
        it.name = p.get("name", it.name)[:80]; it.category = get_object_or_404(Category, pk=p["category"])
        it.color_family = p.get("color_family", it.color_family)
        it.color_hex = p.get("color_hex", it.color_hex)[:7]
        it.pattern = p.get("pattern", "plain"); it.season = p.get("season", "all")
        it.formality = max(1, min(5, int(p.get("formality", 3)))); it.save()
        messages.success(request, "Item updated."); return redirect("wardrobe")
    return render(request, "wardrobe/item_edit.html", {"it": it, "cats": Category.objects.all(), "families": engine.FAMILIES})

@login_required
@require_POST
def item_delete(request, pk):
    get_object_or_404(WardrobeItem, pk=pk, user=request.user).delete()
    messages.success(request, "Item deleted."); return redirect("wardrobe")

@login_required
def stylist(request):
    if request.method == "POST":
        occ = Occasion.objects.filter(pk=request.POST.get("occasion") or 0).first()
        text = request.POST.get("text", "").strip()
        out, warn = engine.generate(request.user, occ, text)
        for w in warn: messages.warning(request, w)
        return redirect("outfit", pk=out.pk) if out else redirect("wardrobe")
    return render(request, "wardrobe/stylist.html", {"occasions": Occasion.objects.all()})

@login_required
def outfit_detail(request, pk):
    return render(request, "wardrobe/outfit.html", {"o": get_object_or_404(Outfit, pk=pk, user=request.user)})

@login_required
@require_POST
def outfit_another(request, pk):
    o = get_object_or_404(Outfit, pk=pk, user=request.user)
    old = [frozenset(x.item_id for x in p.parts.all()) for p in Outfit.objects.filter(user=request.user, request_text=o.request_text, occasion=o.occasion)]
    new, warn = engine.generate(request.user, o.occasion, o.request_text, exclude=old)
    for w in warn: messages.warning(request, w)
    return redirect("outfit", pk=(new or o).pk)

@login_required
@require_POST
def outfit_save(request, pk):
    o = get_object_or_404(Outfit, pk=pk, user=request.user); o.is_saved = not o.is_saved; o.save()
    messages.success(request, "Saved to favourites." if o.is_saved else "Removed from favourites.")
    return redirect("outfit", pk=pk)

@login_required
@require_POST
def outfit_rate(request, pk):
    o = get_object_or_404(Outfit, pk=pk, user=request.user)
    Feedback.objects.create(outfit=o, user=request.user, rating=max(1, min(5, int(request.POST.get("rating", 3)))), comment=request.POST.get("comment", "")[:200])
    messages.success(request, "Thanks for your feedback!"); return redirect("outfit", pk=pk)

@login_required
def saved(request):
    return render(request, "wardrobe/saved.html", {"outfits": request.user.outfits.filter(is_saved=True)})
