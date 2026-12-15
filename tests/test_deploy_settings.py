"""Server sharoiti: Caddy HTTPS ni beradi va so'rovni 127.0.0.1:8010 ga X-Forwarded-Proto bilan uzatadi."""

import json
import os
import subprocess
import sys

from django.conf import settings
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from dotenv import dotenv_values

HOST = "talabo.serverup.uz"
ORIGIN = f"https://{HOST}"
CADDY = {"HTTP_HOST": HOST, "HTTP_X_FORWARDED_PROTO": "https"}


@override_settings(
    DEBUG=False,
    ALLOWED_HOSTS=[HOST, "127.0.0.1", "localhost"],
    CSRF_TRUSTED_ORIGINS=[ORIGIN],
    SESSION_COOKIE_SECURE=True,
    CSRF_COOKIE_SECURE=True,
)
class BehindCaddyTest(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)

    def csrf_token(self):
        response = self.client.get(reverse("accounts:student_login"), **CADDY)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.cookies["csrftoken"]["secure"])
        return response.cookies["csrftoken"].value

    def test_request_is_secure_behind_proxy(self):
        response = self.client.get("/", **CADDY)
        self.assertTrue(response.wsgi_request.is_secure())
        self.assertEqual(response.wsgi_request.build_absolute_uri("/"), f"{ORIGIN}/")

    def test_login_post_through_caddy_works(self):
        token = self.csrf_token()
        response = self.client.post(
            reverse("accounts:student_login"),
            {"person": "demo-dilnoza", "csrfmiddlewaretoken": token},
            HTTP_ORIGIN=ORIGIN,
            HTTP_REFERER=f"{ORIGIN}/t/kirish/",
            **CADDY,
        )
        self.assertRedirects(response, reverse("accounts:student_profile"), fetch_redirect_response=False)
        self.assertTrue(response.cookies["sessionid"]["secure"])

    def test_foreign_origin_is_rejected(self):
        token = self.csrf_token()
        response = self.client.post(
            reverse("accounts:student_login"),
            {"person": "demo-dilnoza", "csrfmiddlewaretoken": token},
            HTTP_ORIGIN="https://boshqa-sayt.example",
            **CADDY,
        )
        self.assertEqual(response.status_code, 403)

    def test_unknown_host_is_rejected(self):
        response = self.client.get("/", HTTP_HOST="boshqa-sayt.example", HTTP_X_FORWARDED_PROTO="https")
        self.assertEqual(response.status_code, 400)

    def test_local_check_by_ip_works(self):
        # Serverda: curl -sI http://127.0.0.1:8010/
        self.assertEqual(self.client.get("/", HTTP_HOST="127.0.0.1:8010").status_code, 200)


class EnvExampleTest(TestCase):
    def test_env_example_gives_production_settings(self):
        """.env.example dagi qiymatlar bilan sozlamalar alohida jarayonda o'qiladi."""
        env = {k: v or "" for k, v in dotenv_values(settings.BASE_DIR / ".env.example").items()}
        env.update(
            SECRET_KEY="sinov-uchun-kalit",
            DATABASE_URL="postgres://talabo:parol@127.0.0.1:5432/talabo",
        )
        code = (
            "import json, django; from django.conf import settings as s; django.setup(); "
            "print(json.dumps({'debug': s.DEBUG, 'hosts': s.ALLOWED_HOSTS, 'csrf': s.CSRF_TRUSTED_ORIGINS, "
            "'proxy': list(s.SECURE_PROXY_SSL_HEADER), 'secure': s.SESSION_COOKIE_SECURE, "
            "'engine': s.DATABASES['default']['ENGINE'], 'db': s.DATABASES['default']['NAME']}))"
        )
        out = subprocess.run(
            [sys.executable, "-c", code],
            cwd=settings.BASE_DIR,
            env={**os.environ, **env, "DJANGO_SETTINGS_MODULE": "config.settings"},
            capture_output=True,
            text=True,
            check=True,
        )
        values = json.loads(out.stdout.strip().splitlines()[-1])
        self.assertFalse(values["debug"])
        self.assertIn(HOST, values["hosts"])
        self.assertIn("127.0.0.1", values["hosts"])
        self.assertEqual(values["csrf"], [ORIGIN])
        self.assertEqual(values["proxy"], ["HTTP_X_FORWARDED_PROTO", "https"])
        self.assertTrue(values["secure"])
        self.assertEqual((values["engine"], values["db"]), ("django.db.backends.postgresql", "talabo"))
