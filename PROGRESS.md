# ClinicQueue — bajarilish holati

Bu prompt asosida yozilgan mustaqil Django demo, to‘liq TZ qabulidan o‘tgan mahsulot emas.

| Qism | Holat |
|---|---|
| Django, PostgreSQL, Docker, Redis | Kod va konfiguratsiya yozildi; runtime sinov bajarilmadi |
| Modellar, migratsiya, PostgreSQL exclusion constraint | Yozildi; migratsiya ishlashi tekshirilmagan |
| Slot hisoblash, bron, status, ko‘chirish | Yozildi; sinovlar tayyor, ishga tushirilmagan |
| Django dashboard, login, booking, dark mode | Yozildi; brauzerda tekshirilmagan |
| Registrator/shifokor rollari | Asosiy scoped list va status amallari; to‘liq owner CRUD yo‘q |
| REST API | Asosiy o‘qish/yozish endpointlari; OpenAPI va TZ to‘liqligi tekshirilmagan |
| Telegram bot | Asosiy polling oqimi; token va haqiqiy integratsiya sinovi yo‘q |
| Celery | 24h/feedback eslatmalari va no-show; end-to-end sinov yo‘q |
| AI | Oddiy kutish formulasi yozildi; LLM, ML va real-time bildirishnomalar yo‘q |
| V2 | Kutish ro‘yxati, TV va WebSocket amalga oshirilmagan |
| Testlar | 6 ta boshlang‘ich Django test yozildi; bajarilmagan |
| Production | Tayyor emas; haqiqiy bemor ma’lumotlarini kiritmang |

Python fayllari sintaksisi compileall orqali tekshirildi. Django va boshqa bog‘liqliklarni o‘rnatish uchun paket manbai mavjud emas edi. TZ bo‘yicha qolgan talablar: to‘liq FR/BR/NFR/T traceability, parallel test, barcha API/role tests, to‘liq i18n, maxfiylik, jadval o‘zgarishi xabarlari, 30 daqiqalik Redis FSM, QR kamera, waitlist, ML, pilot, audit va backup.

## Web patient update
- Bemor kabineti, signup/login, clinic address, UZ/RU, booking, confirm/cancel/move, QR, history/rating, wait estimate va kabinetdagi eslatma qo‘shildi.
- Telegram OTP bilan akkaunt bog‘lash, WebPatientProfile modeli/migratsiyasi va bemor egaligi bo‘yicha tekshiruv qo‘shildi.
- Bot source aynan saqlandi. Shared service web source va consent tekshiruvini qo‘llaydi.
- Syntax check bajarildi. Django, PostgreSQL va real Telegram integratsiyasi sinovdan o‘tmagan. Web patient testlari yozildi. AI, V2, SMS tasdiqlash, web push va production audit qolgan.

## V3 — Pharmacy
- [x] Pharmacy, Medicine, PharmacyStock, Prescription modellari; 0004 migratsiya yozildi.
- [x] Shifokorning o‘z qabuli uchun retsept yozish/bekor qilish; bemor kabineti va botda o‘z retseptlari.
- [x] Dorixona katalogi, demo koordinatalar, qoldiq qidiruvi va yangilangan vaqt, 2 soatlik eskirish chegarasi.
- [x] Saytda OpenStreetMap, Telegramda joylashuv xabari, saytda 30 soniyalik tekshiruv, botda qayta tekshirish.
- [x] Admin orqali qoldiqni yangilash, demo seed, testlar yozildi.
- [ ] Haqiqiy dorixonalar POS/ombor API integratsiyasi, real rasmiy elektron retsept, e-imzo va production xavfsizlik auditi.
- [ ] Django/PostgreSQL integratsion testlari, bot/xarita live testlari: muhitda bajarilmadi.
