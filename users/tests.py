from rest_framework.test import APITestCase

from tattoos.models import ArtistProfile

from .models import User

PASSWORD = "Str0ng-pass-123"


class MeTests(APITestCase):
    url = "/api/auth/me/"

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("dasha", "dasha@example.com", PASSWORD)

    def test_returns_current_user(self):
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["username"], "dasha")

    def test_requires_auth(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 401)

    def test_client_has_no_artist_profile(self):
        self.client.force_authenticate(self.user)
        r = self.client.get(self.url)
        self.assertIn("artist_profile_id", r.data)
        self.assertIsNone(r.data["artist_profile_id"])

    def test_artist_has_artist_profile_id(self):
        user = User.objects.create_user(
            "mark", "mark@example.com", PASSWORD, role=User.Role.ARTIST
        )
        profile = ArtistProfile.objects.create(user=user, display_name="Mark")
        self.client.force_authenticate(user)
        r = self.client.get(self.url)
        self.assertEqual(r.data["artist_profile_id"], profile.id)


class RegisterTests(APITestCase):
    url = "/api/auth/register/"

    def payload(self, **overrides):
        data = {
            "username": "dasha",
            "email": "dasha@example.com",
            "password": PASSWORD,
            "password_confirmation": PASSWORD,
        }
        data.update(overrides)
        return data

    def test_creates_client(self):
        r = self.client.post(self.url, self.payload(role="artist"))
        self.assertEqual(r.status_code, 201)
        self.assertNotIn("password", r.data)
        user = User.objects.get(username="dasha")
        self.assertEqual(user.role, User.Role.CLIENT)
        self.assertTrue(user.check_password(PASSWORD))

    def test_passwords_must_match(self):
        r = self.client.post(self.url, self.payload(password_confirmation="Other-pass-123"))
        self.assertEqual(r.status_code, 400)
        self.assertIn("password_confirmation", r.data["error"]["details"])

    def test_rejects_weak_password(self):
        r = self.client.post(self.url, self.payload(password="12345678", password_confirmation="12345678"))
        self.assertEqual(r.status_code, 400)
        self.assertIn("password", r.data["error"]["details"])
        self.assertFalse(User.objects.exists())


class LoginTests(APITestCase):
    url = "/api/auth/login/"

    @classmethod
    def setUpTestData(cls):
        User.objects.create_user("dasha", "dasha@example.com", PASSWORD)

    def test_returns_tokens(self):
        r = self.client.post(self.url, {"username": "dasha", "password": PASSWORD})
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)
        self.assertIn("refresh", r.data)

    def test_access_token_works(self):
        r = self.client.post(self.url, {"username": "dasha", "password": PASSWORD})
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
        r = self.client.get("/api/auth/me/")
        self.assertEqual(r.status_code, 200)

    def test_wrong_password(self):
        r = self.client.post(self.url, {"username": "dasha", "password": "wrong"})
        self.assertEqual(r.status_code, 401)


class RefreshTests(APITestCase):
    url = "/api/auth/token/refresh/"

    @classmethod
    def setUpTestData(cls):
        User.objects.create_user("dasha", "dasha@example.com", PASSWORD)

    def test_returns_new_access(self):
        tokens = self.client.post("/api/auth/login/", {"username": "dasha", "password": PASSWORD}).data
        r = self.client.post(self.url, {"refresh": tokens["refresh"]})
        self.assertEqual(r.status_code, 200)
        self.assertIn("access", r.data)

    def test_invalid_token(self):
        r = self.client.post(self.url, {"refresh": "invalid"})
        self.assertEqual(r.status_code, 401)
