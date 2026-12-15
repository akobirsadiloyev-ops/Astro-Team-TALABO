"""Testlar uchun yordamchilar. Excel banki faqat test ichida yasaladi, seed fayliga tushmaydi."""

import json
import tempfile
from pathlib import Path

from skills.seed import load_questions

LEVELS = {"A1": 6, "A2": 9, "B1": 9, "B2": 6}


def excel_bank_rows():
    """Excel fayl formatidagi 30 ta savol: level "A1".."B2", correct bitta son, type yo'q."""
    rows = []
    n = 0
    for level, count in LEVELS.items():
        for _ in range(count):
            n += 1
            rows.append(
                {
                    "id": f"excel-test-{n:02d}",
                    "skill": "excel",
                    "level": level,
                    "text": f"Sinov savoli {n}",
                    "options": ["=SUM()", "=COUNTIF()", "=COUNT()", "=MAX()"],
                    "correct": n % 4,
                    "followup": f"Sinov followup {n}: nega shunday?",
                }
            )
    return rows


def load_excel_bank():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "questions_excel.json"
        path.write_text(json.dumps(excel_bank_rows(), ensure_ascii=False), encoding="utf-8")
        return load_questions([path])


def correct_post(question):
    """Savolning to'g'ri javobini forma ko'rinishida qaytaradi."""
    data = question.data
    if question.type == "choice":
        return {"option": [str(i) for i in data["correct"]]}
    if question.type == "assign":
        return {f"slot_{slot}": str(card) for slot, card in data["answer"].items()}
    return {"value": str(data["value"])}
