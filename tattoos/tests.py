import os
import shutil
import os
import shutil
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.base import ContentFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from users.models import User

from .exceptions import SketchGenerationUnavailable, SketchRequestDenied
from .models import Appointment, ArtistProfile, PortfolioWork, RequestReference, Sketch, Style, TattooRequest


PASSWORD = "Str0ng-pass-123"
TEST_MEDIA = tempfile.mkdtemp()


def tearDownModule():
    shutil.rmtree(TEST_MEDIA, ignore_errors=True)


def create_sketch(user, prompt="wolf", is_saved=True):
    sketch = Sketch(client=user, prompt=prompt, is_saved=is_saved)
    sketch.image.save("sketch.jpg", ContentFile(b"fake image"))
    return sketch


def create_artist(username, is_active=True):
    user = User.objects.create_user(
        username, f"{username}@example.com", PASSWORD, role=User.Role.ARTIST
    )
    return ArtistProfile.objects.create(
        user=user, display_name=username.title(), is_active=is_active
    )


def create_work(artist, title="Wolf", style=None):
    work = PortfolioWork(artist=artist, title=title, style=style)
    work.image.save("work.jpg", ContentFile(b"fake image"))
    return work


def create_request(client, artist, status="new"):
    return TattooRequest.objects.create(
        client=client, artist=artist, description="Wolf on forearm", status=status
    )


@override_settings(MEDIA_ROOT=TEST_MEDIA)
class SketchListTests(APITestCase):
    url = "/api/sketches/"

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.other = User.objects.create_user("olya", "olya@example.com", PASSWORD)

    def test_returns_only_own_sketches(self):
        create_sketch(self.user, "wolf")
        create_sketch(self.other, "rose")
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual([s["prompt"] for s in r.data["results"]], ["wolf"])

    def test_paginates(self):
        for _ in range(13):
            create_sketch(self.user)
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        self.assertEqual(r.data["count"], 13)
        self.assertEqual(len(r.data["results"]), 12)
        self.assertIsNotNone(r.data["next"])

        r = self.client.get(self.url, {"page": 2})
        self.assertEqual(len(r.data["results"]), 1)
        self.assertIsNone(r.data["next"])

    def test_requires_auth(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 401)

    def test_hides_unsaved_sketches(self):
        create_sketch(self.user, "saved")
        create_sketch(self.user, "draft", is_saved=False)
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        self.assertEqual(r.data["count"], 1)
        self.assertEqual([s["prompt"] for s in r.data["results"]], ["saved"])


@override_settings(MEDIA_ROOT=TEST_MEDIA)
@patch("tattoos.views.generate_sketch")
class SketchCreateTests(APITestCase):
    url = "/api/sketches/"

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.style = Style.objects.create(name="Realism", slug="realism")

    def setUp(self):
        cache.clear()
        self.client.force_authenticate(self.user)

    def test_creates_sketch(self, generate_mock):
        generate_mock.return_value = b"fake image"
        r = self.client.post(self.url, {"prompt": "wolf", "style": self.style.id})
        self.assertEqual(r.status_code, 201)
        generate_mock.assert_called_once_with("wolf", self.style)
        sketch = Sketch.objects.get()
        self.assertEqual(sketch.client, self.user)
        self.assertEqual(sketch.image.read(), b"fake image")

    def test_denied_idea(self, generate_mock):
        generate_mock.side_effect = SketchRequestDenied()
        r = self.client.post(self.url, {"prompt": "write me python code"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.data["error"]["code"], "sketch_request_denied")
        self.assertFalse(Sketch.objects.exists())

    def test_generation_unavailable(self, generate_mock):
        generate_mock.side_effect = SketchGenerationUnavailable()
        r = self.client.post(self.url, {"prompt": "wolf"})
        self.assertEqual(r.status_code, 503)
        self.assertFalse(Sketch.objects.exists())

    def test_empty_prompt(self, generate_mock):
        r = self.client.post(self.url, {"prompt": ""})
        self.assertEqual(r.status_code, 400)
        self.assertIn("prompt", r.data["error"]["details"])
        generate_mock.assert_not_called()

    def test_new_sketch_is_unsaved(self, generate_mock):
        generate_mock.return_value = b"fake image"
        r = self.client.post(self.url, {"prompt": "wolf"})
        self.assertEqual(r.status_code, 201)
        self.assertFalse(r.data["is_saved"])
        self.assertFalse(Sketch.objects.get().is_saved)

    def test_replaces_previous_unsaved_sketch(self, generate_mock):
        generate_mock.return_value = b"fake image"
        old = create_sketch(self.user, "old", is_saved=False)
        old_path = old.image.path
        saved = create_sketch(self.user, "saved")
        r = self.client.post(self.url, {"prompt": "wolf"})
        self.assertEqual(r.status_code, 201)
        self.assertFalse(Sketch.objects.filter(id=old.id).exists())
        self.assertFalse(os.path.exists(old_path))
        self.assertTrue(Sketch.objects.filter(id=saved.id).exists())
        self.assertTrue(os.path.exists(saved.image.path))
        self.assertEqual(
            sorted(Sketch.objects.values_list("prompt", flat=True)), ["saved", "wolf"]
        )

    def test_keeps_unsaved_sketch_when_generation_fails(self, generate_mock):
        generate_mock.side_effect = SketchGenerationUnavailable()
        old = create_sketch(self.user, is_saved=False)
        r = self.client.post(self.url, {"prompt": "wolf"})
        self.assertEqual(r.status_code, 503)
        self.assertTrue(Sketch.objects.filter(id=old.id).exists())
        self.assertTrue(os.path.exists(old.image.path))

    def test_keeps_unsaved_sketch_when_request_invalid(self, generate_mock):
        old = create_sketch(self.user, is_saved=False)
        r = self.client.post(self.url, {"prompt": ""})
        self.assertEqual(r.status_code, 400)
        self.assertTrue(Sketch.objects.filter(id=old.id).exists())

    def test_does_not_touch_other_users_unsaved_sketches(self, generate_mock):
        generate_mock.return_value = b"fake image"
        other = User.objects.create_user("olya", "olya@example.com", PASSWORD)
        foreign = create_sketch(other, is_saved=False)
        r = self.client.post(self.url, {"prompt": "wolf"})
        self.assertEqual(r.status_code, 201)
        self.assertTrue(Sketch.objects.filter(id=foreign.id).exists())


@override_settings(MEDIA_ROOT=TEST_MEDIA)
@patch("tattoos.views.generate_sketch", return_value=b"fake image")
class SketchThrottleTests(APITestCase):
    url = "/api/sketches/"
    limit = 10

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.other = User.objects.create_user("olya", "olya@example.com", PASSWORD)

    def setUp(self):
        cache.clear()
        self.client.force_authenticate(self.user)

    def use_limit(self):
        for _ in range(self.limit):
            r = self.client.post(self.url, {"prompt": "wolf"})
            self.assertEqual(r.status_code, 201)

    def test_blocks_after_limit(self, generate_mock):
        self.use_limit()
        r = self.client.post(self.url, {"prompt": "wolf"})
        self.assertEqual(r.status_code, 429)
        self.assertEqual(r.data["error"]["code"], "throttled")
        self.assertIn("Retry-After", r.headers)
        self.assertEqual(generate_mock.call_count, self.limit)

    def test_limit_is_per_user(self, generate_mock):
        self.use_limit()
        self.client.force_authenticate(self.other)
        r = self.client.post(self.url, {"prompt": "wolf"})
        self.assertEqual(r.status_code, 201)

    def test_list_is_not_limited(self, generate_mock):
        self.use_limit()
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)


@override_settings(MEDIA_ROOT=TEST_MEDIA)
class SketchDetailTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.other = User.objects.create_user("olya", "olya@example.com", PASSWORD)

    def setUp(self):
        self.sketch = create_sketch(self.user)
        self.url = f"/api/sketches/{self.sketch.id}/"

    def test_returns_own_sketch(self):
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["prompt"], "wolf")
        self.assertTrue(r.data["image"].startswith("http://"))

    def test_other_users_sketch_not_found(self):
        self.client.force_authenticate(self.other)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 404)

    def test_unsaved_sketch_not_found(self):
        draft = create_sketch(self.user, is_saved=False)
        self.client.force_authenticate(self.user)
        r = self.client.get(f"/api/sketches/{draft.id}/")
        self.assertEqual(r.status_code, 404)

    def test_requires_auth(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 401)


@override_settings(MEDIA_ROOT=TEST_MEDIA)
class SketchSaveTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.other = User.objects.create_user("olya", "olya@example.com", PASSWORD)

    def setUp(self):
        self.sketch = create_sketch(self.user, is_saved=False)
        self.url = f"/api/sketches/{self.sketch.id}/"

    def test_saves_sketch(self):
        self.client.force_authenticate(self.user)
        r = self.client.patch(self.url, {"is_saved": True})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data["is_saved"])
        self.assertEqual(r.data["prompt"], "wolf")
        self.assertTrue(r.data["image"].startswith("http://"))
        self.sketch.refresh_from_db()
        self.assertTrue(self.sketch.is_saved)

    def test_saved_sketch_appears_in_list(self):
        self.client.force_authenticate(self.user)
        self.client.patch(self.url, {"is_saved": True})
        r = self.client.get("/api/sketches/")
        self.assertEqual([s["id"] for s in r.data["results"]], [self.sketch.id])

    def test_already_saved_sketch_not_found(self):
        saved = create_sketch(self.user)
        self.client.force_authenticate(self.user)
        r = self.client.patch(f"/api/sketches/{saved.id}/", {"is_saved": True})
        self.assertEqual(r.status_code, 404)

    def test_cannot_save_other_users_sketch(self):
        self.client.force_authenticate(self.other)
        r = self.client.patch(self.url, {"is_saved": True})
        self.assertEqual(r.status_code, 404)
        self.sketch.refresh_from_db()
        self.assertFalse(self.sketch.is_saved)

    def test_requires_is_saved(self):
        self.client.force_authenticate(self.user)
        r = self.client.patch(self.url, {}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("is_saved", r.data["error"]["details"])

    def test_cannot_change_prompt(self):
        self.client.force_authenticate(self.user)
        r = self.client.patch(self.url, {"is_saved": True, "prompt": "rose"})
        self.assertEqual(r.status_code, 200)
        self.sketch.refresh_from_db()
        self.assertEqual(self.sketch.prompt, "wolf")

    def test_requires_auth(self):
        r = self.client.patch(self.url, {"is_saved": True})
        self.assertEqual(r.status_code, 401)


@override_settings(MEDIA_ROOT=TEST_MEDIA)
class SketchDeleteTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.other = User.objects.create_user("olya", "olya@example.com", PASSWORD)

    def setUp(self):
        self.sketch = create_sketch(self.user)
        self.url = f"/api/sketches/{self.sketch.id}/"

    def test_deletes_sketch_and_file(self):
        path = self.sketch.image.path
        self.client.force_authenticate(self.user)
        r = self.client.delete(self.url)
        self.assertEqual(r.status_code, 204)
        self.assertFalse(Sketch.objects.exists())
        self.assertFalse(os.path.exists(path))

    def test_cannot_delete_other_users_sketch(self):
        self.client.force_authenticate(self.other)
        r = self.client.delete(self.url)
        self.assertEqual(r.status_code, 404)
        self.assertTrue(Sketch.objects.exists())


class ArtistListTests(APITestCase):
    url = "/api/artists/"

    @classmethod
    def setUpTestData(cls):
        cls.style = Style.objects.create(name="Realism", slug="realism")
        cls.artist = create_artist("mark")
        cls.artist.styles.add(cls.style)
        create_artist("hidden", is_active=False)

    def test_is_public(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)

    def test_returns_only_active_artists(self):
        r = self.client.get(self.url)
        self.assertEqual(r.data["count"], 1)
        self.assertEqual(r.data["results"][0]["id"], self.artist.id)

    def test_fields(self):
        r = self.client.get(self.url)
        artist = r.data["results"][0]
        self.assertEqual(
            set(artist),
            {"id", "display_name", "bio", "photo", "experience_years", "styles"},
        )
        self.assertEqual(artist["styles"], [self.style.id])

    def test_paginates(self):
        for i in range(12):
            create_artist(f"artist{i}")
        r = self.client.get(self.url)
        self.assertEqual(r.data["count"], 13)
        self.assertEqual(len(r.data["results"]), 12)
        self.assertIsNotNone(r.data["next"])

    def test_create_not_allowed(self):
        self.client.force_authenticate(self.artist.user)
        r = self.client.post(self.url, {"display_name": "New"})
        self.assertEqual(r.status_code, 405)

    def test_filters_by_style(self):
        dotwork = Style.objects.create(name="Dotwork", slug="dotwork")
        olya = create_artist("olya")
        olya.styles.add(dotwork)
        r = self.client.get(self.url, {"style": "realism"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual([a["id"] for a in r.data["results"]], [self.artist.id])

    def test_filter_keeps_all_artist_styles(self):
        dotwork = Style.objects.create(name="Dotwork", slug="dotwork")
        olya = create_artist("olya")
        olya.styles.add(self.style, dotwork)
        r = self.client.get(self.url, {"style": "dotwork"})
        self.assertEqual(r.data["count"], 1)
        self.assertCountEqual(
            r.data["results"][0]["styles"], [self.style.id, dotwork.id]
        )

    def test_filter_skips_inactive_artists(self):
        inactive = create_artist("inactive", is_active=False)
        inactive.styles.add(self.style)
        r = self.client.get(self.url, {"style": "realism"})
        self.assertEqual([a["id"] for a in r.data["results"]], [self.artist.id])

    def test_unknown_style_returns_empty_list(self):
        r = self.client.get(self.url, {"style": "unknown"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["count"], 0)
        self.assertEqual(r.data["results"], [])

    def test_empty_style_returns_all(self):
        r = self.client.get(self.url, {"style": ""})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["count"], 1)

@override_settings(MEDIA_ROOT=TEST_MEDIA)
class ArtistDetailTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.style = Style.objects.create(name="Realism", slug="realism")
        cls.artist = create_artist("mark")
        cls.artist.styles.add(cls.style)
        cls.other = create_artist("olya")

    def setUp(self):
        self.work = create_work(self.artist, "Lion", self.style)
        create_work(self.other, "Rose")
        self.url = f"/api/artists/{self.artist.id}/"

    def test_returns_artist_with_works(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["id"], self.artist.id)
        self.assertEqual(r.data["styles"], [self.style.id])
        self.assertEqual(len(r.data["works"]), 1)
        work = r.data["works"][0]
        self.assertEqual(work["id"], self.work.id)
        self.assertEqual(work["title"], "Lion")
        self.assertEqual(work["style"], self.style.id)
        self.assertTrue(work["image"].startswith("http://"))

    def test_does_not_expose_user_data(self):
        r = self.client.get(self.url)
        for field in ("user", "email", "phone", "username"):
            self.assertNotIn(field, r.data)

    def test_shows_only_own_works(self):
        r = self.client.get(f"/api/artists/{self.other.id}/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([w["title"] for w in r.data["works"]], ["Rose"])

    def test_inactive_artist_not_found(self):
        hidden = create_artist("hidden", is_active=False)
        r = self.client.get(f"/api/artists/{hidden.id}/")
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.data["error"]["code"], "not_found")

    def test_missing_artist_not_found(self):
        r = self.client.get("/api/artists/999999/")
        self.assertEqual(r.status_code, 404)

    def test_query_count(self):
        create_work(self.artist, "Wolf", self.style)
        with self.assertNumQueries(3):
            r = self.client.get(self.url)
        self.assertEqual(len(r.data["works"]), 2)

class StyleListTests(APITestCase):
    url = "/api/styles/"

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.realism = Style.objects.create(
            name="Realism", slug="realism", description="Portraits"
        )
        cls.dotwork = Style.objects.create(
            name="Dotwork", slug="dotwork", description="Dots"
        )

    def test_is_public(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)

    def test_returns_all_styles_sorted_by_name(self):
        r = self.client.get(self.url)
        self.assertEqual([s["slug"] for s in r.data], ["dotwork", "realism"])

    def test_fields(self):
        r = self.client.get(self.url)
        self.assertEqual(
            r.data[1],
            {
                "id": self.realism.id,
                "name": "Realism",
                "slug": "realism",
                "description": "Portraits",
            },
        )

    def test_create_not_allowed(self):
        self.client.force_authenticate(self.user)
        r = self.client.post(self.url, {"name": "Graphic", "slug": "graphic"})
        self.assertEqual(r.status_code, 405)

@override_settings(MEDIA_ROOT=TEST_MEDIA)
class ClientRequestListTests(APITestCase):
    url = "/api/requests/"

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.other = User.objects.create_user("olya", "olya@example.com", PASSWORD)
        cls.artist = create_artist("mark")

    def test_requires_auth(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 401)

    def test_returns_only_own_requests(self):
        mine = create_request(self.user, self.artist)
        create_request(self.other, self.artist)
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual([t["id"] for t in r.data["results"]], [mine.id])

    def test_format(self):
        tattoo_request = create_request(self.user, self.artist)
        tattoo_request.sketches.add(create_sketch(self.user))
        RequestReference.objects.create(request=tattoo_request, image="references/ref.jpg")
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        item = r.data["results"][0]
        self.assertEqual(item["client"]["username"], "dasha")
        self.assertEqual(item["artist"]["display_name"], "Mark")
        self.assertEqual(len(item["sketches"]), 1)
        self.assertEqual(len(item["references"]), 1)
        self.assertEqual(item["status"], "new")
        self.assertIsNone(item["appointment"])

    def test_query_count(self):
        self.client.force_authenticate(self.user)
        create_request(self.user, self.artist)
        with self.assertNumQueries(4):
            self.client.get(self.url)
        for _ in range(2):
            tattoo_request = create_request(self.user, self.artist)
            tattoo_request.sketches.add(create_sketch(self.user))
            RequestReference.objects.create(request=tattoo_request, image="references/ref.jpg")
        with self.assertNumQueries(4):
            self.client.get(self.url)


class ClientRequestDetailTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.other = User.objects.create_user("olya", "olya@example.com", PASSWORD)
        cls.artist = create_artist("mark")

    def setUp(self):
        self.tattoo_request = create_request(self.user, self.artist)
        self.url = f"/api/requests/{self.tattoo_request.id}/"

    def test_returns_own_request(self):
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["id"], self.tattoo_request.id)
        self.assertEqual(r.data["description"], "Wolf on forearm")

    def test_other_users_request_not_found(self):
        self.client.force_authenticate(self.other)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 404)

    def test_shows_appointment(self):
        starts_at = timezone.now()
        Appointment.objects.create(
            request=self.tattoo_request,
            starts_at=starts_at,
            ends_at=starts_at + timedelta(hours=2),
        )
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        self.assertIn("starts_at", r.data["appointment"])
        self.assertIn("ends_at", r.data["appointment"])


class RequestCancelTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.other = User.objects.create_user("olya", "olya@example.com", PASSWORD)
        cls.artist = create_artist("mark")

    def setUp(self):
        self.tattoo_request = create_request(self.user, self.artist)
        self.url = f"/api/requests/{self.tattoo_request.id}/"

    def test_cancels_new_request(self):
        self.client.force_authenticate(self.user)
        r = self.client.patch(self.url, {"status": "cancelled"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["status"], "cancelled")
        self.tattoo_request.refresh_from_db()
        self.assertEqual(self.tattoo_request.status, "cancelled")

    def test_cannot_cancel_accepted_request(self):
        accepted = create_request(self.user, self.artist, status="accepted")
        self.client.force_authenticate(self.user)
        r = self.client.patch(f"/api/requests/{accepted.id}/", {"status": "cancelled"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("status", r.data["error"]["details"])
        accepted.refresh_from_db()
        self.assertEqual(accepted.status, "accepted")

    def test_cannot_set_other_status(self):
        self.client.force_authenticate(self.user)
        r = self.client.patch(self.url, {"status": "completed"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("status", r.data["error"]["details"])
        self.tattoo_request.refresh_from_db()
        self.assertEqual(self.tattoo_request.status, "new")

    def test_ignores_other_fields(self):
        self.client.force_authenticate(self.user)
        r = self.client.patch(self.url, {"status": "cancelled", "artist_comment": "hacked"})
        self.assertEqual(r.status_code, 200)
        self.tattoo_request.refresh_from_db()
        self.assertEqual(self.tattoo_request.artist_comment, "")

    def test_other_users_request_not_found(self):
        self.client.force_authenticate(self.other)
        r = self.client.patch(self.url, {"status": "cancelled"})
        self.assertEqual(r.status_code, 404)
        self.tattoo_request.refresh_from_db()
        self.assertEqual(self.tattoo_request.status, "new")


class ArtistRequestListTests(APITestCase):
    url = "/api/artist/requests/"

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.artist = create_artist("mark")
        cls.other = create_artist("olya")

    def test_requires_auth(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 401)

    def test_client_forbidden(self):
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 403)

    def test_artist_role_without_profile_forbidden(self):
        ghost = User.objects.create_user(
            "ghost", "ghost@example.com", PASSWORD, role=User.Role.ARTIST
        )
        self.client.force_authenticate(ghost)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 403)

    def test_returns_only_own_requests(self):
        mine = create_request(self.user, self.artist)
        create_request(self.user, self.other)
        self.client.force_authenticate(self.artist.user)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual([t["id"] for t in r.data["results"]], [mine.id])

    def test_filters_by_status(self):
        new = create_request(self.user, self.artist)
        create_request(self.user, self.artist, status="accepted")
        self.client.force_authenticate(self.artist.user)
        r = self.client.get(self.url, {"status": "new"})
        self.assertEqual([t["id"] for t in r.data["results"]], [new.id])

    def test_unknown_status_returns_empty_list(self):
        create_request(self.user, self.artist)
        self.client.force_authenticate(self.artist.user)
        r = self.client.get(self.url, {"status": "abc"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["count"], 0)


class ArtistRequestDetailTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)
        cls.artist = create_artist("mark")
        cls.other = create_artist("olya")

    def setUp(self):
        self.tattoo_request = create_request(self.user, self.artist)
        self.url = f"/api/artist/requests/{self.tattoo_request.id}/"

    def test_returns_own_request(self):
        self.client.force_authenticate(self.artist.user)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["client"]["email"], "dasha@example.com")

    def test_other_artist_request_not_found(self):
        self.client.force_authenticate(self.other.user)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 404)

    def test_patch_not_allowed(self):
        self.client.force_authenticate(self.artist.user)
        r = self.client.patch(self.url, {"status": "accepted"})
        self.assertEqual(r.status_code, 405)
