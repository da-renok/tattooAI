from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import User


class AuthFlowTests(APITestCase):
    payload = {
        "username": "anna",
        "email": "anna@example.com",
        "password": "Str0ng-pass-123",
        "password2": "Str0ng-pass-123",
    }

    def register_and_login(self):
        self.client.post(reverse("auth-register"), self.payload)
        r = self.client.post(
            reverse("auth-login"),
            {"username": "anna", "password": self.payload["password"]},
        )
        return r.data

    def test_register_creates_client(self):
        r = self.client.post(reverse("auth-register"), self.payload)
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.get(username="anna").role, User.Role.CLIENT)
        self.assertNotIn("password", r.data)

    def test_login_returns_tokens(self):
        data = self.register_and_login()
        self.assertIn("access", data)
        self.assertIn("refresh", data)
        self.assertEqual(data["user"]["role"], "client")

    def test_me_requires_token(self):
        self.assertEqual(self.client.get(reverse("auth-me")).status_code, 401)
        data = self.register_and_login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {data['access']}")
        r = self.client.get(reverse("auth-me"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["username"], "anna")

    def test_refresh_and_logout(self):
        data = self.register_and_login()
        r = self.client.post(reverse("auth-refresh"), {"refresh": data["refresh"]})
        self.assertEqual(r.status_code, 200)
        new_refresh = r.data["refresh"]  # ротація: старий уже в blacklist
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {data['access']}")
        r = self.client.post(reverse("auth-logout"), {"refresh": new_refresh})
        self.assertEqual(r.status_code, 204)
        r = self.client.post(reverse("auth-refresh"), {"refresh": new_refresh})
        self.assertEqual(r.status_code, 401)

    def test_client_cannot_create_portfolio_work(self):
        data = self.register_and_login()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {data['access']}")
        r = self.client.post(reverse("portfolio-list"), {})
        self.assertEqual(r.status_code, 403)

    def test_public_catalog_without_token(self):
        self.assertEqual(self.client.get(reverse("style-list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("artist-list")).status_code, 200)
