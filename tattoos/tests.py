import os
import shutil
import tempfile
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.base import ContentFile
from django.test import override_settings
from rest_framework.test import APITestCase

from users.models import User

from .exceptions import SketchGenerationUnavailable, SketchRequestDenied
from .models import Sketch, Style

PASSWORD = "Str0ng-pass-123"
TEST_MEDIA = tempfile.mkdtemp()


def tearDownModule():
    shutil.rmtree(TEST_MEDIA, ignore_errors=True)


def create_sketch(user, prompt="wolf"):
    sketch = Sketch(client=user, prompt=prompt)
    sketch.image.save("sketch.jpg", ContentFile(b"fake image"))
    return sketch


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

    def test_requires_auth(self):
        r = self.client.get(self.url)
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
