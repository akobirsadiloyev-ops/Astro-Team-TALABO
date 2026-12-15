"""Moslik tahlili uchun AI izohi: talaba nimani birinchi o'rgansin.

Foiz, daraja va ishonch ballini kod hisoblagan, AI ularni faqat o'qiydi. AI'ga ism, viloyat va
korxona nomi yuborilmaydi: faqat vakansiya nomi, ko'nikmalar va sonlar. AI ishlamasa None qaytadi,
sahifa kod tahlilini ko'rsatadi va «AI hozir javob bermadi» deydi.
"""

import json

from . import client

MAX_TEXT = 500
MAX_STEP = 160
MAX_STEPS = 3

SYSTEM = (
    "Sen talabaga ish talablari bo'yicha nimani birinchi o'rganish kerakligini qisqa tushuntirasan. "
    "Moslik foizi, daraja va ishonch ballini tizim kodi hisoblagan: ularni o'zgartirma, yangi foiz, ball "
    "yoki daraja to'qima, talabaga daraja va'da qilma. Faqat berilgan ko'nikmalar haqida yoz. "
    "«birinchi» maydonidagi ko'nikmadan boshlash kerakligini oddiy tilda asosla. "
    "O'zbek lotin alifbosida, sodda, 2–3 qisqa gap. Qadamlar amaliy bo'lsin (nimani mashq qilish). "
    'Javob: {"text": "2–3 gaplik izoh", "steps": ["1-qadam", "2-qadam"]} (ko\'pi bilan 3 qadam)'
)


def _validate(data):
    text = data.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text yo'q")
    steps = data.get("steps") or []
    if not isinstance(steps, list):
        raise ValueError("steps ro'yxat emas")
    steps = [str(s).strip()[:MAX_STEP] for s in steps if str(s).strip()][:MAX_STEPS]
    return {"text": text.strip()[:MAX_TEXT], "steps": steps}


def explain_gaps(facts, request=None):
    """facts: kod tahlili (jobs.analysis.Analysis.ai_facts). {"text", "steps"} yoki None."""
    user = "Tahlil (JSON):\n" + json.dumps(facts, ensure_ascii=False)
    return client.ask_json(SYSTEM, user, _validate, request=request)
