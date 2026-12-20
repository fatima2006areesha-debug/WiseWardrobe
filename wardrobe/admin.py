from django.contrib import admin
from . import models
for m in (models.Category, models.Occasion, models.ColorRule, models.WardrobeItem, models.Outfit, models.Feedback):
    admin.site.register(m)
