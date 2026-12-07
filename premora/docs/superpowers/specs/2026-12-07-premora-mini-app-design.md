# PREMORA Mini App — dizayn hujjati

Sana: 2026-12-07 · Holat: **tasdiq kutilmoqda** · Variant: **A** (React SPA, bot bilan bitta Railway servisida)

## 1. Maqsad

Foydalanuvchi bot ichidan ochiladigan chiroyli, tushunarli do'kon orqali:

- hamyonini so'mda to'ldiradi (Humo, Uzcard, Visa, Mastercard);
- hamyondagi pulga **Telegram Stars**, **Premium** yoki **Gift** sotib oladi;
- xaridni o'ziga yoki istalgan `@username`ga sovg'a qiladi.

Ro'yxatdan o'tish yo'q: Telegram profili orqali avtomatik kiradi.

### Muvaffaqiyat mezoni

1. /start → banner, xush kelibsiz matni va "🛍 Do'konni ochish" tugmasi chiqadi.
2. Tugma bosilganda Mini App 2 soniya ichida ochiladi va foydalanuvchi ismi hamda balansi ko'rinadi.
3. Yangi foydalanuvchi uch qadamda xarid qiladi: Hamyon → to'ldirish → admin tasdig'i → Katalog → paket → "To'lovga o'tish". Ortiqcha savol yo'q.
4. Admin chekni botda bir tugma bilan tasdiqlaydi va hamyonga pul tushadi.
5. Pul hech qachon ikki marta yechilmaydi va ikki marta tushmaydi. Bu testlar bilan isbotlanadi.

### Kirmaydi (v1)

- Paynet, UzQR, СБП, Bankomat.
- Erkin miqdordagi Stars (faqat tayyor paketlar).
- Telegram'dan tashqarida brauzer orqali kirish (Login Widget).
- MTProto orqali username tekshirish.

### Qilinmaydi (anti-maqsad)

- tezPIN logosi, rasmlari yoki matnlarini ko'chirish. Faqat oqim (flow) g'oyasi olinadi, vizual uslub o'zimizniki.
- To'lov tasdiqlanmasdan buyurtmani "to'landi" deb belgilash.
- Yetkazilmagan buyurtmani "yetkazildi" deb ko'rsatish.

## 2. Cheklovlar va xavflar (oldindan bilib qo'ying)

| # | Fakt | Ta'siri |
|---|------|---------|
| C1 | Telegram qoidasi: bot/Mini App ichidagi **raqamli tovarlar** Stars bilan sotilishi kerak. Karta orqali sotish botni cheklashga olib kelishi mumkin. | Siz bu xavfni qabul qildingiz. Hujjatda va README'da yozib qo'yiladi. |
| C2 | Bot API'da foydalanuvchiga **Stars yuborish metodi yo'q**. | Stars buyurtmalari har doim **qo'lda** yetkaziladi: operator Fragment orqali yuboradi va botda "Yetkazildi" tugmasini bosadi. |
| C3 | `giftPremiumSubscription` va `sendGift` faqat **user_id** bilan ishlaydi va botning Stars balansidan pul yechadi. | Avtomatik yetkazish faqat oluvchi botga /start bosgan bo'lsa (user_id bizda bo'lsa), bot balansida Stars bo'lsa va admin `auto_fulfillment`ni yoqqan bo'lsa ishlaydi. Aks holda buyurtma qo'lda yetkazish navbatiga tushadi. |
| C4 | Bot API oddiy foydalanuvchining username'ini user_id'ga aylantira olmaydi. | §6.4 dagi "username tekshirish" qoidasi. |
| C5 | Payme va Click merchant uchun **YaTT yoki MChJ shartnomasi** va kalitlar kerak. | Kod tayyor turadi va kalitlar kiritilganda o'zi yoqiladi. Kalitlarsiz "Kartadan kartaga o'tkazma" usuli ishlaydi. |
| C6 | Railway'da bitta replika. | Qulf va idempotentlik DB darajasida qilinadi (mavjud yondashuv). |

## 3. Ko'rib chiqilgan variantlar

- **A (tanlandi):** React + Vite + TypeScript SPA. Mavjud aiohttp server `/app/` dan beradi. Dockerfile'ga Node build bosqichi qo'shiladi. Bitta domen, bitta deploy, CORS kerak emas.
- B: Alohida frontend (Vercel) + API. Bu ikki deploy va CORS degani, bizga ortiqcha.
- C: Server-side HTML (Jinja). Tez yoziladi, lekin "premium" his va animatsiyalar qiyin.

## 4. Arxitektura

```
Telegram ──► bot (aiogram)  ── /start banner + WebApp tugma, admin, bildirishnomalar
   │
   └─ WebApp ──► https://<railway-domen>/app/            (React SPA, statik)
                 https://<railway-domen>/api/app/*       (JSON API, initData auth)
Payme  ──────►   https://<railway-domen>/payments/payme  (JSON-RPC webhook)
Click  ──────►   https://<railway-domen>/payments/click/{prepare,complete}
                                │
                         Postgres + Redis (mavjud)
```

Yangi kodning joylashuvi:

- `app/webapp_api/`
  - `auth.py`: initData tekshiruvi.
  - `routes.py`: `/api/app/*` endpointlar.
  - `schemas.py`: javob DTO'lari.
- `app/services/topup_service.py`: to'ldirish, umumiy mantiq.
- `app/payments/providers/`
  - `card_transfer.py`
  - `payme.py`
  - `click.py`
- `app/services/username_service.py`
- `app/handlers/admin/topups.py`: chekni tasdiqlash yoki rad etish, karta sozlamalari.
- `webapp/`: React loyihasi. Build natijasi `webapp/dist` ga tushadi va Docker'da `/app/webapp_dist` ga ko'chiriladi.

## 5. Ma'lumotlar modeli (migratsiya `0002_uzs_wallet`)

1. **Valyuta.**
   - Yangi konstanta: `SHOP_CURRENCY = "UZS"`.
   - `products`, `product_variants`, `orders`, `payments` va `transactions` jadvallarida `currency` ning server default qiymati `UZS` bo'ladi.
   - `users.balance` endi **so'm** (butun son, tiyinsiz) degani.
2. **Xavfsizlik tekshiruvi.**
   - Agar bazada `balance > 0` foydalanuvchi yoki ochiq (PENDING/PAID) `XTR` buyurtma bo'lsa, migratsiya **aniq xabar bilan to'xtaydi**. Shu tariqa Stars'dagi pul jimgina so'mga aylanib ketmaydi.
   - Eski `XTR` mahsulotlar `is_active=false` qilinadi.
   - `python -m app.cli seed --demo` so'mdagi demo paketlarni yaratadi.
3. **`PaymentMethod` enum'iga qo'shiladi:** `CARD_TRANSFER`, `PAYME`, `CLICK`.
4. **`payments` jadvaliga yangi ustunlar:**
   - `provider` (string);
   - `provider_tx_id` (unique bo'lishi `(provider, provider_tx_id)` bo'yicha);
   - `provider_data` (JSONB);
   - `receipt_file_id`;
   - `reviewed_by`, `reviewed_at`;
   - `cancel_reason`;
   - `expires_at`.
5. **`bot_settings` kalitlari:**
   - `topup_cards`: kartalar ro'yxati, ko'rinishi `[{"label":"Humo","number":"9860…","holder":"…"}]`;
   - `topup_min`: standart 5 000;
   - `topup_max`: standart 10 000 000;
   - `card_transfer_ttl_min`: standart 120.

Pul harakatlari mavjud `transactions` jurnaliga yoziladi:

- to'ldirish → `TOPUP`;
- xarid → `PURCHASE`;
- qaytarish → `REFUND`;
- admin tuzatishi → `ADJUSTMENT`.

Har bir yozuvda `balance_after` saqlanadi.

## 6. Backend

### 6.1 Autentifikatsiya

- Frontend har so'rovda `Authorization: tma <initData>` sarlavhasini yuboradi.
- Server initData'ni quyidagicha tekshiradi:
  - `secret = HMAC_SHA256(key="WebAppData", msg=BOT_TOKEN)`;
  - `hash == HMAC_SHA256(secret, data_check_string)`, solishtirish `compare_digest` bilan;
  - `auth_date` 24 soatdan eski bo'lmasligi kerak.
- Foydalanuvchi `users` jadvalida yo'q bo'lsa, yaratiladi (bot /start bilan bir xil yo'l).
- Banned foydalanuvchi 403 oladi.
- `start_param` referal payload sifatida ishlatiladi (Birthday bot havolalari Mini App orqali ham ishlaydi).
- Rate limit: bitta foydalanuvchiga daqiqasiga 60 so'rov, yozish endpointlariga 10 ta.

### 6.2 API (`/api/app`)

| Metod | Yo'l | Vazifasi |
|---|---|---|
| GET | `/me` | Profil, balans, til, `can_topup` (qaysi usullar yoqilgan) |
| PATCH | `/me` | Tilni o'zgartirish |
| GET | `/catalog` | Kategoriyalar va paketlar (narx so'mda, `popular` belgisi) |
| POST | `/recipient/check` | `{username}` → `{status: verified\|unverified\|invalid, display_name?, avatar_url?}` |
| POST | `/quote` | `{variant_id, promo_code?}` → `{subtotal, discount, total, promo:{ok, reason}}` |
| POST | `/orders` | `{variant_id, recipient:{self}\|{username}, promo_code?, idempotency_key}` → hamyondan yechib, buyurtmani yaratadi va to'laydi |
| GET | `/orders`, `/orders/{public_id}` | Tarix va holat |
| GET | `/wallet` | Balans va oxirgi 30 ta tranzaksiya |
| POST | `/topups` | `{amount, method}` → karta ma'lumoti yoki Payme/Click havolasi |
| GET | `/topups/{public_id}` | Holat (frontend kutish ekranida so'rab turadi) |
| POST | `/topups/{public_id}/receipt` | multipart rasm (jpeg/png/webp, ≤10 MB) |
| POST | `/topups/{public_id}/cancel` | Foydalanuvchi bekor qiladi |

Barcha xatolar bir xil shaklda qaytadi: `{error: {code, message}}`. `message` foydalanuvchi tilida bo'ladi va mavjud `DomainError`lar shu shaklga o'giriladi.

### 6.3 Xarid (`POST /orders`)

Hammasi bitta tranzaksiyada bajariladi:

1. `idempotency_key` bo'yicha buyurtma allaqachon bo'lsa, o'shani qaytaramiz. Takroriy bosish yoki internet uzilishi pulni ikki marta yechmaydi.
2. `OrderService.create_order`, keyin oluvchini o'rnatish, keyin promo kodni qo'llash.
3. `PaymentService.pay_with_wallet`. Bu metod foydalanuvchi qatorini `FOR UPDATE` bilan qulflaydi. Balans yetmasa, `402 insufficient_funds` va `{need: N}` qaytadi va frontend "N so'm to'ldirish" tugmasini ko'rsatadi.
4. `CheckoutService.after_order_paid` ishga tushadi: avtomatik yetkazish yoki qo'lda yetkazish navbati, adminlarga xabar, xaridorga botda xabar.

### 6.4 Username tekshirish

Kiritilgan matn avval tozalanadi (`@` olib tashlanadi, `t.me/` havolasi qabul qilinadi). Format: `^[A-Za-z][A-Za-z0-9_]{3,31}$`.

| Holat | Qoida | UI'da ko'rinishi |
|---|---|---|
| `invalid` | Format noto'g'ri | Qizil, "To'lovga o'tish" tugmasi o'chiq |
| `verified` | `users` jadvalida bor (botga kirgan) | Yashil, avatar va ism, user_id ma'lum, avtomatik yetkazish mumkin |
| `unverified` | Format to'g'ri, bizda yo'q | Sariq: "Bu foydalanuvchi botimizda yo'q. Username to'g'riligiga ishonch hosil qiling". Xarid mumkin, yetkazish qo'lda bo'ladi |

Avatar `getUserProfilePhotos` va `getFile` orqali olinadi va server proksi qiladi. Bot tokeni brauzerga chiqmaydi.

### 6.5 Yetkazish qoidasi

| Mahsulot | Avtomatik (shartlar bajarilsa) | Aks holda |
|---|---|---|
| Premium 3/6/12 oy | `giftPremiumSubscription` (oluvchi user_id ma'lum, bot balansida Stars bor, `auto_fulfillment` yoqilgan) | Qo'lda yetkazish navbati |
| Gift | `sendGift` (shartlar bir xil) | Qo'lda yetkazish navbati |
| Stars | — | Har doim qo'lda (C2) |

- Avtomatik yetkazish xato bersa, buyurtma `FAILED`ga emas, **qo'lda yetkazish navbatiga** o'tadi va admin xabar oladi. Mijoz "Jarayonda" holatini ko'radi.
- Admin "❌ Bekor qilish (pulni qaytarish)" tugmasini bosgandagina pul hamyonga qaytadi.

### 6.6 Hamyonni to'ldirish

Uchta "provider" bitta `TopupProvider` interfeysini amalga oshiradi:

```python
class TopupProvider(Protocol):
    method: PaymentMethod
    def enabled(self, settings) -> bool: ...
    async def start(self, payment: Payment) -> TopupInstructions: ...
```

Barcha usullar uchun umumiy qoidalar:

- `Payment(purpose=WALLET_TOPUP, status=PENDING, method=…, amount, expires_at)`.
- Pul hamyonga **faqat** `TopupService.credit(payment, amount, actor)` orqali tushadi. Bu metod:
  - payment qatorini qulflaydi;
  - holat PENDING ekanini tekshiradi;
  - `SUCCEEDED` qiladi;
  - balansni oshiradi;
  - `TOPUP` tranzaksiyasini yozadi;
  - foydalanuvchiga botda xabar yuboradi.
- Ikkinchi chaqiruv hech narsa qilmaydi (idempotent).

**a) Kartadan kartaga (darhol ishlaydi)**

1. Foydalanuvchi summani tanlaydi va admin sozlagan kartalardan birini ko'radi. Karta raqamini nusxalash tugmasi va 120 daqiqalik taymer bor.
2. O'tkazmadan keyin chek skrinshotini yuklaydi. Shunda holat `PENDING_REVIEW` bo'ladi (`provider_data.review=true`).
3. Bot adminlarga chekni summa, foydalanuvchi va ID bilan yuboradi. Tugmalar:
   - **✅ Tasdiqlash**;
   - **✏️ Boshqa summa bilan tasdiqlash** (masalan, mijoz kamroq yuborgan bo'lsa);
   - **❌ Rad etish** (sababi bilan).
4. Bir vaqtda bitta foydalanuvchida eng ko'pi bilan 1 ta ochiq karta-to'ldirish bo'ladi. Muddati o'tgani avtomatik bekor qilinadi (mavjud `expire_orders_loop` kengaytiriladi). Chek yuklangan to'ldirish esa admin javobigacha bekor qilinmaydi.

**b) Payme Merchant API** (`PAYME_MERCHANT_ID`, `PAYME_KEY` bo'lsa yoqiladi)

- To'lov havolasi: `https://checkout.paycom.uz/<base64("m=…;ac.topup_id=…;a=<tiyin>;c=<qaytish_url>")>`. Frontend uni `Telegram.WebApp.openLink` bilan ochadi.
- Webhook: JSON-RPC, `Basic Paycom:<key>`.
- Metodlar: `CheckPerformTransaction`, `CreateTransaction`, `PerformTransaction`, `CancelTransaction`, `CheckTransaction`, `GetStatement`.
- Holatlar 1/2/-1/-2, 12 soatlik timeout. Xato kodlari Payme hujjatiga mos: -31001 summa, -31050 hisob topilmadi, -31008 bajarib bo'lmaydi, -32504 avtorizatsiya.
- `PerformTransaction` → `TopupService.credit`.
- Agar `CancelTransaction` to'lov bajarilgandan keyin kelsa va pul allaqachon ishlatilgan bo'lsa, -31007 qaytadi.

**c) Click SHOP API** (`CLICK_SERVICE_ID`, `CLICK_MERCHANT_ID`, `CLICK_SECRET_KEY` bo'lsa yoqiladi)

- Havola: `https://my.click.uz/services/pay?service_id=…&merchant_id=…&amount=…&transaction_param=<topup_id>&return_url=…`.
- `prepare` (action=0) va `complete` (action=1) bosqichlari. Ikkalasida ham md5 `sign_string` tekshiriladi.
- Xato kodlari 0 / -1…-9. `complete` muvaffaqiyatli bo'lsa → `TopupService.credit`.

Payme va Click uchun summa serverdagi payment summasiga **aniq** teng bo'lishi shart, aks holda to'lov rad etiladi.

### 6.7 Bot o'zgarishlari

- **/start:**
  - `WELCOME_BANNER` sozlamasidagi rasm (`file_id` yoki URL) yuboriladi. Sozlama bo'sh bo'lsa, repo ichidagi o'zimizning `assets/banner.jpg` yuboriladi.
  - Matn til bo'yicha.
  - Inline tugmalar: "🛍 Do'konni ochish" (`web_app`), "💬 Yordam", "🌐 Til".
- **Menyu tugmasi:** `setChatMenuButton(MenuButtonWebApp)`, shunda chat pastida "Do'kon" turadi.
- **Bot ichidagi eski katalog, checkout va hamyon menyulari olib tashlanadi** (bitta joyda bitta oqim). Qoladiganlar:
  - support;
  - /language;
  - admin panel;
  - buyurtma va to'ldirish bildirishnomalari.
- **Stars invoice to'lovi xarid oqimidan olib tashlanadi.** Eski Stars to'lovlarni admin qaytara olishi uchun refund kodi qoladi.
- **Admin panelga qo'shiladi:**
  - "💳 To'ldirishlar": ko'rib chiqishni kutayotganlar ro'yxati;
  - "Karta sozlamalari": kartani qo'shish yoki o'chirish, min/max;
  - foydalanuvchi kartochkasida balansni qo'lda tuzatish (`ADJUSTMENT`, sababi majburiy).
- **Mahsulot narxlari** admin panelda so'mda kiritiladi (mavjud forma, faqat valyuta belgisi o'zgaradi).

### 6.8 Sozlamalar (env)

Yangi o'zgaruvchilar:

- `WEBAPP_URL`: masalan `https://premora.up.railway.app/app/`. Bo'sh bo'lsa, tugma ko'rsatilmaydi va logda ogohlantirish chiqadi.
- `PAYME_MERCHANT_ID`, `PAYME_KEY`, `PAYME_TEST_MODE`.
- `CLICK_SERVICE_ID`, `CLICK_MERCHANT_ID`, `CLICK_SECRET_KEY`, `CLICK_MERCHANT_USER_ID`.

Hammasi ixtiyoriy. Hech biri repoga yozilmaydi, faqat Railway Variables'da turadi.

## 7. Frontend (premium dizayn)

### 7.1 Vizual til: "Obsidian & Gold"

- **Fon:** chuqur siyohrang-qora `#0A0A10`. Ustida yumshoq radial nur dog'lari: binafsha `#6D5BFF` va oltin `#F2C46D`, 6–8% shaffoflikda.
- **Kartalar:** "shisha" (`backdrop-filter: blur(20px)`), 1px yupqa chegara (`rgba(255,255,255,.08)`), radius 20px.
- **Aksent:** oltin gradient `#F7D794 → #E0A84E`, asosiy tugmalar va balans uchun. Ikkinchi aksent binafsha, tanlangan tab uchun.
- **Kategoriya ranglari:**
  - Stars: issiq oltin;
  - Premium: binafsha-ko'k gradient;
  - Gifts: atirgul-pushti `#FF7AA8`.
- **Shrift:** **Manrope** (`@fontsource`, o'zimizda saqlanadi, tashqi CDN yo'q). Raqamlar `tabular-nums` bilan, narxlar sakramasin.
- **Ikonalar:** lucide-react. Stars, Premium va Gift rasmlari **o'zimiz chizgan SVG illyustratsiyalar** (yulduz, olmos-yulduz, sovg'a qutisi) bo'ladi, Telegram yoki tezPIN rasmlari ishlatilmaydi.
- **Yorug' rejim:** Telegram `colorScheme=light` bo'lsa, krem fon `#FAF7F2` va o'sha oltin aksent. Ikkala rejim ham sinab ko'riladi.
- **Harakat:**
  - sahifalar orasida 180 ms siljish (slide) va xiralashish (fade);
  - balans o'zgarganda raqam "sanab" ko'tariladi;
  - muvaffaqiyatli xaridda oltin konfetti va `HapticFeedback.notificationOccurred('success')`;
  - `prefers-reduced-motion` hurmat qilinadi.
- **Telegram integratsiyasi:**
  - `ready()`, `expand()`, `setHeaderColor` va `setBackgroundColor` fonga moslanadi;
  - `BackButton` ichki sahifalarda;
  - xavfsiz hudud (safe area) `contentSafeAreaInset` orqali hisoblanadi.
- **Matnlar:** uz (asosiy), ru, en. Til foydalanuvchi profilidan olinadi.

### 7.2 Ekranlar

1. **Bosh sahifa**
   - Yuqorida avatar, ism va balans "pill"i (bosilsa Hamyonga o'tadi).
   - Hero karta: "Telegram'ni premium qiling" — Stars, Premium, Gift, "bir necha daqiqada".
   - 3 ta katta kategoriya plitkasi, har biri o'z gradienti va illyustratsiyasi bilan.
   - "Ommabop" gorizontal lentasi.
   - Oxirgi 3 ta buyurtma holati.
2. **Telegram katalogi**
   - Segment tablar: ⭐ Stars · 💎 Premium · 🎁 Gifts.
   - Paket kartalari 2 ustunli to'rda: miqdor (katta), narx so'mda, "Ommabop" yoki "Tejamkor" nishoni.
3. **Buyurtmani tekshirish** (tezPIN oqimi, o'zimizning dizaynda)
   - Mahsulot kartasi: illyustratsiya, nomi, narxi.
   - "Kimga?" tanlovi: **O'zimga** | **Sovg'a qilish**.
   - "Sovg'a qilish" tanlansa: `@username` maydoni va "Tekshirish" tugmasi, natija §6.4 dagi rangli kartochkada.
   - Promokod maydoni va "Qo'llash" tugmasi. Chegirma yashil qatorda: "Chegirma −2% · −205 so'm".
   - Jami (katta, oltin).
   - Hamyon balansi va "to'lovdan keyin qoladi: N".
   - Pastki "To'lovga o'tish" tugmasi (`MainButton` emas, o'zimizning sticky tugma, dizayn nazoratimizda bo'lsin).
   - Balans yetmasa, tugma "N so'm to'ldirish" bo'ladi va Hamyonga summani oldindan to'ldirib o'tkazadi.
   - Xarid oldidan tasdiq bottom-sheet'i: "@ali uchun 50 Stars, 10 250 so'm. Tasdiqlaysizmi?"
4. **Natija:** "Buyurtma qabul qilindi #P1A2B3" — holat (Yetkazilmoqda / Yetkazildi), "Buyurtmalarim" tugmasi.
5. **Hamyon**
   - Katta balans kartasi (karta shaklida, PREMORA logotipi bilan).
   - "To'ldirish" tugmasi.
   - Tranzaksiyalar tarixi (kirim yashil, chiqim oq).
6. **To'ldirish**
   - Summa: tayyor tugmalar (20 000 / 50 000 / 100 000 / 200 000 / 500 000) va qo'lda kiritish (bo'sh joy bilan formatlanadi).
   - Usullar ro'yxati, faqat yoqilganlari: "Kartadan kartaga · Humo, Uzcard, Visa, Mastercard", "Payme", "Click".
   - Qaysi kartalar qo'llab-quvvatlanishi logolar emas, matnli "chip"lar bilan ko'rsatiladi (brend logolarini ishlatmaymiz).
7. **Kartaga o'tkazma**
   - Qadamlar: 1) Kartaga aniq summani o'tkazing. 2) Chek rasmini yuklang. 3) Admin tasdiqlashini kuting (odatda 5–15 daqiqa).
   - Karta raqami nusxalash tugmasi bilan, taymer, "Chekni yuklash".
   - Keyin "Tekshirilmoqda" holati. Ekran har 5 soniyada so'raydi; tasdiqlansa, animatsiya bilan balans yangilanadi.
8. **Buyurtmalar:** filtr (Hammasi / Jarayonda / Yetkazildi), batafsil sahifada holat vaqt chizig'i.
9. **Profil:** til, "Yordam" (botdagi support'ga o'tadi), "Shartlar", ilova versiyasi.

Pastki tab-bar: **Bosh sahifa · Katalog · Hamyon · Profil**. Buyurtmalarga Bosh sahifa va Profildan kiriladi.

### 7.3 Texnik

- React 18, Vite 5, TypeScript strict.
- Routerlar kutubxonasiz, kichik hash-router.
- Holat React Query'siz, oddiy `useApi` hook va kesh.
- Uslublar CSS Modules + CSS o'zgaruvchilari (tokenlar).
- Gzip qilingan bundle'ga byudjet: JS **≤ 120 KB**.
- `telegram-web-app.js` `index.html`da yuklanadi.
- Telegram'dan tashqarida ochilsa: "Iltimos, @stars_uzsbot orqali oching" sahifasi chiqadi.

## 8. Xavfsizlik

- Har API so'rovi initData bilan tekshiriladi. Client tomondagi `user_id`ga hech qachon ishonilmaydi.
- Narx, chegirma va jami **faqat serverda** hisoblanadi. Frontend yuborgan summa e'tiborga olinmaydi.
- Payme webhook Basic-auth bilan, Click md5 imzo bilan, summa va holat server ma'lumotiga solishtiriladi. Webhook endpointlari loglarida kalitlar yashiriladi.
- Chek fayli:
  - faqat rasm;
  - ≤10 MB;
  - mime va magic-bytes bilan tekshiriladi;
  - diskda saqlanmaydi, to'g'ridan-to'g'ri adminlarga `send_photo` qilinadi va `file_id` saqlanadi.
- Admin karta raqamini `bot_settings`ga yozadi. U ommaviy ma'lumot (to'lov uchun ko'rsatiladi), maxfiy emas. To'liq karta raqami faqat to'ldirish ekranida ko'rinadi.
- CSP sarlavhasi: `default-src 'self'; script-src 'self' https://telegram.org; img-src 'self' data: blob:` va hokazo.
- Statik fayllar uchun `Cache-Control: immutable` (hash nomli), `index.html` uchun `no-cache`.

## 9. Testlar

Pytest, mavjud infratuzilmada:

- **initData:**
  - to'g'ri imzo;
  - buzilgan hash;
  - eski `auth_date`;
  - boshqa bot tokeni bilan imzolangan.
- **`/orders`:**
  - muvaffaqiyat;
  - balans yetmaydi (402);
  - bir xil `idempotency_key` bilan ikki marta → bitta yechim;
  - parallel ikki xarid oxirgi pulga → bittasi o'tadi;
  - promo kod;
  - noto'g'ri username;
  - unverified oluvchi → qo'lda yetkazish.
- **Karta to'ldirish:**
  - yaratish;
  - chek;
  - tasdiq (bot callback orqali dispatcher e2e);
  - boshqa summa bilan tasdiq;
  - rad etish;
  - ikki marta tasdiq → bitta kirim;
  - muddati o'tishi.
- **Payme:**
  - to'liq JSON-RPC ketma-ketligi;
  - noto'g'ri auth;
  - noto'g'ri summa;
  - takroriy `PerformTransaction`;
  - bajarilgandan keyin bekor qilish;
  - timeout.
- **Click:**
  - prepare/complete;
  - noto'g'ri imzo;
  - takroriy complete;
  - summa farqi.
- **Migratsiya 0002:** upgrade, downgrade, `alembic check` va himoya tekshiruvi (balansi bor bazada to'xtashi).
- **Frontend:**
  - `tsc` va `vite build`;
  - Playwright bilan asosiy oqimning skrinshotlari (soxta initData va test serveri bilan): Bosh sahifa, Katalog, Checkout, Hamyon, Kartaga o'tkazma. Ikkala rang rejimida, telefon o'lchamida (390×844).

Mavjud 46 ta test yashil qolishi shart. Stars invoice testlari yangi oqimga moslanadi yoki olib tashlanadi.

## 10. Deploy

- **Dockerfile:**
  - yangi bosqich `node:20-alpine AS webapp`: `npm ci && npm run build`;
  - natija `/app/webapp_dist` ga ko'chiriladi;
  - Python runtime o'zgarmaydi.
- **Server:**
  - `/app/` → `index.html` (SPA fallback);
  - `/app/assets/*` → statik;
  - `/api/app/*`, `/payments/*` → handlerlar.
- **Railway:**
  - `WEBAPP_URL`ni qo'shing (Settings → Networking → Generate Domain dan olingan domen + `/app/`);
  - BotFather'da Mini App sozlash shart emas, tugma `web_app` orqali ishlaydi;
  - xohlasangiz `/newapp` bilan `t.me/stars_uzsbot/shop` qisqa havolasini ham yaratish mumkin.
- **Migratsiya** konteyner start'ida avtomatik (mavjud `docker-entrypoint.sh`).

## 11. Tasdiqlash uchun qarorlar

1. **Xarid faqat hamyondan (so'mda).** Stars invoice orqali to'lash Mini App'da bo'lmaydi.
2. **Bot ichidagi eski katalog va hamyon menyulari olib tashlanadi.** Xarid faqat Mini App'da bo'ladi; botda /start, support, til va admin qoladi.
3. **Stars har doim qo'lda yetkaziladi** (Fragment orqali). Premium va Gift shartlar bajarilsa avtomatik yetkaziladi, aks holda qo'lda.
4. **Botga kirmagan username'ga ham sotiladi**, ogohlantirish bilan, yetkazish qo'lda.
5. **Karta orqali to'ldirish:** chek va admin tasdig'i. Payme va Click kodi tayyor turadi va kalitlar kiritilganda yoqiladi.
6. **Migratsiya himoyasi:** bazada Stars'dagi balans yoki ochiq buyurtma bo'lsa, deploy to'xtaydi (pul yo'qolmasin). Hozir botda kimdir hamyonni Stars bilan to'ldirganmi?
7. **Narxlar:** demo paketlar so'mda yaratiladi. Haqiqiy narxlarni admin paneldan o'zingiz qo'yasiz.
