# TALABO

Talaba testni OTM nazoratida topshiradi, natijani tizim chiqaradi, ish beruvchi uni reytingda ko'radi.

**Link:** https://talabo.serverup.uz

## Muammo

Ish beruvchi bitiruvchining rezyumesiga ishonmaydi. Buning ikki sababi bor: bilim tekshirilmagan, qog'ozdagi tasdiqni esa tanish-bilish orqali olish mumkin.

## Asosiy farq

Bilimni hech bir odam tasdiqlamaydi. Daraja, ball va ishonch ballini faqat kod hisoblaydi. OTM esa natijani emas, test sharoitini nazorat qiladi: nazoratchi kim o'tirganini ko'radi, lekin savol, javob va ballni ko'rmaydi. Natijani o'zgartiradigan tugma hech kimda yo'q, admin panelda ham.

## Demo rollar

Uch rol bitta brauzerda alohida ishlaydi: bir oynada talaba, boshqasida nazoratchi bo'lib kirish mumkin.

| Rol | Qanday kiriladi | Nima qiladi |
| --- | --- | --- |
| Talaba (telefon) | «OneID (demo)» ro'yxatidan, masalan Dilnoza Rahimova | Test topshiradi, natija va profilini ko'radi |
| Ish beruvchi (kompyuter) | STIR `999000001` (Rustam, bo'sh kabinet) yoki `999000003` (5 ta tayyor vakansiya) | Vakansiya joylaydi, nomzodlar reytingini ko'radi |
| OTM nazoratchisi | «OneID (demo)» ro'yxatidan Nodira Xasanova | Seans ochadi, kodni ko'rsatadi, xonani kuzatadi |

Bosh sahifadagi «Qayta boshlash» tugmasi demo ma'lumotni boshlang'ich holatga qaytaradi. Haqiqiy foydalanuvchilarning natijalariga tegmaydi.

**Demo ssenariy:**
1. Rustam «Ofis menejeri» vakansiyasini joylaydi (forma yoki AI matn orqali): Excel B1, ingliz tili B1, kompyuter B1, Buxoro. Reyting: Madina 88%, Dilnoza 72%, Sardor 71%, Javohir 68%.
2. Nazoratchi seans ochadi. Dilnoza ekrandagi kodni kiritib, Excel testini OTM nazoratida topshiradi.
3. Dilnoza Excel B1 olsa, ishonch balli 50, moslik 91% bo'ladi va u reytingda birinchi o'ringa chiqadi.

## Ishlaydigan funksiyalar

- **Demo kirish va profil.** Talabaning ko'nikmalari, darajasi, ishonch balli, «Online» yoki «OTM nazoratida» belgisi.
- **Excel testi.** 30 savollik bankdan har urinishda 10 ta savol, 3 ta urinishgacha takrorlanmaydi.
- **Elektrik testi.** 10 ta savol, 3 xil mexanika va 6 xil savol turi: rasmli variant, bir nechta javob, moslashtirish, tartiblash, chizmaga nom qo'yish, son kiritish. Telefonda sudrash shart emas: avval karta, keyin joy bosiladi.
- **Test qoidalari:**
  - har darajadan kerakli sonda tasodifiy savol (2/3/3/2), qayta testda oldingi savollar takrorlanmaydi;
  - vaqtni server hisoblaydi, vaqt tugasa savol 0 ball oladi, orqaga qaytish yo'q;
  - sahifa ko'rinmay qolsa tabdan chiqish sanaladi, uchinchisida test bekor bo'ladi;
  - to'g'ri javob brauzerga hech qachon yuborilmaydi.
- **Ball, daraja va ishonch balli.** Natija sahifasi har ball qanday chiqqanini ko'rsatadi.
- **OTM nazorat seansi:**
  - 6 xonali kod har 60 soniyada yangilanadi, oldingi kod yana 60 soniya qabul qilinadi;
  - seans ko'pi bilan 60 daqiqa ochiq turadi;
  - kod faqat nazoratchi bilan bir xil public IP dan qabul qilinadi;
  - nazoratchi ekrani har 3 soniyada yangilanadi va faqat ism, nechanchi savol, tab chiqishlari hamda holatni ko'rsatadi;
  - nazoratdagi test ishonch balliga +30 qo'shadi.
- **Vakansiya formasi** (qo'lda to'ldiriladi), **nomzodlar reytingi**, «Nega mos?» izohi va «Faqat OTM nazoratida» filtri.
- **Jurnal.** Kirish, seans ochish va yopish, test boshlanishi, tab chiqishi, rad etilgan kod va boshqa amallar `AuditLog` ga yoziladi. Jurnalni o'zgartirib ham, o'chirib ham bo'lmaydi.
- **Admin panel.** Savol banki boshqariladi. Natija, urinish, seans va jurnal faqat o'qiladi.
- **Korxona savollari va ariza.** Ish beruvchi 3 tagacha savol va har biriga mezon qo'shadi; mezonsiz savol saqlanmaydi. Ish sharoiti (og'ir yuk, balandlik, tungi smena, ochiq havo) nomzodning «O'zi bildirgan» javobi sifatida ko'rinadi. Talaba `/t/ishlar/` da mos ishlarni ko'radi va `/t/ariza/<id>/` da javob yozadi (90 soniya, paste o'chiq). Savolli vakansiyada M' = 0,7M + 0,3K; javob bermaganlar «Javob kutilmoqda» guruhida. Elektrik demo reytingi: Jasur 92%, Bekzod 85%, Otabek 33%.
- **AI (kalit `.env` da bo'lsa).** Testdan keyin AI suhbat: 2 savol, 90 soniya, paste o'chiq, 0–5 ball; jami 4 dan past bo'lsa daraja bir pog'ona tushadi, AI darajani hech qachon oshirmaydi. Vakansiya formasida matn yoki ovoz (uz-UZ) bo'yicha AI formani to'ldiradi, odam tahrirlaydi. AI korxona savollariga javobni mezon bo'yicha baholaydi. Kalit bo'lmasa yoki AI javob bermasa sayt ishlashda davom etadi, soxta ball qo'yilmaydi.
- **Testlar.** `tests/` papkasida 96 ta unit test (AI mock qilingan). Ular reyting raqamlarini, ball chegaralarini, tab chiqishini, OTM kodini va Caddy ortidagi sozlamalarni tekshiradi.

Repo'dagi savollar demo uchun. Haqiqiy savol banki yopiq saqlanadi.

## Formulalar

Foizni ham, darajani ham kod hisoblaydi, AI emas.

| Nima | Formula |
| --- | --- |
| Test bali | Savol darajasi 1–4 ball beradi, jami 25. Joylashtirish savolida to'g'ri joylar ulushi olinadi: 4 tadan 3 tasi to'g'ri bo'lsa 0,75 |
| Daraja | 2–7: A1, 8–13: A2, 14–20: B1, 21–25: B2. Kasblarda 1–4-daraja |
| Ishonch balli | I = 5S + max(0, 20 − 10T) + 30N. S: AI suhbat bali, T: tabdan chiqishlar, N: OTM nazorati |
| Moslik | M = 60·B/n + 30·Ī/100 + 10J, 0,5 yuqoriga yaxlitlanadi |

## Arxitektura

Bitta Django ilovasi, sahifalar server shablonlari bilan chiqadi. Tashqi tizimlar alohida modul ortida turadi: demo'dan haqiqiyga o'tishda `.env` dagi bitta qator o'zgaradi, qolgan kod o'zgarmaydi.

```mermaid
flowchart LR
    T["Talaba<br/>telefon"] --> C
    B["Ish beruvchi<br/>kompyuter"] --> C
    O["OTM nazoratchisi"] --> C
    C["Caddy<br/>HTTPS, haqiqiy IP"] --> G["gunicorn<br/>127.0.0.1:8010"]
    subgraph D["Django"]
        A["accounts<br/>uch rol, sessiya"]
        S["skills<br/>test, scoring.py"]
        P["proctoring<br/>seans, kod, jurnal"]
        J["jobs<br/>vakansiya, matching.py"]
        P --> S
        S --> J
    end
    G --> D
    D --> DB[("PostgreSQL<br/>kompyuterda SQLite")]
    A -.-> I["IdentityProvider<br/>demo → OneID"]
    A -.-> R["CompanyRegistry<br/>demo STIR → soliq bazasi"]
```

| Papka | Vazifasi |
| --- | --- |
| `accounts/` | Talaba, ish beruvchi, nazoratchi, kirish, `demo_reset` |
| `skills/` | Savollar, test oqimi, `scoring.py` |
| `proctoring/` | OTM seansi, aylanuvchi kod, IP tekshiruvi, jurnal |
| `jobs/` | Vakansiya, reyting, `matching.py` |
| `integrations/` | `IdentityProvider` va `CompanyRegistry` (hozir demo) |
| `seed/` | Savol banklari va `demo.json` |
| `tests/` | Unit testlar |

## Ishga tushirish

Kompyuterda (Windows):

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env        # SECRET_KEY ni to'ldiring, DEBUG=True qiling
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py demo_reset
.venv\Scripts\python manage.py runserver
```

Testlar:

```bat
.venv\Scripts\python manage.py test tests
```

Serverda (Ubuntu 24.04): `DATABASE_URL` PostgreSQL'ga yo'naltiriladi va `DEBUG=False` qilinadi. Gunicorn `127.0.0.1:8010` da ishlaydi, oldida Caddy turadi. `migrate`, `demo_reset` va `collectstatic` dan keyin `talabo.service` qayta ishga tushiriladi.

## Demo rejimda nima soxta

- **OneID.** Haqiqiy kirish yo'q, o'ylab topilgan talabalar ro'yxatidan tanlanadi.
- **STIR.** Soliq bazasida tekshirilmaydi, har qanday 9 xonali raqam qabul qilinadi.
- **Demo ma'lumotlar.** Odamlar, korxonalar va maoshlar o'ylab topilgan. Demo nomzodlarning boshlang'ich natijalari test topshirilmasdan `seed/demo.json` dan yoziladi.
- **AI.** Kalit qo'yilmasa AI funksiyalari o'chiq: S = 0 va kulrang «AI suhbat: keyingi bosqich» belgisi turadi, vakansiya qo'lda to'ldiriladi, korxona savollariga javob baholanmaydi.
- **To'lov.** Hech qanday to'lov va limit yo'q.

Haqiqiy JSHSHIR, pasport va telefon raqami hech qayerda so'ralmaydi.

## Keyingi bosqich

- O'quv reja, mini dars va bepul qayta test
- Real OneID va STIR (soliq bazasi)

## Jamoa

Akobir (CTO), Sevinch (CPO), Fatxiddin (CEO), Madinabonu (CMO).
