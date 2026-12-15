"""Narxlar (TZ: «To'lov»). Jamoa faqat shu fayldagi qiymatlarni o'zgartiradi, /narxlar/ o'zi yangilanadi.

MVP'da pul yechilmaydi va to'lov ulanmagan. Narx hali jamoa yopadigan savol:
PRICES dagi None sahifada «Narx jamoa tomonidan belgilanadi» bo'lib chiqadi.
"""

PRICING_NOTE = "Narxlar sinov bosqichida, to'lov hali ulanmagan"
# «Pullik (demo)» oynasi testda ishlaydi (skills/access.py). Rezyume va vakansiya limiti hali qo'llanmaydi.
NO_CHARGE_NOTE = "MVP'da pul yechilmaydi: ko'nikmadan 2-testda «Pullik (demo)» oynasi chiqadi, demo'da bepul davom etasiz."
UNSET_PRICE = "Narx jamoa tomonidan belgilanadi"
CURRENCY = "so'm"

# Yagona narx jadvali, so'mda. None: hali belgilanmagan.
PRICES = {
    "student_resume": None,     # 2-rezyumedan boshlab, har biri
    "student_test": None,       # ko'nikma bo'yicha 2-testdan boshlab, har biri
    "employer_vacancy": None,   # 2-vakansiyadan boshlab, har biri
}

# Kim nima bepul, nima pullik: TZ «To'lov» jadvali.
PLANS = [
    {
        "who": "Talaba",
        "free": [
            "Profil",
            "1-rezyume",
            "Har ko'nikmadan 1-test",
            "Darsdan keyingi qayta test",
        ],
        "paid": [
            {"item": "Keyingi rezyume", "price": "student_resume"},
            {"item": "Keyingi testlar", "price": "student_test"},
        ],
    },
    {
        "who": "Ish beruvchi",
        "free": ["1-AI qidiruv"],
        "paid": [
            {"item": "Har bir keyingi vakansiya", "price": "employer_vacancy"},
        ],
    },
]


def price_label(key):
    amount = PRICES.get(key)
    if amount is None:
        return UNSET_PRICE
    if amount == 0:
        return "Bepul"
    return f"{amount:,}".replace(",", " ") + f" {CURRENCY}"


def plans():
    """Sahifa uchun: har pullik qatorga narx matni qo'shiladi."""
    return [
        {**plan, "paid": [{**row, "price_label": price_label(row["price"]), "is_set": PRICES.get(row["price"]) is not None} for row in plan["paid"]]}
        for plan in PLANS
    ]
