# ClinicQueue — Django demo

Klinika navbatlarini boshqarish uchun alohida o‘quv loyihasi. Python, Django Templates, DRF, PostgreSQL, Redis, Celery va aiogram. GitHub repositoryga o‘zgartirish kiritish shart emas.

**Holat:** dastlabki demo; ishlab chiqarish va haqiqiy bemorlar ma’lumotlari bilan ishlatishga tayyor emas. Python sintaksisi tekshirilgan, lekin Django va PostgreSQL integratsion sinovlari ushbu muhitda bajarilmagan.

## Docker bilan ishga tushirish (Ubuntu)

ZIP faylni oching, ClinicQueue papkasini PyCharm orqali oching. Docker Engine va Docker Compose o‘rnatilgan bo‘lishi kerak. Papka ichidagi terminalda:

```bash
python3 setup_env.py
docker compose up --build -d
docker compose logs -f web
```

Logda server 8000-portda ishga tushgach `Ctrl+C` bilan log kuzatuvidan chiqing (server to‘xtamaydi). So‘ng:

```bash
docker compose exec web python manage.py seed_demo
docker compose exec web python manage.py createsuperuser
```

`createsuperuser` sizdan login, email va parol so‘raydi. Parolni o‘zingiz tanlang; hech qanday tayyor maxfiy parol yo‘q.

- Dashboard: http://127.0.0.1:8000/
- Login: http://127.0.0.1:8000/login/
- Django admin: http://127.0.0.1:8000/admin/
- API docs: http://127.0.0.1:8000/api/docs/ (dinamik API sxemasi to‘liq emas)

`seed_demo` buyrug‘i 1 klinika, 3 shifokor va 5 xizmat yaratadi. Dashboarddagi «Yangi navbat» tugmasi orqali sinov bemorini qo‘shing. Faqat uydirma ma’lumotlardan foydalaning, masalan +998000000001. Ish jadvali demo uchun har kuni 09:00–18:00, 13:00–14:00 tanaffus.

## PyCharm Run tugmasi orqali ishga tushirish

Agar Django serverini Docker ichida emas, PyCharm'da ishga tushirishni xohlasangiz:

1. PyCharm → Open → ClinicQueue papkasini tanlang.
2. Settings → Project → Python Interpreter → Add Interpreter → Local Virtualenv (Python 3.12 yoki 3.13).
3. PyCharm Terminal oynasida bir marta `pip install -r requirements.txt` va `python setup_env.py` bajaring.
4. Faqat database va Redis'ni ishga tushiring: `docker compose up -d db redis`. Agar web konteyneri ishga tushgan bo‘lsa, `docker compose stop web worker beat` bilan to‘xtating.
5. `python manage.py migrate`, `python manage.py seed_demo`, `python manage.py createsuperuser` buyruqlarini bajaring.
6. Run → Edit Configurations → `+` → Python. Script path: loyiha ichidagi `manage.py`. Parameters: `runserver 127.0.0.1:8000`. Working directory: ClinicQueue papkasi. Python interpreter: loyihaning `.venv` muhiti.
7. Apply → OK → yashil Run tugmasi. Brauzerda http://127.0.0.1:8000/ ni oching.

Eslatma: `.env` avtomatik yuklanadi. PostgreSQL porti 5432 band bo‘lsa, Docker portini va `.env` ichidagi POSTGRES_PORT ni mos ravishda o‘zgartirish zarur. Celery uchun alohida jarayonlar kerak (Docker usulida worker va beat avtomatik ishga tushadi).

## Rollarni tekshirish

Superuser orqali /admin/ sahifasiga kiring. Users bo‘limida demo xodim yarating. Staff profiles bo‘limida o‘sha foydalanuvchini demo klinikaga va owner, registrar yoki doctor roliga biriktiring. Doctor rolida Doctors bo‘limida tegishli shifokorga ham user maydonini ulang. Oddiy xodimga superuser ruxsatini bermang. Django admin faqat superuser uchun. Owner boshqaruv CRUD sahifalari bu versiyada yo‘q.

## Telegram bot (ixtiyoriy)

BotFather orqali o‘zingiz boshqaradigan bot tokenini oling. `.env` ichiga `TELEGRAM_BOT_TOKEN` va `seed_demo` natijasidagi `BOT_CLINIC_ID` ni yozing. Tokenni hech kimga yubormang. Bot demo klinika uchun, bitta klinikaga sozlanadi. Telegram kontaktida haqiqiy telefon ishlatilgani sababli ushbu prototipda real kontakt bilan sinashdan oldin maxfiylik va saqlash talablari bajarilishi kerak; API va bot mock/sintetik testlar bilan tekshirilishi tavsiya etiladi.

```bash
docker compose --profile telegram up -d --build
docker compose logs -f bot
```

Bot polling rejimida ishlashga mo‘ljallangan. /start → til → rozilik → kontakt → menyu. API orqali yozilish, ko‘chirish, bekor qilish va QR kartasi. Faqat API orqali ishlaydi, bazaga bevosita ulanmaydi. Barcha til matnlari to‘liq lokalizatsiya qilinmagan. `.env` ni repositoryga yuklamang.

## Test va muammolar

```bash
docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec web python manage.py test core
```

Testlar real PostgreSQL talab qiladi (`btree_gist`, exclusion constraint). PostgreSQL ishlamasa `docker compose logs db` ni tekshiring. `docker compose logs web worker beat` bilan boshqa xatolarni ko‘ring. Testlar ketma-ket ikki marta band qilishni tekshiradi; parallel concurrency va 85% coverage tasdiqlanmagan.

## Tuzilishi

- `clinicqueue/` — Django konfiguratsiyasi, URL va Celery.
- `core/models.py` — jadvallar va PostgreSQL cheklovlari.
- `core/services.py` — slot algoritmi, status o‘tishlari, bron, ko‘chirish va kutish formulasi.
- `core/views.py`, `core/templates/`, `core/static/` — veb-interfeys.
- `core/api.py` — DRF endpointlar.
- `core/tasks.py` — no-show va eslatmalar.
- `bot/main.py` — aiogram polling bot.
- `core/tests.py` — boshlang‘ich testlar.
- `PROGRESS.md` — aniq bajarilgan va qolgan talablar.

## Ishlatish chegarasi

Demo Django 5.2 LTS diapazoniga yozildi (TZ Django 6.1 ni talab qiladi; muhitda versiya mosligi tekshirilmagan). Soddalashtirilgan `core` app ishlatildi. V2, LLM registrator, ovozli AI, ML no-show, to‘liq klinika CRUD, bemor ma’lumotlarini o‘chirish, maxfiylik auditi va production deploy bajarilmagan. Eslatma yuborilishida tashqi Telegram so‘rovi va DB commit orasidagi uzilish takroriy xabar chiqarishi mumkin; production uchun outbox/monitoring strategiyasi kerak. Klinikalararo patient identifikatsiyasi, admin validatsiyalari va barcha ruxsatlar mustaqil xavfsizlik sinovidan o‘tkazilishi kerak. Haqiqiy bemorlar ma’lumotlarini kiritmang.

## Yangilanish: bemor veb-kabineti

Botning `bot/main.py` fayli o‘zgartirilmagan. Endi bemor veb-saytdan ham ro‘yxatdan o‘tishi, klinika/xizmat/shifokor/vaqt tanlashi, qabulga yozilishi, o‘z navbatini ko‘rishi, tasdiqlashi, ko‘chirishi, bekor qilishi, QR kod olishi, baholashi va klinika manzilini ko‘rishi mumkin. Kabinetda UZ/RU asosiy matnlar bor. Veb-eslatma kabinetda ko‘rinadi; fon push yoki email yuborish qo‘shilmagan. Telegram bildirishnomalari avvalgidek ishlashga mo‘ljallangan.

- Bemor kabineti: http://127.0.0.1:8000/patient/
- Yangi akkaunt: http://127.0.0.1:8000/patient/signup/
- Telegram akkauntini bog‘lash: http://127.0.0.1:8000/patient/link/

Botda ro‘yxatdan o‘tgan bemor saytga o‘sha telefon raqamini kiritadi. Bot orqali 5 daqiqalik kod yuboriladi. Kod va yangi sayt login/paroli bilan akkaunt bog‘lanadi. Kod yuborilishi uchun `.env` da Telegram tokeni sozlangan bo‘lishi va bemor botda ro‘yxatdan o‘tgan bo‘lishi kerak. Avval saytda ro‘yxatdan o‘tib keyin botga o‘tilsa, sayt kabineti Telegram orqali kod tasdiqlanmaguncha bloklanadi. Bu boshqa odamning raqamini kiritib uning bot navbatlarini ko‘rish xavfini kamaytiradi. Sayt-only telefon raqami SMS bilan tekshirilmaydi, bu demo cheklovidir; production uchun telefon egaligini mustaqil tekshirish, doimiy taqsimlangan rate-limit, akkaunt tiklash va xavfsizlik auditi kerak.

Eski bazani ishlatayotgan bo‘lsangiz, `.env` va mavjud PostgreSQL volume ni saqlang, eski Docker web konteynerini to‘xtatib, yangi kodga `python manage.py migrate` (yoki Docker orqali `docker compose exec web python manage.py migrate`) bajaring. Baza yoki volume ni o‘chirmang. Yangi nusxada setup va seed buyruqlari avvalgidek. Yangi testlar: `python manage.py test core.test_patient_web`. Ular yozilgan, ammo bu muhitda Django/PostgreSQL yo‘qligi sababli bajarilmagan. AI, V2 va to‘liq production tayyorgarligi hali yo‘q.

## V3 — Elektron retsept, dorixonalar va qoldiq xaritasi

Bu mustaqil demo nusxa, GitHub ishlatilmagan. Avvalgi qabulga yozilish funksiyalari saqlangan. Bot menyusiga yangi tugmalar qo‘shilgan.

```bash
python3 setup_env.py
# .env ichidagi TELEGRAM_BOT_TOKEN ni o‘zingiz sozlang; tokenni hech kimga yubormang.
docker compose up --build -d
docker compose exec web python manage.py migrate
docker compose exec web python manage.py seed_demo
docker compose exec web python manage.py seed_pharmacy_demo
docker compose exec web python manage.py createsuperuser
# Bot tokeni sozlangan bo‘lsa:
docker compose --profile telegram up -d --build
```

### Sayt
- Bemor kabineti: http://127.0.0.1:8000/patient/
- Retseptlar: http://127.0.0.1:8000/patient/prescriptions/
- Dorixonalar va qoldiq xaritasi: http://127.0.0.1:8000/patient/pharmacies/
- Administrator: http://127.0.0.1:8000/admin/

### Shifokor retsepti
Django admin orqali shifokor uchun User yarating, StaffProfile rolini `doctor` qiling, klinikasini belgilang va Doctor yozuvining `user` maydoniga shu foydalanuvchini bog‘lang. Shifokor o‘z paneliga kiradi, o‘ziga tegishli boshlangan yoki yakunlangan qabul yonida Retsept tugmasini bosadi. Medicine katalogidan demo yozuvni tanlaydi, ko‘rsatma kiritadi va saqlaydi. Faqat shu shifokor o‘z qabullariga yozuv kiritadi yoki bekor qiladi. Bemor o‘z yozuvlarini ko‘radi; botda ular faqat shaxsiy chatga jo‘natiladi. Bu shifokorning real elektron imzosi bilan tasdiqlangan rasmiy elektron retsept emas. Hech qanday avtomatik tashxis, doza, dori tavsiyasi, sotish yoki yetkazib berish funksiyasi yo‘q.

### Dorixona va qoldiq
Superuser admin panelida Pharmacies, Medicines va Pharmacy stocks orqali dorixona manzili, koordinatasi, mahsulot va qoldiqni kiritadi. Qoldiq qayta saqlanganda `checked_at` avtomatik yangilanadi. `public_catalog` standartda o‘chiq; faqat tekshirilgan xavfi past retseptsiz mahsulotlar uchun administrator belgilashi mumkin. Retseptli/nazorat qilinadigan vositalar ommaviy qidiruvda ko‘rsatilmasligi kerak. Mahsulot va dorixona demo holati bir xil bo‘lmasa, qoldiq ommaga chiqmaydi. 2 soat yoki undan eski qoldiq soni yashiriladi va eskirgan deb ko‘rsatiladi. Noma’lum mahsulot qidiruvi “ma’lumot topilmadi” deb chiqadi, bu dorixonalarda umuman yo‘q degani emas. Sayt qidiruv natijalarini har 30 soniyada qayta tekshiradi (faol oynada), botda “Yangilash” tugmasi bor.

Demo qidiruviga `Demo mahsulot A` yozing: 3 ta shartli dorixona chiqadi, qoldiqlar 12, 0 va 5 dona. Demo nuqtalar haqiqiy dorixonalar emas. `seed_pharmacy_demo` demo qoldig‘ini yangilaydi. Xarita saytda OpenStreetMap iframe bilan, Telegramda `sendLocation` bilan ochiladi. Internet kerak. Xarita uchun bemor joylashuvi so‘ralmaydi, retsept yoki qidiruv matni xarita provayderiga yuborilmaydi.

**Haqiqiy qoldiq avtomatik kelmaydi.** Hozir administrator ma’lumotni qo‘lda kiritadi. Real ishlash uchun dorixonalar bilan ruxsatli ombor/POS API integratsiyasi, har bir dorixona uchun alohida vakolat, audit, ma’lumotni tekshirish, shaxsiy ma’lumotlar va tibbiy hujjat standartlari talab qilinadi. Bot avtomatik push kuzatuvi emas, qoldiqni so‘rov bo‘yicha ko‘rsatadi. Eski bazani ishlatsangiz .env va volume saqlansin, yangi 0004 migratsiyasi bajarilsin.

### Tekshirish
```bash
docker compose exec web python manage.py check
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec web python manage.py test core.test_pharmacy
```
Python sintaksis va JavaScript sintaksisi lokal tekshirildi. Django/PostgreSQL, Telegram tarmog‘i va OpenStreetMap ishlashi amalda sinovdan o‘tkazilmagan. Faqat sun’iy demo ma’lumotlar bilan ishlating; haqiqiy bemor ma’lumotlari uchun production tayyor emas.
