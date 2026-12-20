from django.conf import settings
from django.db import models

SLOTS = [("top", "Top"), ("bottom", "Bottom"), ("dress", "Dress / Abaya"), ("outer", "Jacket / Coat"),
         ("shoes", "Shoes"), ("bag", "Bag"), ("accessory", "Accessory"), ("hijab", "Hijab / Dupatta"), ("none", "Unsorted")]

class Category(models.Model):
    name = models.CharField(max_length=40, unique=True)
    slot = models.CharField(max_length=12, choices=SLOTS)
    formality = models.PositiveSmallIntegerField(default=3)
    class Meta: verbose_name_plural = "categories"; ordering = ["slot", "name"]
    def __str__(self): return self.name

class Occasion(models.Model):
    name = models.CharField(max_length=40, unique=True)
    formality = models.PositiveSmallIntegerField(default=3, help_text="1 = very casual ... 5 = very formal")
    keywords = models.CharField(max_length=200, blank=True, help_text="comma separated words used in text requests")
    def __str__(self): return self.name

class ColorRule(models.Model):
    family_a = models.CharField(max_length=20)
    family_b = models.CharField(max_length=20)
    score = models.PositiveSmallIntegerField(default=70, help_text="0-100")
    def __str__(self): return f"{self.family_a} + {self.family_b} = {self.score}"

class WardrobeItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="items")
    name = models.CharField(max_length=80)
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    image = models.ImageField(upload_to="items/")
    color_hex = models.CharField(max_length=7, default="#888888")
    color_family = models.CharField(max_length=20, default="grey")
    pattern = models.CharField(max_length=10, default="plain", choices=[("plain", "Plain"), ("printed", "Printed")])
    season = models.CharField(max_length=10, default="all", choices=[("all", "All seasons"), ("summer", "Summer"), ("winter", "Winter")])
    formality = models.PositiveSmallIntegerField(default=3)
    date_added = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-date_added"]
    def __str__(self): return self.name

class Outfit(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="outfits")
    occasion = models.ForeignKey(Occasion, on_delete=models.SET_NULL, null=True)
    request_text = models.CharField(max_length=200, blank=True)
    name = models.CharField(max_length=80)
    match_score = models.PositiveSmallIntegerField(default=0)
    preview = models.ImageField(upload_to="outfits/", blank=True)
    is_saved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: ordering = ["-created_at"]
    def __str__(self): return self.name

class OutfitItem(models.Model):
    outfit = models.ForeignKey(Outfit, on_delete=models.CASCADE, related_name="parts")
    item = models.ForeignKey(WardrobeItem, on_delete=models.CASCADE)
    slot_type = models.CharField(max_length=12)

class Feedback(models.Model):
    outfit = models.ForeignKey(Outfit, on_delete=models.CASCADE, related_name="feedback")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    rating = models.PositiveSmallIntegerField()
    comment = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
