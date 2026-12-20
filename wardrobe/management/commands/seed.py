from django.core.management.base import BaseCommand
from wardrobe.models import Category, Occasion, ColorRule

CATS = [("Shirt", "top", 3), ("T-Shirt", "top", 1), ("Kurta", "top", 3), ("Blouse", "top", 3), ("Trouser", "bottom", 3), ("Jeans", "bottom", 1),
    ("Skirt", "bottom", 2), ("Shalwar", "bottom", 3), ("Dress", "dress", 4), ("Abaya", "dress", 4), ("Jacket", "outer", 2), ("Coat", "outer", 4),
    ("Heels", "shoes", 4), ("Sandals", "shoes", 2), ("Sneakers", "shoes", 1), ("Handbag", "bag", 3), ("Backpack", "bag", 1),
    ("Watch", "accessory", 3), ("Jewellery", "accessory", 4), ("Sunglasses", "accessory", 1), ("Cap", "accessory", 1), ("Bracelet", "accessory", 3),
    ("Necklace", "accessory", 4), ("Earrings", "accessory", 4), ("Ring", "accessory", 3), ("Belt", "accessory", 3),
    ("Hijab", "hijab", 3), ("Dupatta", "hijab", 3), ("Unsorted", "none", 3)]
OCC = [("University", 2, "university,uni,class,college,campus"), ("Casual", 1, "casual,outing,simple,daily,walk,shopping"),
    ("Party", 4, "party,dinner,birthday,night"), ("Wedding", 5, "wedding,shaadi,mehndi,barat,walima"),
    ("Interview", 4, "interview,job,office,work"), ("Formal", 5, "formal,meeting,presentation,seminar")]
RULES = [("navy", "beige", 95), ("black", "white", 95), ("red", "black", 92), ("red", "white", 88), ("blue", "beige", 90),
    ("green", "beige", 88), ("pink", "grey", 88), ("purple", "grey", 85), ("yellow", "navy", 88), ("brown", "beige", 92),
    ("orange", "blue", 80), ("red", "green", 35), ("pink", "orange", 35), ("red", "pink", 45), ("purple", "orange", 40),
    ("green", "blue", 55), ("yellow", "purple", 70), ("red", "navy", 70)]

class Command(BaseCommand):
    help = "Load categories, occasions and colour rules"
    def handle(self, *a, **k):
        for n, s, f in CATS: Category.objects.update_or_create(name=n, defaults={"slot": s, "formality": f})
        for n, f, kw in OCC: Occasion.objects.get_or_create(name=n, defaults={"formality": f, "keywords": kw})
        if not ColorRule.objects.exists():
            for a_, b_, s in RULES: ColorRule.objects.create(family_a=a_, family_b=b_, score=s)
        self.stdout.write("Reference data ready.")
