# TALABO

Talaba testni OTM nazoratida topshiradi, natijani tizim chiqaradi, ish beruvchi uni reytingda ko'radi.

- **Sayt:** https://talabo.serverup.uz
- **Kod:** https://github.com/akobirsadiloyev-ops/Astro-Team-TALABO

## Muammo

Ish beruvchi bitiruvchining rezyumesiga ishonmaydi. Buning ikki sababi bor: bilim tekshirilmagan, qog'ozdagi tasdiqni esa tanish-bilish orqali olish mumkin.

## Yechim va asosiy farq

Bilimni hech bir odam tasdiqlamaydi. Daraja, ball, ishonch balli va moslik foizini faqat kod hisoblaydi. OTM natijani emas, test sharoitini nazorat qiladi.

| Kim | Qila oladi | Qila olmaydi |
| --- | --- | --- |
| Talaba | Test va AI suhbatdan o'tadi | Natijani o'chirish yoki yashirish |
| OTM nazoratchisi | Seans ochadi, kim o'tirganini ko'radi | Savol, javob, ball va darajani ko'rish |
| Ish beruvchi | Daraja, ishonch balli va izohni ko'radi | Natijani o'zgartirish |
| Admin | Savol bankini boshqaradi | Natija, ball va jurnalni o'zgartirish (admin panelda faqat o'qiladi) |

Har bir muhim amal jurnalga (`AuditLog`) yoziladi. Jurnal yozuvini o'zgartirib ham, o'chirib ham bo'lmaydi.

## Demo: rollar va ssenariy

Uch rol bitta brauzerda alohida ishlaydi: bir oynada talaba, boshqasida nazoratchi bo'lib kirish mumkin.

| Rol | Qanday kiriladi | Nima ko'rinadi |
| --- | --- | --- |
| Talaba (telefon) | «OneID (demo)» ro'yxatidan, masalan Dilnoza Rahimova | Profil, test, natija, mos ishlar, o'quv reja |
| Ish beruvchi (kompyuter) | STIR `999000001` (Rustam, bo'sh kabinet) yoki `999000003` (5 ta tayyor vakansiya), `999000002` (elektrik) | Vakansiya formasi, nomzodlar reytingi |
| OTM nazoratchisi | «OneID (demo)» ro'yxatidan Nodira Xasanova | Seans kodi, xonadagi talabalar |

Bosh sahifadagi «Qayta boshlash» tugmasi demo ma'lumotni boshlang'ich holatga qaytaradi. Haqiqiy foydalanuvchilarning natijalariga tegmaydi.

**Ssenariy:**
1. Rustam «Ofis menejeri» vakansiyasini joylaydi: Excel B1, ingliz tili B1, kompyuter B1, Buxoro. Reyting: Madina 88%, Dilnoza 72%, Sardor 71%, Javohir 68%.
2. Dilnoza vakansiyani ochadi va sababini ko'radi: Excel darajasi A2, kerak B1. O'quv reja va mini darsdan o'tadi, sertifikat va bepul qayta test oladi.
3. Nazoratchi seans ochadi. Dilnoza ekrandagi kodni kiritib, Excel testini OTM nazoratida topshiradi.
4. Dilnoza Excel B1 oladi: ishonch balli 50, moslik 91%, reytingda birinchi o'rin. AI suhbatdan ham o'tsa, natija yana oshadi.
5. Elektrik montajchi vakansiyasida korxona savoli hal qiladi: Jasur 92%, Bekzod 85%, Otabek 33%.

## Ishlaydigan funksiyalar

### Talaba
- **Kirish.** «OneID (demo)» ro'yxati yoki «O'zim sinab ko'raman». Ikkinchisida faqat taxallus kiritiladi, PIN ixtiyoriy va shu PIN bilan qaytib kirish mumkin. Familiya, telefon va JSHSHIR so'ralmaydi.
- **Profil.** Har ko'nikma bo'yicha daraja, ishonch balli va «Online» yoki «OTM nazoratida» belgisi.
- **Excel testi.** 30 savollik bankdan har urinishda 10 ta savol. 3 ta urinishgacha savollar takrorlanmaydi.
- **Elektrik testi.** 10 ta savol, 6 xil savol turi: rasmli variant, bir nechta javob, moslashtirish, tartiblash, chizmaga nom qo'yish, son kiritish. Telefonda sudrash shart emas: avval karta, keyin joy bosiladi.
- **Test qoidalari:**
  - har darajadan kerakli sonda tasodifiy savol (2/3/3/2);
  - vaqtni server hisoblaydi, vaqt tugasa savol 0 ball oladi, orqaga qaytish yo'q;
  - sahifa ko'rinmay qolsa tabdan chiqish sanaladi, uchinchisida test bekor bo'ladi;
  - to'g'ri javob brauzerga hech qachon yuborilmaydi.
- **AI suhbat.** Testdan keyin 2 ta savol beriladi, har biriga 90 soniya. Javob yoziladi yoki ovoz bilan aytiladi, matnni qo'yish (paste) o'chiq. Har javob 0–5 ball oladi. Jami 4 dan past bo'lsa daraja bir pog'ona tushadi, AI darajani hech qachon oshirmaydi.
- **Natija.** Daraja, ball va ishonch balli qanday chiqqani ko'rinadi. Talaba 1–5 baho va izoh qoldiradi.
- **Mos ishlar.** Vakansiyalar talabaning moslik foizi bilan ko'rinadi. Vakansiya sahifasida talab va talabaning darajasi yonma-yon turadi, yetmagan ko'nikma qizil bilan belgilanadi. «Yo'l ko'rsatuvchi» kartasi: ko'nikma bir pog'ona ko'tarilsa nechta vakansiyada 80% dan o'tishini kod bazadan sanaydi.
- **O'quv reja.** AI 3 haftalik reja tuzadi. AI ishlamasa tayyor shablon reja beriladi va bu ekranda yozib qo'yiladi.
- **Mini dars va sertifikat.** Mini dars mavzusi COUNTIF va SUMIF: tushuntirish, 8 qatorli jadval va 5 savollik mashq. 5 tadan 4 ta to'g'ri javob (80%) bo'lsa sertifikat ID beriladi va bitta bepul qayta test ochiladi. Sertifikat modul tugaganini bildiradi, darajani oshirmaydi.
- **Ariza.** Talaba ish sharoitiga «Tayyorman» yoki «Tayyor emasman» deydi va korxona savollariga javob yozadi: 90 soniya, paste o'chiq.
- **Taklif.** Ish beruvchi yuborgan taklifni qabul qiladi yoki rad etadi.
- **Rezyume.** Chop etiladigan rezyume faqat tizimdagi natijalardan tuziladi, hech narsa qo'shib yozilmaydi.
- **To'lov qoidasi.** Har ko'nikmadan 1-test va darsdan keyingi qayta test bepul. Keyingi urinishda «Pullik (demo)» oynasi chiqadi, pul yechilmaydi.

### Ish beruvchi
- **Kirish.** Demo STIR, yoki korxona nomi, STIR va parol bilan ro'yxatdan o'tish. Noto'g'ri parol urinishlari cheklangan (brute-force himoyasi).
- **Vakansiya.** Forma qo'lda to'ldiriladi. AI ulangan bo'lsa, ish beruvchi matn yozadi yoki gapiradi, AI formani to'ldiradi, odam tahrirlaydi.
- **Korxona savollari.** 3 tagacha savol, har biriga «yaxshi javobda nima bo'lishi kerak» mezoni yoziladi. Mezonsiz savol saqlanmaydi. Ish sharoiti belgilanadi: og'ir yuk, balandlik, tungi smena, ochiq havo.
- **Nomzodlar reytingi:**
  - moslik foizi va «Nega mos?» izohi (har ko'nikma ✓/✕ va formula);
  - «Faqat OTM nazoratida» filtri;
  - javob bermaganlar alohida «Javob kutilmoqda» guruhida;
  - AI xulosasi: AI'ga ism emas, faqat «Nomzod 1..N» va raqamlar yuboriladi;
  - nomzod rezyumesini chop etish va ish taklifini yuborish.

### OTM nazoratchisi
- 6 xonali seans kodi har 60 soniyada yangilanadi, oldingi kod yana 60 soniya qabul qilinadi.
- Seans ko'pi bilan 60 daqiqa ochiq turadi.
- Kod faqat nazoratchi bilan bir xil public IP dan qabul qilinadi.
- Ekran har 3 soniyada yangilanadi. Unda faqat ism, nechanchi savol, tab chiqishlari va holat bor. Savol, javob, ball va daraja ko'rinmaydi.
- OTM nazoratidagi test ishonch balliga +30 qo'shadi.

### Umumiy
- **`/holat`.** Faqat haqiqiy foydalanuvchilar (`is_demo=False`) har safar bazadan sanaladi:
  - talabalar va korxonalar soni;
  - boshlangan va tugatilgan testlar va tugatish foizi;
  - fikrlar soni va o'rtacha baho;
  - faol vakansiyalar.

  Demo odamlar sanalmaydi, qo'lda yozilgan raqam yo'q. JSON ko'rinishi ham bor.
- **`/narxlar`.** TZ dagi to'lov jadvali. Narxlar hali belgilanmagan, to'lov ulanmagan.
- **Demo va haqiqiy foydalanuvchi ajratilgan.** Demo reytingda faqat demo nomzodlar, haqiqiy korxona reytingida faqat haqiqiy sinovchilar chiqadi.

Repo'dagi savollar demo uchun. Haqiqiy savol banki yopiq saqlanadi.

## Formulalar

Foizni ham, darajani ham kod hisoblaydi, AI emas. Yaxlitlash oddiy: 0,5 yuqoriga.

| Nima | Formula |
| --- | --- |
| Test bali | Savol darajasi 1–4 ball beradi, jami 25. Joylashtirish savolida to'g'ri joylar ulushi olinadi: 4 tadan 3 tasi to'g'ri bo'lsa 0,75 |
| Daraja | 2–7: A1, 8–13: A2, 14–20: B1, 21–25: B2; kasblarda 1–4-daraja. 0–1 ballda daraja berilmaydi |
| Ishonch balli | I = 5S + max(0, 20 − 10T) + 30N. S: AI suhbat bali (0–10), T: tabdan chiqishlar, N: OTM nazorati. Nazoratsiz 70 dan oshmaydi |
| Moslik | M = 60·B/n + 30·Ī/100 + 10J. B/n: talabdan nechtasi yetadi, Ī: o'rtacha ishonch balli, J: viloyat mos yoki ish masofaviy |
| Korxona savollari bilan | M' = 0,7M + 0,3K. K: korxona savollariga AI bahosi, 0–100. Savol bo'lmasa M o'zgarmaydi |

## AI nima qiladi va nima qilmaydi

AI faqat matn bilan ishlaydi: savol beradi, javobni mezon bo'yicha baholaydi, reja va izoh yozadi. Daraja, ishonch balli va moslik foizini kod hisoblaydi.

| Funksiya | AI ishlamasa |
| --- | --- |
| Vakansiya matnidan forma | Formani ish beruvchi o'zi to'ldiradi |
| Suhbat savollari | Savol bankidagi tayyor savol beriladi |
| Suhbat va korxona savoli bahosi | Ball to'qilmaydi: daraja test bo'yicha qoladi, korxona savoliga javob bergan nomzod «Javob kutilmoqda» guruhida turadi |
| O'quv reja | Tayyor shablon reja |
| Reyting xulosasi, moslik izohi | Kod hisobi ko'rsatiladi, «AI hozir javob bermadi» deb yoziladi |

Himoya:
- AI'ga talabaning ismi va shaxsiy ma'lumoti yuborilmaydi.
- Talaba yozgan matn buyruq sifatida bajarilmaydi.
- AI javobi JSON sxema bo'yicha tekshiriladi.
- Kutish vaqti 15 soniya, 1 marta qayta urinish, keyin zaxira yo'l.
- Bitta brauzer sessiyasidan kuniga ko'pi bilan 20 ta AI so'rovi o'tadi.

## Arxitektura

Bitta Django ilovasi, sahifalar server shablonlari bilan chiqadi. Tashqi tizimlar alohida modul ortida turadi: demo'dan haqiqiyga o'tishda `.env` dagi bitta qator o'zgaradi, qolgan kod o'zgarmaydi.

```mermaid
flowchart LR
    T["Talaba<br/>telefon"] --> C
    B["Ish beruvchi<br/>kompyuter"] --> C
    O["OTM nazoratchisi"] --> C
    C["Caddy<br/>HTTPS, haqiqiy IP"] --> G["gunicorn<br/>127.0.0.1:8010"]
    G --> D
    subgraph D["Django"]
        A["accounts<br/>rollar, kirish, /holat"]
        P["proctoring<br/>seans, kod, jurnal"]
        S["skills<br/>test, scoring.py"]
        J["jobs<br/>vakansiya, matching.py"]
        L["learning<br/>reja, dars, sertifikat"]
        P --> S
        S --> J
        J --> L
        L --> S
    end
    D --> DB[("PostgreSQL<br/>kompyuterda SQLite")]
    D -.-> AI["ai/client.py<br/>Claude API"]
    A -.-> I["IdentityProvider<br/>demo → OneID"]
    A -.-> R["CompanyRegistry<br/>demo STIR → soliq bazasi"]
```

| Papka | Vazifasi |
| --- | --- |
| `accounts/` | Rollar, demo va haqiqiy kirish, `/holat`, narxlar, rezyume, `demo_reset` |
| `skills/` | Savol banki, test oqimi, AI suhbat, `scoring.py`, bepul qayta test |
| `proctoring/` | OTM seansi, aylanuvchi kod, IP tekshiruvi, jurnal |
| `jobs/` | Vakansiya, korxona savollari, ariza, taklif, `matching.py`, moslik tahlili |
| `learning/` | O'quv reja, mini dars, sertifikat |
| `feedback/` | Natija sahifasidagi fikr |
| `ai/` | Yagona Claude mijozi (`client.py`) va har funksiyaning promptlari |
| `integrations/` | `IdentityProvider` va `CompanyRegistry` (hozir demo) |
| `seed/` | Savol banklari va `demo.json` |
| `tests/` | Unit testlar |

## Testlar

`tests/` papkasida 320 ta unit test bor, AI ular ichida mock qilingan. Ular quyidagilarni tekshiradi:
- reyting raqamlari: 88, 72, 71, 68 va 92, 85, 33;
- ball chegaralari: 14 ball = B1, 13 ball = A2;
- 4 tadan 3 tasi to'g'ri = 0,75;
- uchinchi tab chiqishida test bekor bo'lishi;
- to'g'ri javob sahifada yo'qligi;
- OTM kodi: noto'g'ri, eskirgan va boshqa tarmoqdan kiritilgan kod rad etilishi;
- admin natijani o'zgartira olmasligi;
- AI kalitisiz sayt ishlashi;
- `/holat` demo odamlarni sanamasligi.

```bat
.venv\Scripts\python manage.py test tests
```

## Ishga tushirish

Kompyuterda (Windows):

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py demo_reset
.venv\Scripts\python manage.py runserver
```

`.env` da `SECRET_KEY` ni to'ldiring va `DEBUG=True` qiling. AI ixtiyoriy: `ANTHROPIC_API_KEY` ga kalit yozing va `AI_MODEL=claude-sonnet-5` qiling. Kalit bo'lmasa sayt AI'siz ishlaydi.

Serverda (Ubuntu 24.04):
- `DATABASE_URL` PostgreSQL'ga yo'naltiriladi va `DEBUG=False` qilinadi.
- Gunicorn `127.0.0.1:8010` da ishlaydi, oldida Caddy turadi.
- Har yangilanishda: `git pull`, `pip install -r requirements.txt`, `migrate`, `demo_reset`, `collectstatic`, keyin `talabo.service` qayta ishga tushiriladi.

## Demo rejimda nima soxta

- **OneID.** Haqiqiy kirish yo'q, o'ylab topilgan talabalar ro'yxatidan tanlanadi.
- **STIR.** Soliq bazasida tekshirilmaydi.
- **Demo ma'lumotlar.** Odamlar, korxonalar va maoshlar o'ylab topilgan. Demo nomzodlarning boshlang'ich natijalari test topshirilmasdan `seed/demo.json` dan yoziladi.
- **To'lov.** Pul yechilmaydi: «Pullik (demo)» oynasidan keyin test bepul davom etadi. Narxlar hali belgilanmagan.
- **AI.** Kalit qo'yilmasa AI funksiyalari o'chiq va sahifa buni ochiq aytadi. Soxta ball yoki soxta natija ko'rsatilmaydi.

Haqiqiy JSHSHIR, pasport va telefon raqami hech qayerda so'ralmaydi.

## Aniqlik

99,9% aniqlik va'da qilinmaydi.

**Kafolat:** bir xil javob doim bir xil ball oladi, natijani hech kim o'zgartira olmaydi, har ball qanday chiqqani ko'rinadi.

**O'lchanadi:** 10 ta savol faqat taxminiy daraja beradi, shuning uchun AI suhbat bor. Haqiqiy aniqlik pilotda o'lchanadi.

## Keyingi bosqich

- Real OneID, STIR (soliq bazasi) va HEMIS
- Haqiqiy to'lov
- Rasch modeli: pilotdagi javoblardan savol qiyinligini hisoblash
- Ikki daraja chegarasida turgan nomzodga qo'shimcha 10 ta savol
- Ingliz tili va 1C testlari: savollar bazaga qo'shiladi, yangi kod kerak emas
- Nazoratchini boshqa OTM'dan tasodifiy tayinlash va shubhali seanslarni qayta tekshirish
- Korxonadagi sinov kuni natijasi va 30/90 kundan keyingi «Mamnunmisiz?» so'rovi
- OTM uchun to'liq hisobot paneli

Kamera nazorati ataylab yo'q: yuz tasviri biometrik ma'lumot va u qonun bo'yicha O'zbekiston hududida saqlanishi shart.

## Jamoa

| Kim | Roli |
| --- | --- |
| Akobir | CTO: kod, arxitektura, deploy |
| Sevinch | CPO: mahsulot, savol banki sifati, qabul sinovi |
| Fatxiddin | CEO: biznes, HR va OTM bilan aloqa, pilot |
| Madinabonu | CMO: talabalar bilan sinov, video, taqdimot |
