"""/narxlar/: TZ «To'lov» jadvali, narx yagona konstantada, to'lov oqimi yo'q."""

from django.test import TestCase
from django.urls import reverse

from accounts import pricing

URL = reverse("accounts:pricing")


class PricingTest(TestCase):
    def test_page_follows_tz_table(self):
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        for text in ["Talaba", "Ish beruvchi", "1-rezyume", "Har ko&#x27;nikmadan 1-test", "Darsdan keyingi qayta test",
                     "Keyingi rezyume", "Keyingi testlar", "1-AI qidiruv", "Har bir keyingi vakansiya"]:
            self.assertContains(response, text)

    def test_honest_notes(self):
        response = self.client.get(URL)
        self.assertContains(response, "Narxlar sinov bosqichida, to&#x27;lov hali ulanmagan")
        self.assertContains(response, "MVP&#x27;da pul yechilmaydi")

    def test_unset_price_is_shown_as_team_decision(self):
        self.assertTrue(all(v is None for v in pricing.PRICES.values()))
        self.assertContains(self.client.get(URL), "Narx jamoa tomonidan belgilanadi", count=3)

    def test_amounts_come_from_one_constant(self):
        original = dict(pricing.PRICES)
        try:
            pricing.PRICES["employer_vacancy"] = 150_000
            response = self.client.get(URL)
            self.assertContains(response, "150 000 so&#x27;m")
            self.assertContains(response, "Narx jamoa tomonidan belgilanadi", count=2)
        finally:
            pricing.PRICES.clear()
            pricing.PRICES.update(original)

    def test_no_payment_form(self):
        content = self.client.get(URL).content.decode()
        self.assertNotIn("<form", content)
        self.assertNotIn("karta", content.lower())

    def test_home_links_to_pricing_and_status(self):
        response = self.client.get(reverse("accounts:home"))
        self.assertContains(response, f'href="{URL}"', count=2)
        self.assertContains(response, f'href="{reverse("accounts:status")}"')
