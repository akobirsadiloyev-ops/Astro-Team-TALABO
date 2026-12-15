"""Kodda yozilgan o'quv kontenti: TZ «Mini dars» (COUNTIF va SUMIF) va AI ishlamaganda tayyor shablon rejalar.

DIQQAT: mini dars matni, jadval va mashq javoblari Excel o'qituvchisi tomonidan ko'rib chiqilishi kerak
(TZ: xato savol hakam oldida butun g'oyani buzadi). Javoblar quyidagi jadval bo'yicha qo'lda hisoblangan.
To'g'ri javob faqat shu faylda va serverda ishlatiladi, brauzerga public_exercise() ketadi.
"""

MINI_LESSON_ID = "excel-countif-sumif"
PASS_PERCENT = 80  # TZ: 5 tadan 4 ta

# 8 qatorli savdo jadvali. Excelda 1-qator sarlavha, ma'lumot 2–9-qatorlarda.
SALES_COLUMNS = [("A", "Sotuvchi"), ("B", "Shahar"), ("C", "Mahsulot"), ("D", "Summa, ming so'm")]
SALES_ROWS = [
    (2, "Aziz", "Buxoro", "Printer", 1200),
    (3, "Malika", "Kogon", "Monitor", 900),
    (4, "Aziz", "Buxoro", "Monitor", 850),
    (5, "Javlon", "G'ijduvon", "Printer", 950),
    (6, "Malika", "Buxoro", "Sichqoncha", 150),
    (7, "Aziz", "Kogon", "Printer", 1250),
    (8, "Javlon", "Buxoro", "Klaviatura", 300),
    (9, "Malika", "Kogon", "Printer", 1300),
]

# Yarim sahifa: har band alohida paragraf.
MINI_LESSON_TEXT = [
    "COUNTIF shartga mos kataklar sonini sanaydi. Yozilishi: =COUNTIF(diapazon; shart). "
    "Masalan, =COUNTIF(B2:B9;\"Buxoro\") B ustunida «Buxoro» necha marta yozilganini sanaydi.",
    "Shart matn, son yoki taqqoslash bo'lishi mumkin: \">1000\", \"<500\", \"<>Kogon\". "
    "Taqqoslash belgisi son bilan birga qo'shtirnoq ichida yoziladi. Katta-kichik harf farq qilmaydi: "
    "\"buxoro\" ham «Buxoro» ga mos keladi.",
    "SUMIF shartga mos qatorlardagi sonlarni qo'shadi. Yozilishi: =SUMIF(shart diapazoni; shart; yig'indi diapazoni). "
    "Masalan, =SUMIF(A2:A9;\"Aziz\";D2:D9) A ustunida «Aziz» turgan qatorlarning D ustunidagi summalarini qo'shadi.",
    "Shart diapazoni va yig'indi diapazoni bir xil qatorlarni olishi kerak: A2:A9 bo'lsa D2:D9. "
    "Yig'indi diapazoni yozilmasa, Excel shart diapazonining o'zini qo'shadi: =SUMIF(D2:D9;\">1000\") "
    "1000 dan katta summalarni qo'shadi.",
    "Shartni katakdan ham olish mumkin: =COUNTIF(B2:B9;F1). Bir nechta shart kerak bo'lsa COUNTIFS va SUMIFS ishlatiladi.",
    "Ba'zi kompyuterlarda formulada «;» o'rniga «,» yoziladi: bu Windows til sozlamasiga bog'liq.",
]

# type: number (son kiritiladi) yoki choice (bitta variant). answer/correct brauzerga ketmaydi.
MINI_LESSON_EXERCISE = [
    {"type": "number", "text": "=COUNTIF(B2:B9;\"Buxoro\") qanday natija beradi?", "answer": 4},
    {"type": "number", "text": "=COUNTIF(D2:D9;\">1000\") qanday natija beradi?", "answer": 3},
    {"type": "number", "text": "=SUMIF(A2:A9;\"Aziz\";D2:D9) qanday natija beradi?", "answer": 3300},
    {"type": "number", "text": "=SUMIF(B2:B9;\"Kogon\";D2:D9) qanday natija beradi?", "answer": 3450},
    {
        "type": "choice",
        "text": "Printer sotuvlarining jami summasini qaysi formula hisoblaydi?",
        "options": [
            "=COUNTIF(C2:C9;\"Printer\")",
            "=SUMIF(C2:C9;\"Printer\";D2:D9)",
            "=SUMIF(D2:D9;\"Printer\";C2:C9)",
            "=SUM(C2:C9;\"Printer\")",
        ],
        "correct": 1,
    },
]

# Ko'nikma kodi → tayyor mini dars. Rejaning 1-darsi shu bo'ladi.
FIXED_LESSONS = {
    "excel": {"id": MINI_LESSON_ID, "title": "COUNTIF va SUMIF", "module": "Excel: COUNTIF va SUMIF"},
}


def fixed_lesson(skill_code):
    return FIXED_LESSONS.get(skill_code)


def is_mini_lesson(lesson_id):
    return lesson_id == MINI_LESSON_ID


def public_exercise():
    """Brauzerga ketadigan mashq: savol matni, turi va variantlar. answer va correct yo'q."""
    return [{"type": q["type"], "text": q["text"], "options": list(q.get("options", []))} for q in MINI_LESSON_EXERCISE]


# AI ishlamaganda: tayyor shablon reja. Mavzular TZ «Excel savol banki» darajalaridan olingan.
EXCEL_TEMPLATES = {
    2: [
        ("Asosiy formulalar", ["AVERAGE, COUNT, MAX va MIN", "ROUND va foiz hisoblash"]),
        ("Manzil va jadval", ["Nisbiy manzil: formulani nusxalash", "Saralash va filtr"]),
        ("Jadvalni tartibga solish", ["Tor ustun va ##### belgisi"]),
    ],
    3: [
        ("Shart bo'yicha sanash va yig'indi", ["AVERAGEIF: shart bo'yicha o'rtacha"]),
        ("Mantiq va manzillar", ["IF bilan shartli natija", "Absolyut manzil: $A$1"]),
        ("Jadvallarni bog'lash va xulosa", ["VLOOKUP bilan qiymat topish", "Pivot jadval asoslari"]),
    ],
    4: [
        ("Bir nechta shart", ["SUMIFS va COUNTIFS"]),
        ("Qidirish formulalari", ["INDEX va MATCH", "IFERROR bilan xatoni ushlash"]),
        ("Murakkab formulalar", ["Ichma-ich IF", "Aralash manzil va SUMPRODUCT"]),
    ],
}

ELECTRIC_TEMPLATE = [
    ("Xavfsizlik va belgilar", ["Sxemadagi shartli belgilar", "PE simi va yerga ulash"]),
    ("O'lchash va ulash", ["Ampermetr va voltmetrni to'g'ri ulash", "Om qonuni va quvvat"]),
    ("Shchit va himoya", ["Avtomat va UZO vazifasi", "Avtomat uzilishining sabablari"]),
]


def template_weeks(skill, to_level):
    """[(mavzu, [dars nomlari])] × 3. Mini dars bu ro'yxatga kirmaydi, uni reja yig'uvchi qo'shadi."""
    if skill.code == "excel":
        return EXCEL_TEMPLATES.get(to_level, EXCEL_TEMPLATES[3])
    if skill.code == "electric":
        return ELECTRIC_TEMPLATE
    target = skill.level_label(to_level)
    return [
        (f"{skill.name}: asoslarni takrorlash", [f"{skill.name}: oldingi daraja mavzulari"]),
        (f"{target} darajasi mavzulari", [f"{skill.name}: {target} darajasidagi yangi mavzular"]),
        ("Amaliy mashq", [f"{skill.name}: amaliy topshiriq"]),
    ]
