import shutil
import tempfile
from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from . import engine, vision
from .models import Category, Feedback, Occasion, Outfit, WardrobeItem

TEMP_MEDIA = tempfile.mkdtemp()


def make_image(color=(200, 30, 30), size=(120, 120), fmt="PNG"):
    buf = BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    return buf.getvalue()


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class BaseCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed", verbosity=0)
        User = get_user_model()
        cls.ayesha = User.objects.create_user("ayesha", password="Secret#123")
        cls.sana = User.objects.create_user("sana", password="Secret#123")

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def add_item(self, user, cat, family="black", name=None, formality=3, pattern="plain"):
        c = Category.objects.get(name=cat)
        it = WardrobeItem(user=user, name=name or f"{family} {cat}", category=c,
                          color_family=family, formality=formality, pattern=pattern)
        it.image.save("t.png", SimpleUploadedFile("t.png", make_image()), save=True)
        return it

    def basic_wardrobe(self, user, shoes=True, bag=True, family="black"):
        self.add_item(user, "Kurta", family)
        self.add_item(user, "Trouser", family)
        if shoes:
            self.add_item(user, "Sandals", family)
        if bag:
            self.add_item(user, "Handbag", family)

    def msgs(self, response):
        return [str(m) for m in get_messages(response.wsgi_request)]


class AuthTests(BaseCase):
    def test_register_creates_user_and_logs_in(self):
        r = self.client.post(reverse("register"), {"username": "newuser", "password1": "Pass#12345", "password2": "Pass#12345"})
        self.assertRedirects(r, reverse("upload"))
        self.assertTrue(get_user_model().objects.filter(username="newuser").exists())

    def test_login_valid(self):
        r = self.client.post(reverse("login"), {"username": "ayesha", "password": "Secret#123"})
        self.assertRedirects(r, reverse("wardrobe"))

    def test_login_wrong_password(self):
        r = self.client.post(reverse("login"), {"username": "ayesha", "password": "wrong"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Please enter a correct")

    def test_password_is_hashed(self):
        self.assertNotEqual(self.ayesha.password, "Secret#123")
        self.assertTrue(self.ayesha.password.startswith(("pbkdf2_", "argon2", "bcrypt")))

    def test_private_pages_redirect_anonymous(self):
        for name in ("wardrobe", "upload", "stylist", "saved"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302, name)
            self.assertIn("/login/", r["Location"])

    def test_admin_blocked_for_normal_user(self):
        self.client.login(username="ayesha", password="Secret#123")
        r = self.client.get("/admin/")
        self.assertEqual(r.status_code, 302)


class OwnershipTests(BaseCase):
    def test_other_user_cannot_edit_or_delete_item(self):
        it = self.add_item(self.ayesha, "Shirt")
        self.client.login(username="sana", password="Secret#123")
        self.assertEqual(self.client.get(reverse("item_edit", args=[it.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("item_delete", args=[it.pk])).status_code, 404)
        self.assertTrue(WardrobeItem.objects.filter(pk=it.pk).exists())

    def test_other_user_cannot_open_outfit(self):
        self.basic_wardrobe(self.ayesha)
        out, _ = engine.generate(self.ayesha, Occasion.objects.get(name="Casual"), "")
        self.client.login(username="sana", password="Secret#123")
        self.assertEqual(self.client.get(reverse("outfit", args=[out.pk])).status_code, 404)

    def test_delete_requires_post(self):
        it = self.add_item(self.ayesha, "Shirt")
        self.client.login(username="ayesha", password="Secret#123")
        self.assertEqual(self.client.get(reverse("item_delete", args=[it.pk])).status_code, 405)

    def test_wardrobe_lists_only_own_items(self):
        self.add_item(self.ayesha, "Shirt", name="Ayesha shirt")
        self.add_item(self.sana, "Shirt", name="Sana shirt")
        self.client.login(username="ayesha", password="Secret#123")
        r = self.client.get(reverse("wardrobe"))
        self.assertContains(r, "Ayesha shirt")
        self.assertNotContains(r, "Sana shirt")


class UploadTests(BaseCase):
    def setUp(self):
        self.client.login(username="ayesha", password="Secret#123")

    def test_valid_upload_detects_colour_and_category(self):
        f = SimpleUploadedFile("black_kurta.png", make_image((10, 10, 10)), content_type="image/png")
        r = self.client.post(reverse("upload"), {"images": f})
        self.assertEqual(r.status_code, 302)
        it = WardrobeItem.objects.get(user=self.ayesha)
        self.assertEqual(it.category.name, "Kurta")
        self.assertEqual(it.color_family, "black")

    def test_non_image_rejected(self):
        f = SimpleUploadedFile("notes.png", b"this is not an image", content_type="image/png")
        r = self.client.post(reverse("upload"), {"images": f}, follow=True)
        self.assertFalse(WardrobeItem.objects.exists())
        self.assertIn("not a valid image", " ".join(str(m) for m in r.context["messages"]))

    def test_oversize_rejected(self):
        big = SimpleUploadedFile("huge.jpg", b"0" * (9 * 1024 * 1024), content_type="image/jpeg")
        r = self.client.post(reverse("upload"), {"images": big}, follow=True)
        self.assertFalse(WardrobeItem.objects.exists())
        self.assertIn("bigger than 8 MB", " ".join(str(m) for m in r.context["messages"]))

    def test_user_can_correct_category_and_colour(self):
        it = self.add_item(self.ayesha, "Shirt", "grey")
        shalwar = Category.objects.get(name="Shalwar")
        r = self.client.post(reverse("item_edit", args=[it.pk]), {
            "name": "Fixed", "category": shalwar.pk, "color_family": "navy", "color_hex": "#112244",
            "pattern": "printed", "season": "winter", "formality": 4})
        self.assertEqual(r.status_code, 302)
        it.refresh_from_db()
        self.assertEqual((it.category.name, it.color_family, it.pattern, it.formality), ("Shalwar", "navy", "printed", 4))

    def test_formality_is_clamped(self):
        it = self.add_item(self.ayesha, "Shirt")
        self.client.post(reverse("item_edit", args=[it.pk]), {"name": "x", "category": it.category.pk, "formality": 99})
        it.refresh_from_db()
        self.assertEqual(it.formality, 5)


class VisionTests(TestCase):
    def test_dominant_colour_of_plain_red(self):
        hexv = vision.dominant_color(Image.open(BytesIO(make_image((200, 20, 20)))))
        r, g, b = (int(hexv[i:i + 2], 16) for i in (1, 3, 5))
        self.assertGreater(r, 150)
        self.assertLess(g, 80)
        self.assertEqual(vision.color_family(hexv), "red")

    def test_family_mapping(self):
        cases = {"#000000": "black", "#ffffff": "white", "#808080": "grey", "#0a1a40": "navy",
                 "#2e8b57": "green", "#ffd700": "yellow", "#5b2a86": "purple", "#e8d8b8": "beige"}
        for hexv, fam in cases.items():
            self.assertEqual(vision.color_family(hexv), fam, hexv)

    def test_category_from_filename(self):
        self.assertEqual(vision.guess_category("black_kurta_01.jpg"), "Kurta")
        self.assertEqual(vision.guess_category("Pink Hijab.png"), "Hijab")
        self.assertEqual(vision.guess_category("IMG_2031.jpg"), "Unsorted")


class EngineTests(BaseCase):
    def test_pair_score_rules(self):
        R = engine.rules()
        self.assertEqual(engine.pair_score("navy", "beige", R), 95)
        self.assertEqual(engine.pair_score("red", "green", R), 35)
        self.assertEqual(engine.pair_score("pink", "pink", R), 78)
        self.assertEqual(engine.pair_score("yellow", "black", {}), 85)

    def test_occasion_detected_from_text(self):
        self.assertEqual(engine.detect_occasion("my cousin's mehndi", None).name, "Wedding")
        self.assertEqual(engine.detect_occasion("job interview tomorrow", None).name, "Interview")
        self.assertEqual(engine.detect_occasion("something random", None).name, "Casual")

    def test_outfit_built_with_valid_score(self):
        self.basic_wardrobe(self.ayesha)
        out, warn = engine.generate(self.ayesha, Occasion.objects.get(name="University"), "")
        self.assertIsNotNone(out)
        self.assertTrue(0 <= out.match_score <= 100)
        self.assertEqual(warn, [])
        slots = {p.slot_type for p in out.parts.all()}
        self.assertTrue({"top", "bottom", "shoes", "bag"} <= slots)

    def test_only_own_items_used(self):
        self.basic_wardrobe(self.ayesha)
        self.basic_wardrobe(self.sana)
        out, _ = engine.generate(self.ayesha, Occasion.objects.get(name="Casual"), "")
        self.assertTrue(all(p.item.user_id == self.ayesha.id for p in out.parts.all()))

    # --- the "requested item is not available" messages ---
    def test_message_when_no_base_clothes(self):
        self.add_item(self.ayesha, "Sandals")
        out, warn = engine.generate(self.ayesha, Occasion.objects.get(name="Casual"), "")
        self.assertIsNone(out)
        self.assertIn("at least a top + bottom", warn[0])

    def test_message_when_no_shoes_or_bag(self):
        self.basic_wardrobe(self.ayesha, shoes=False, bag=False)
        out, warn = engine.generate(self.ayesha, Occasion.objects.get(name="Casual"), "")
        self.assertIsNotNone(out)
        self.assertTrue(any("shoes" in w for w in warn))
        self.assertTrue(any("bag" in w for w in warn))

    def test_message_when_requested_colour_missing_strict(self):
        self.basic_wardrobe(self.ayesha)
        out, warn = engine.generate(self.ayesha, None, "all purple outfit")
        self.assertIsNotNone(out)
        self.assertTrue(any("No purple top" in w for w in warn))
        self.assertTrue(any("left it out" in w for w in warn))

    def test_no_message_when_colour_missing_but_not_strict(self):
        self.basic_wardrobe(self.ayesha)
        _, warn = engine.generate(self.ayesha, None, "a purple outfit")
        self.assertEqual(warn, [])

    def test_no_message_when_wardrobe_is_complete(self):
        self.basic_wardrobe(self.ayesha)
        _, warn = engine.generate(self.ayesha, None, "all black outfit")
        self.assertEqual(warn, [])

    def test_another_look_is_different_until_exhausted(self):
        self.add_item(self.ayesha, "Kurta", "black")
        self.add_item(self.ayesha, "Shirt", "white")
        self.add_item(self.ayesha, "Trouser", "navy")
        occ = Occasion.objects.get(name="Casual")
        first, _ = engine.generate(self.ayesha, occ, "")
        seen = [frozenset(p.item_id for p in first.parts.all())]
        second, _ = engine.generate(self.ayesha, occ, "", exclude=seen)
        self.assertNotEqual(seen[0], frozenset(p.item_id for p in second.parts.all()))
        seen.append(frozenset(p.item_id for p in second.parts.all()))
        third, warn = engine.generate(self.ayesha, occ, "", exclude=seen)
        self.assertIsNone(third)
        self.assertIn("No more new combinations", warn[0])

    def test_collage_preview_created(self):
        self.basic_wardrobe(self.ayesha)
        out, _ = engine.generate(self.ayesha, Occasion.objects.get(name="Casual"), "")
        self.assertTrue(out.preview.name.endswith(".jpg"))


class OutfitViewTests(BaseCase):
    def setUp(self):
        self.basic_wardrobe(self.ayesha)
        self.client.login(username="ayesha", password="Secret#123")
        self.out, _ = engine.generate(self.ayesha, Occasion.objects.get(name="Casual"), "")

    def test_stylist_post_redirects_to_outfit(self):
        occ = Occasion.objects.get(name="Party")
        r = self.client.post(reverse("stylist"), {"occasion": occ.pk, "text": ""})
        self.assertEqual(r.status_code, 302)
        self.assertIn("/outfit/", r["Location"])

    def test_stylist_shows_message_in_page(self):
        WardrobeItem.objects.filter(category__name="Sandals").delete()
        r = self.client.post(reverse("stylist"), {"text": "casual"}, follow=True)
        self.assertContains(r, "No suitable shoes found")

    def test_save_toggles(self):
        self.client.post(reverse("outfit_save", args=[self.out.pk]))
        self.out.refresh_from_db()
        self.assertTrue(self.out.is_saved)
        self.client.post(reverse("outfit_save", args=[self.out.pk]))
        self.out.refresh_from_db()
        self.assertFalse(self.out.is_saved)

    def test_rating_stored_and_clamped(self):
        self.client.post(reverse("outfit_rate", args=[self.out.pk]), {"rating": "9", "comment": "nice"})
        self.assertEqual(Feedback.objects.get().rating, 5)

    def test_saved_page_lists_only_saved(self):
        self.client.post(reverse("outfit_save", args=[self.out.pk]))
        r = self.client.get(reverse("saved"))
        self.assertContains(r, "Casual look")
