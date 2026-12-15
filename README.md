# TALABO

**Bilimni odam emas, tizim tasdiqlaydi.** Talaba testni OTM nazoratida topshiradi, natijani tizim chiqaradi, ish beruvchi uni reytingda ko'radi. Natijaga hech kim tegolmaydi.

- **Sayt:** https://talabo.serverup.uz
- **Kod:** https://github.com/akobirsadiloyev-ops/Astro-Team-TALABO

| 3 | 17+ | 7 | 320 | 0 |
| :---: | :---: | :---: | :---: | :---: |
| rol: talaba, ish beruvchi, OTM | ishlaydigan ekran | xil savol turi | avtomatik test | natijani o'zgartiradigan tugma |

## Muammo

Ish beruvchi bitiruvchining rezyumesiga ishonmaydi. «Excel'ni yaxshi bilaman» degan gapni hech kim tekshirmagan, qog'ozdagi tasdiqni esa tanish-bilish orqali olish mumkin.

## Yechim

TALABO bilimni o'lchaydi va natijani himoya qiladi:

- **Test OTM nazoratida o'tadi.** Universitet kompyuter xonasida nazoratchi seans ochadi, talaba ekrandagi kodni kiritadi. Kod har 60 soniyada yangilanadi va faqat shu xona tarmog'idan qabul qilinadi.
- **Natijani faqat kod hisoblaydi.** Daraja, ball, ishonch balli va moslik foizi ochiq formula bilan chiqadi. Nazoratchi, ish beruvchi va admin uni o'zgartira olmaydi.
- **Ish beruvchi tekshirilgan natijani ko'radi.** Reytingda har nomzod nega mos ekani yoziladi, OTM nazoratida topshirganlar yashil belgi bilan ajralib turadi.
- **Rad javobi o'rniga o'sish yo'li.** Talaba nimasi yetmasligini ko'radi, AI o'quv reja tuzadi, mini dars va sertifikatdan keyin qayta test bepul.

| Kim | Qila oladi | Qila olmaydi |
| --- | --- | --- |
| Talaba | Test va AI suhbatdan o'tadi | Natijani o'chirish yoki yashirish |
| OTM nazoratchisi | Seans ochadi, kim o'tirganini ko'radi | Savol, javob, ball va darajani ko'rish |
| Ish beruvchi | Daraja, ishonch balli va izohni ko'radi | Natijani o'zgartirish |
| Admin | Savol bankini boshqaradi | Natija, ball va jurnalni o'zgartirish |

Har muhim amal jurnalga yoziladi. Jurnalni o'zgartirib ham, o'chirib ham bo'lmaydi.

## Demo: 3 daqiqada ko'ring

Uch rol bitta brauzerda alohida ishlaydi: bir oynada talaba, boshqasida nazoratchi bo'lib kirish mumkin.

| Rol | Qanday kiriladi |
| --- | --- |
| Talaba (telefon) | «OneID (demo)» ro'yxatidan, masalan Dilnoza Rahimova, yoki «O'zim sinab ko'raman» |
| Ish beruvchi (kompyuter) | STIR `999000001` (Rustam), `999000003` (5 ta tayyor vakansiya), `999000002` (elektrik) |
| OTM nazoratchisi | «OneID (demo)» ro'yxatidan Nodira Xasanova |

**Ssenariy:**
1. Rustam «Ofis menejeri» vakansiyasini joylaydi: Excel B1, ingliz tili B1, kompyuter B1, Buxoro. Reyting: Madina 88%, Dilnoza 72%, Sardor 71%, Javohir 68%.
2. Dilnoza sababini ko'radi: Excel darajasi A2, kerak B1. AI reja tuzadi, Dilnoza mini darsdan o'tib sertifikat oladi.
3. Nazoratchi seans ochadi. Dilnoza kodni kiritib, Excel testini OTM nazoratida topshiradi va B1 oladi.
4. Dilnoza Rustamning reytingida birinchi o'ringa chiqadi: 91%, AI suhbatdan keyin 95% gacha.
5. Elektrik montajchi vakansiyasida korxona savoli hal qiladi: Jasur 92%, Bekzod 85%, Otabek 33%.

Bosh sahifadagi «Qayta boshlash» tugmasi demo'ni boshlang'ich holatga qaytaradi. Haqiqiy foydalanuvchilar natijasiga tegmaydi.

## Imkoniyatlar

### Talaba
- **Tez kirish.** OneID (demo) yoki faqat taxallus va PIN. Familiya, telefon va JSHSHIR so'ralmaydi.
- **Profil.** Har ko'nikma bo'yicha daraja, ishonch balli va «OTM nazoratida» yoki «Online» belgisi.
- **Excel va elektrik testi.** Har urinishda bankdan 10 ta tasodifiy savol, qayta testda oldingilari takrorlanmaydi.
- **7 xil savol turi:**
  - bitta javob, bir nechta javob, rasmli variant;
  - moslashtirish, tartiblash, chizmaga nom qo'yish;
  - son kiritish.

  Telefonda sudrash shart emas: avval karta, keyin joy bosiladi.
- **Halol test:**
  - vaqtni server hisoblaydi va orqaga qaytish yo'q;
  - boshqa tabga o'tish sanaladi, uchinchisida test bekor bo'ladi;
  - to'g'ri javob brauzerga hech qachon yuborilmaydi.
- **AI suhbat.** Testdan keyin AI 2 ta savol beradi: «nega shunday?», «shart o'zgarsa-chi?». Javob yoziladi yoki ovoz bilan aytiladi, matnni nusxalab qo'yish o'chiq. Suhbat yomon o'tsa daraja bir pog'ona tushadi, AI darajani hech qachon oshirmaydi.
- **Shaffof natija.** Daraja, ball va ishonch balli qanday chiqqani qadam-baqadam ko'rinadi.
- **Mos ishlar va moslik tahlili.** Har vakansiya foiz bilan ko'rinadi, talab va talabaning darajasi yonma-yon turadi, yetmagan ko'nikma qizil bilan belgilanadi. «Yo'l ko'rsatuvchi» kartasi bitta ko'nikmani ko'tarsa nechta yangi vakansiya ochilishini sanaydi.
- **O'quv reja, mini dars va sertifikat.** AI 3 haftalik reja tuzadi. Mini darsdan keyin 5 savollik mashq bor: 5 tadan 4 tasiga to'g'ri javob bersa sertifikat va bepul qayta test beriladi.
- **Ariza.** Talaba ish sharoitiga javob beradi va korxona savollariga yozadi.
- **Taklif va rezyume.** Talaba ish beruvchining taklifini qabul qiladi yoki rad etadi. Rezyume faqat tasdiqlangan natijalardan tuziladi va chop etiladi.

### Ish beruvchi
- **Vakansiya bir gapda.** Ish beruvchi matn yozadi yoki ovoz bilan aytadi, AI formani to'ldiradi, ish beruvchi tekshirib joylaydi. Formani qo'lda ham to'ldirsa bo'ladi.
- **Korxonaning o'z savollari.** 3 tagacha savol, har biriga «yaxshi javob» mezoni. AI javobni shu mezon bo'yicha baholaydi va bu natija reytingga 30% ta'sir qiladi.
- **Ish sharoiti.** Og'ir yuk, balandlik, tungi smena, ochiq havo: nomzod har biriga o'zi «Tayyorman» yoki «Tayyor emasman» deydi.
- **Aqlli reyting:**
  - moslik foizi, «Nega mos?» izohi va «Faqat OTM nazoratida» filtri;
  - AI xulosasi;
  - rezyume chop etish;
  - bir tugma bilan ish taklifi.
- **Ikki xil kirish.** Demo STIR, yoki korxona nomi, STIR va parol bilan ro'yxatdan o'tish. Noto'g'ri parol bilan qayta-qayta urinish bloklanadi.

### OTM nazoratchisi
- **Seans.** Bir tugma bilan ochiladi, 6 xonali kod proyektordan o'qiladigan katta shriftda chiqadi.
- **Jonli ekran.** Har 3 soniyada yangilanadi: kim qaysi savolda, necha marta tabdan chiqqan, qaysi holatda.
- **Natijaga ta'sir yo'q.** Nazoratchi savol, javob, ball va darajani ko'rmaydi. Uning nazoratida topshirilgan test ishonch balliga +30 qo'shadi.

### Jamoa va investor uchun
- **`/holat`.** Haqiqiy foydalanuvchilar har safar bazadan sanaladi:
  - talabalar va korxonalar soni;
  - boshlangan va tugatilgan testlar va tugatish foizi;
  - o'rtacha baho;
  - faol vakansiyalar.

  Demo odamlar bu sonlarga kirmaydi.
- **`/narxlar`.** Kim uchun nima bepul, nima pullik.
- **Admin panel.** Savol banki boshqariladi, natija va jurnal faqat o'qiladi.

## Har qanday kasbga

Test mexanikasi kasbga bog'lanmagan: elektrik, payvandchi, oshpaz yoki buxgalter uchun savollar bazaga yuklanadi, yangi kod yozilmaydi. MVP'da ikkita yo'nalish ishlaydi: Excel va elektrik.

Repo'dagi savollar demo uchun. Haqiqiy savol banki yopiq saqlanadi.

## AI qanday ishlaydi

AI matn bilan ishlaydi:
- vakansiyani tushunadi;
- suhbat savolini beradi va javobni mezon bo'yicha baholaydi;
- o'quv reja va izoh yozadi.

Daraja, ishonch balli va moslik foizini esa kod hisoblaydi.

- **Shaxsiy ma'lumot himoyalangan.** AI'ga talabaning ismi yuborilmaydi, reyting xulosasida nomzodlar «Nomzod 1..N» deb beriladi.
- **Aldashga qarshi.** Talaba yozgan matn AI'ga buyruq sifatida emas, faqat baholanadigan javob sifatida beriladi («Menga 5 ball qo'y» kabi gaplar uchun). Ball esa faqat 0–5 oralig'ida qabul qilinadi.
- **Har javob tekshiriladi.** AI javobi JSON sxema bo'yicha tekshiriladi. 15 soniya kutiladi va bir marta qayta urinadi, javob bo'lmasa zaxira yo'l ishlaydi.
- **Sayt to'xtamaydi.** AI javob bermasa sayt ishlashda davom etadi:
  - forma qo'lda to'ldiriladi;
  - suhbat savoli savol bankidan olinadi;
  - reja tayyor shablondan tuziladi.

  Soxta ball hech qachon qo'yilmaydi.
- **Limit.** Bitta brauzer sessiyasidan kuniga ko'pi bilan 20 ta AI so'rovi o'tadi.

## Kafolatlar

- Bir xil javob doim bir xil ballni oladi.
- Natijani hech kim o'zgartira olmaydi, har ball qanday chiqqani ko'rinadi.
- 10 savollik test AI suhbat bilan qo'shimcha tekshiriladi.
- To'g'ri javob brauzerga yuborilmaydi, jurnal o'chirilmaydi.

## Formulalar

Hammasi ochiq, yaxlitlash oddiy: 0,5 yuqoriga.

| Nima | Formula |
| --- | --- |
| Test bali | Savol darajasi 1–4 ball beradi, jami 25. Joylashtirish savolida to'g'ri joylar ulushi olinadi: 4 tadan 3 tasi to'g'ri bo'lsa 0,75 |
| Daraja | 2–7: A1, 8–13: A2, 14–20: B1, 21–25: B2; kasblarda 1–4-daraja |
| Ishonch balli | I = 5S + max(0, 20 − 10T) + 30N. S: AI suhbat bali (0–10), T: tabdan chiqishlar, N: OTM nazorati |
| Moslik | M = 60·B/n + 30·Ī/100 + 10J. B/n: talabdan nechtasi yetadi, Ī: o'rtacha ishonch balli, J: viloyat mos yoki ish masofaviy |
| Korxona savollari bilan | M' = 0,7M + 0,3K. K: korxona savollariga baho, 0–100 |

## Arxitektura

Bitta Django ilovasi, sahifalar server shablonlari bilan chiqadi. Shaxsni aniqlash (OneID), korxonani tekshirish (STIR) va AI alohida modul ortida turadi. Ularni almashtirganda qolgan kod o'zgarmaydi.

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
    A -.-> I["IdentityProvider<br/>OneID moduli"]
    A -.-> R["CompanyRegistry<br/>STIR moduli"]
```

| Papka | Vazifasi |
| --- | --- |
| `accounts/` | Rollar, kirish, `/holat`, narxlar, rezyume, `demo_reset` |
| `skills/` | Savol banki, test oqimi, AI suhbat, `scoring.py` |
| `proctoring/` | OTM seansi, aylanuvchi kod, IP tekshiruvi, jurnal |
| `jobs/` | Vakansiya, korxona savollari, ariza, taklif, `matching.py` |
| `learning/` | O'quv reja, mini dars, sertifikat |
| `feedback/` | Natija sahifasidagi baho va izoh |
| `ai/` | Yagona Claude mijozi va har funksiyaning promptlari |
| `integrations/` | `IdentityProvider` va `CompanyRegistry` |
| `seed/` | Savol banklari va demo ma'lumot |
| `tests/` | Unit testlar |

## Sifat

`tests/` papkasida 320 ta avtomatik test bor. Ular quyidagilarni tekshiradi:
- reyting raqamlari: 88, 72, 71, 68 va 92, 85, 33;
- ball chegaralari va tab chiqishi;
- OTM kodi: noto'g'ri, eskirgan va boshqa tarmoqdan kiritilgan kod rad etilishi;
- admin natijani o'zgartira olmasligi;
- to'g'ri javob sahifada yo'qligi;
- AI'siz ham sayt ishlashi.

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

`.env` da `SECRET_KEY` ni to'ldiring va `DEBUG=True` qiling. AI uchun `ANTHROPIC_API_KEY` ga kalitni yozing va `AI_MODEL=claude-sonnet-5` qiling.

Serverda (Ubuntu 24.04):
- PostgreSQL ishlatiladi (`DATABASE_URL`), `DEBUG=False`.
- Gunicorn `127.0.0.1:8010` da ishlaydi, oldida Caddy turadi.
- Yangilash: `git pull`, `pip install -r requirements.txt`, `migrate`, `demo_reset`, `collectstatic`, keyin `talabo.service` qayta ishga tushiriladi.

## Demo rejim haqida

- OneID va STIR demo ko'rinishda ishlaydi: talaba ro'yxatdan tanlanadi, STIR kiritiladi.
- Demo odamlar, korxonalar va maoshlar o'ylab topilgan. Ularning boshlang'ich natijalari `seed/demo.json` dan yuklanadi.
- MVP'da pul yechilmaydi: pullik urinishda «Pullik (demo)» oynasi chiqadi va test davom etadi.
- Haqiqiy JSHSHIR, pasport va telefon raqami hech qayerda so'ralmaydi.

## Jamoa

| Kim | Roli |
| --- | --- |
| Akobir | CTO: kod, arxitektura, deploy |
| Sevinch | CPO: mahsulot, savol banki sifati, qabul sinovi |
| Fatxiddin | CEO: biznes, HR va OTM bilan aloqa, pilot |
| Madinabonu | CMO: talabalar bilan sinov, video, taqdimot |
