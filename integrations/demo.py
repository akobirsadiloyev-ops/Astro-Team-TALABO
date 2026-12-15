import json
from functools import lru_cache

from django.conf import settings


@lru_cache
def demo_data():
    """seed/demo.json: o'ylab topilgan talabalar, korxonalar va nazoratchilar."""
    with open(settings.SEED_DIR / "demo.json", encoding="utf-8") as f:
        return json.load(f)
