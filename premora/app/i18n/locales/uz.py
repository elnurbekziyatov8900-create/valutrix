TEXTS: dict[str, str] = {
    "menu.premium": "💎 Telegram Premium",
    "menu.stars": "⭐ Telegram Stars",
    "menu.gifts": "🎁 Telegram sovg'alari",
    "menu.all": "🛍 Barcha mahsulotlar",
    "menu.orders": "📦 Buyurtmalarim",
    "menu.wallet": "💳 Hamyonim",
    "menu.support": "🎧 Yordam",
    "menu.about": "ℹ️ PREMORA haqida",
    "menu.placeholder": "Quyidagi bo'limni tanlang 👇",
    "welcome.new": "👑 <b>PREMORA'ga xush kelibsiz, {name}!</b>\n<i>Premium Experience, Without Limits.</i>\n\nTelegram Premium, Stars va sovg'alar — o'zingizga yoki do'stingizga, bir necha bosishda.\n\n⚡ Tezkor yetkazish   🔒 Xavfsiz to'lov   🎧 Haqiqiy yordam\n\nDo'konni ochish uchun quyidagi tugmani bosing 👇",
    "welcome.back": "👑 <b>Qaytganingizdan xursandmiz, {name}!</b>\n\nDo'kon bir bosishda ochiladi 👇",
    "home": "👑 <b>PREMORA</b>\n\nDo'konni ochish uchun quyidagi tugmani bosing 👇",
    "btn.back": "🔙 Orqaga",
    "btn.main_menu": "🏠 Asosiy menyu",
    "btn.cancel": "✖️ Bekor qilish",
    "btn.buy_now": "🛒 Sotib olish",
    "btn.pay_now": "💳 To'lash",
    "btn.pay_stars": "⭐ Telegram Stars bilan {amount} to'lash",
    "btn.pay_wallet": "👛 Hamyondan to'lash ({balance})",
    "btn.cancel_order": "❌ Buyurtmani bekor qilish",
    "btn.apply_promo": "🎟 Promokod kiritish",
    "btn.remove_promo": "🗑 Promokodni olib tashlash",
    "btn.change_recipient": "🎯 Boshqa odamga yuborish",
    "btn.recipient_me": "🙋 O'zimga yuborish",
    "btn.order_support": "🎧 Shu buyurtma bo'yicha yordam",
    "btn.refresh": "🔄 Yangilash",
    "btn.language": "🌐 Til",
    "btn.topup": "➕ To'ldirish",
    "btn.history": "📜 Tarix",
    "btn.new_ticket": "✍️ Yangi murojaat",
    "btn.my_tickets": "🗂 Murojaatlarim",
    "btn.reply": "✍️ Javob yozish",
    "btn.close_ticket": "✅ Murojaatni yopish",
    "btn.skip": "⏭ O'tkazib yuborish",
    "btn.no_order": "💬 Umumiy savol",
    "btn.prev": "◀️",
    "btn.next": "▶️",
    "btn.contact_support": "🎧 Yordamga yozish",
    "btn.open_orders": "📦 Buyurtmalarim",
    "catalog.all_title": "🛍 <b>Barcha mahsulotlar</b>\n\nKategoriyani tanlang:",
    "catalog.category_title": "{emoji} <b>{name}</b>\n{description}\n\nMahsulotni tanlang:",
    "catalog.empty": "😔 Hozircha bu yerda mahsulot yo'q.\nIltimos, birozdan keyin qayta tekshiring.",
    "catalog.choose_package": "Paketni tanlang 👇",
    "product.card": (
        "{emoji} <b>{name}</b>\n{divider}\n{description}\n\n🚚 {delivery}\n💰 Narxi: <b>{min_price}</b> dan"
    ),
    "variant.card": (
        "🧾 <b>{product}</b>\n"
        "{divider}\n"
        "📦 Paket: <b>{variant}</b>\n"
        "🔢 Miqdor: <b>{quantity}</b>\n"
        "💰 Narx: <b>{price}</b>\n"
        "🚚 {delivery}"
    ),
    "delivery.auto": "Darhol avtomatik yetkaziladi",
    "delivery.manual": "PREMORA jamoasi yetkazib beradi (odatda bir necha daqiqada)",
    "stock.left": "📊 Faqat <b>{stock}</b> ta qoldi",
    "checkout.title": (
        "🧾 <b>Buyurtmani tasdiqlash</b>\n"
        "{divider}\n"
        "🆔 Buyurtma: <code>{order_id}</code>\n"
        "🛍 Mahsulot: <b>{product}</b>\n"
        "📦 Paket: <b>{variant}</b>\n"
        "🔢 Miqdor: <b>{quantity}</b>\n"
        "🎯 Qabul qiluvchi: <b>{recipient}</b>\n"
        "{discount_line}"
        "💰 Jami: <b>{total}</b>\n"
        "💳 To'lov usuli: <b>Telegram Stars</b>\n"
        "{divider}\n"
        "⏳ Iltimos, {minutes} daqiqa ichida to'lang.\n"
        "<i>Buyurtma faqat Telegram to'lovni tasdiqlagandan so'ng qabul qilinadi.</i>"
    ),
    "checkout.discount_line": "🎟 Promokod <code>{code}</code>: <b>−{discount}</b> ({subtotal} edi)\n",
    "checkout.recipient_me": "siz ({name})",
    "checkout.ask_promo": "🎟 Promokodni yuboring:",
    "checkout.promo_applied": "✅ Promokod qo'llandi: −{discount}",
    "checkout.promo_removed": "🗑 Promokod olib tashlandi.",
    "checkout.ask_recipient": (
        "🎯 Mahsulotni oladigan odamning Telegram <b>@username</b>ini yuboring.\n\n"
        "<i>Boshqa akkauntga sovg'alarni jamoamiz yetkazib beradi.</i>"
    ),
    "checkout.recipient_set": "✅ Qabul qiluvchi yangilandi: @{username}",
    "checkout.invoice_sent": "⭐ Hisob yuborildi — buyurtmani yakunlash uchun yuqoridagi hisobda <b>Pay</b> tugmasini bosing.",
    "checkout.cancelled": "❌ <code>{order_id}</code> buyurtma bekor qilindi.",
    "checkout.wallet_paid": "✅ Hamyondan to'landi. <code>{order_id}</code> buyurtma tasdiqlandi!",
    "checkout.need_username": (
        "ℹ️ Akkauntingizda @username yo'q. Mahsulotni yetkazishimiz uchun Telegram sozlamalarida "
        "username o'rnating yoki boshqa qabul qiluvchini tanlang."
    ),
    "payment.order_paid": (
        "✅ <b>To'lov qabul qilindi!</b>\n\n"
        "🆔 Buyurtma <code>{order_id}</code> · <b>{amount}</b>\n"
        "Buyurtmangizni tayyorlayapmiz. Yetkazilishi bilan sizga xabar beramiz."
    ),
    "payment.topup_credited": "✅ Hamyoningizga <b>{amount}</b> qo'shildi.\n👛 Yangi balans: <b>{balance}</b>",
    "payment.auto_refunded": (
        "↩️ <b>{amount}</b> miqdoridagi to'lov ochiq buyurtmaga mos kelmadi (muddati o'tgan bo'lishi mumkin). "
        "Mablag' Telegram Stars balansingizga qaytarildi."
    ),
    "payment.credited_to_wallet": (
        "👛 <b>{amount}</b> miqdoridagi to'lov ochiq buyurtmaga mos kelmadi. "
        "Mablag' PREMORA hamyoningizga o'tkazildi."
    ),
    "fulfillment.delivered": (
        "🎉 <b>Buyurtma yetkazildi!</b>\n\n"
        "🆔 <code>{order_id}</code> · {product} — {variant}\n"
        "PREMORA'ni tanlaganingiz uchun rahmat 👑"
    ),
    "fulfillment.manual": (
        "⏳ <b>Buyurtma bajarilmoqda</b>\n\n"
        "🆔 <code>{order_id}</code> jamoamiz tomonidan tayyorlanmoqda. Yetkazilishi bilan xabar beramiz."
    ),
    "fulfillment.failed": (
        "⚠️ <b>Yetkazish biroz kechikmoqda</b>\n\n"
        "🆔 <code>{order_id}</code> — jamoamiz xabardor va tez orada hal qiladi. To'lovingiz xavfsiz."
    ),
    "order.refunded_notice": "↩️ <code>{order_id}</code> buyurtma uchun <b>{amount}</b> qaytarildi.",
    "order.expired_notice": "⌛ <code>{order_id}</code> buyurtma o'z vaqtida to'lanmagani uchun bekor bo'ldi.",
    "orders.title": "📦 <b>Buyurtmalarim</b> — {group}",
    "orders.empty": "Bu yerda hali buyurtma yo'q.\nKatalogdan o'zingizga yoqqanini tanlang 🛍",
    "orders.group.active": "🟡 Faol",
    "orders.group.completed": "🟢 Yakunlangan",
    "orders.group.cancelled": "⚪ Bekor qilingan",
    "order.details": (
        "🧾 <b>Buyurtma <code>{order_id}</code></b>\n"
        "{divider}\n"
        "🛍 {product} — {variant}\n"
        "🔢 Miqdor: {quantity}\n"
        "🎯 Qabul qiluvchi: {recipient}\n"
        "💰 Jami: <b>{total}</b>{discount}\n"
        "💳 To'lov: {method}\n"
        "📍 Holat: <b>{status}</b>\n"
        "{divider}\n"
        "🕒 Yaratilgan: {created}\n"
        "✅ To'langan: {paid}\n"
        "🚚 Yetkazilgan: {delivered}"
    ),
    "status.PENDING": "🕓 Tasdiqlash kutilmoqda",
    "status.WAITING_FOR_PAYMENT": "⏳ To'lov kutilmoqda",
    "status.PAID": "💰 To'langan",
    "status.PROCESSING": "⚙️ Bajarilmoqda",
    "status.DELIVERED": "✅ Yetkazildi",
    "status.FAILED": "⚠️ Yetkazishda muammo",
    "status.CANCELLED": "❌ Bekor qilingan",
    "status.REFUNDED": "↩️ Qaytarilgan",
    "method.TELEGRAM_STARS": "⭐ Telegram Stars",
    "method.WALLET": "👛 Hamyon",
    "method.none": "—",
    "wallet.title": (
        "💳 <b>Hamyonim</b>\n"
        "{divider}\n"
        "👛 Balans: <b>{balance}</b>\n"
        "🛒 Buyurtmalar: <b>{orders}</b> · Sarflangan: <b>{spent}</b>\n\n"
        "<i>Telegram Stars bilan to'ldiring va buyurtmalarni bir bosishda to'lang.</i>"
    ),
    "wallet.choose_topup": "➕ <b>Hamyonni to'ldirish</b>\n\nMiqdorni tanlang:",
    "wallet.history_title": "📜 <b>Hamyon tarixi</b>",
    "wallet.history_empty": "Hali tranzaksiyalar yo'q.",
    "tx.TOPUP": "➕ To'ldirish",
    "tx.PURCHASE": "🛒 Xarid",
    "tx.STARS_PAYMENT": "⭐ Stars to'lovi",
    "tx.REFUND": "↩️ Qaytarish",
    "tx.ADJUSTMENT": "🛠 Tuzatish",
    "support.title": (
        "🎧 <b>PREMORA yordam xizmati</b>\n\n"
        "Buyurtma, to'lov va boshqa savollarda yordam beramiz.\n"
        "Murojaat qoldiring — jamoamiz shu chatda javob beradi."
    ),
    "support.paysupport": (
        "💳 <b>To'lov bo'yicha yordam</b>\n\n"
        "To'lov yoki pulni qaytarishda muammo bormi? Tegishli buyurtmani tanlang va nima bo'lganini yozing. "
        "To'lovlar Telegram orqali amalga oshadi; biz hammasini tekshirib, javob beramiz."
    ),
    "support.choose_order": "📦 Murojaatingiz qaysi buyurtma haqida?",
    "support.describe": (
        "✍️ Muammoni bitta xabarda yozing.\n"
        "Izoh bilan <b>skrinshot</b> yoki <b>fayl</b> ham yuborishingiz mumkin."
    ),
    "support.created": "✅ <b>#{ticket_id}</b> murojaat yaratildi. Jamoamiz tez orada shu yerda javob beradi.",
    "support.message_added": "✅ Xabar <b>#{ticket_id}</b> murojaatga qo'shildi.",
    "support.no_tickets": "Sizda hali murojaatlar yo'q.",
    "support.my_tickets": "🗂 <b>Murojaatlarim</b>",
    "support.ticket_view": (
        "🎫 <b>Murojaat #{ticket_id}</b> · {status}\n📦 Buyurtma: {order}\n{divider}\n{messages}"
    ),
    "support.admin_reply": "💬 <b>PREMORA yordam</b> · murojaat #{ticket_id}\n\n{text}",
    "support.closed": "✅ <b>#{ticket_id}</b> murojaat yopildi. Rahmat!",
    "support.status_changed": "🎫 <b>#{ticket_id}</b> murojaat holati: <b>{status}</b>",
    "support.unsupported": "Iltimos, matn, rasm yoki hujjat yuboring.",
    "support.you": "Siz",
    "support.team": "Yordam",
    "support.contact_direct": "\n\n@{username} ga ham yozishingiz mumkin.",
    "ticket.OPEN": "🟡 Ochiq",
    "ticket.IN_PROGRESS": "🔵 Ko'rib chiqilmoqda",
    "ticket.RESOLVED": "🟢 Hal qilindi",
    "ticket.CLOSED": "⚪ Yopilgan",
    "about.text": (
        "👑 <b>PREMORA</b>\n"
        "<i>Premium Experience, Without Limits.</i>\n"
        "{divider}\n"
        "PREMORA — premium Telegram xizmatlari do'koni:\n"
        "💎 Telegram Premium\n⭐ Telegram Stars\n🎁 Telegram sovg'alari\n🛍 Tez orada boshqa raqamli mahsulotlar\n\n"
        "🔒 <b>Xavfsiz</b> — to'lovlar rasmiy Telegram Stars tizimi orqali.\n"
        "⚡ <b>Tezkor</b> — ko'p mahsulotlar avtomatik yetkaziladi.\n"
        "🎧 <b>Yordam</b> — har bir murojaatga haqiqiy odamlar javob beradi.\n\n"
        "📜 Buyruqlar: /start · /support · /paysupport · /language"
    ),
    "language.choose": "🌐 Tilni tanlang:",
    "language.changed": "✅ Til o'zbekchaga o'zgartirildi.",
    "system.blocked": "⛔ PREMORA'dan foydalanishingiz cheklangan. Xato deb hisoblasangiz, yordamga yozing.",
    "system.maintenance": "🛠 PREMORA'da qisqa texnik ishlar olib borilmoqda. Bir necha daqiqadan so'ng urinib ko'ring.",
    "system.outdated": "Bu tugma endi faol emas. Iltimos, menyuni qayta oching.",
    "system.throttled": "⏳ Juda tez — biroz kuting.",
    "system.action_cancelled": "✖️ Bekor qilindi.",
    "system.unknown": "Tushunmadim 🤔 Iltimos, pastdagi menyu tugmalaridan foydalaning.",
    "error.generic": "⚠️ Nimadir xato ketdi. Qayta urinib ko'ring — takrorlansa, /support ga yozing.",
    "error.not_found": "🔍 Topilmadi. U o'chirilgan bo'lishi mumkin.",
    "error.product_unavailable": "😔 Bu mahsulot hozircha mavjud emas.",
    "error.out_of_stock": "😔 Bu paket hozircha tugagan.",
    "error.order_state": "ℹ️ Bu buyurtmani endi o'zgartirib bo'lmaydi.",
    "error.order_expired": "⌛ Buyurtma muddati o'tgan. Iltimos, yangisini yarating.",
    "error.too_many_orders": "ℹ️ To'lanmagan buyurtmalaringiz juda ko'p. 📦 Buyurtmalarim bo'limida birini to'lang yoki bekor qiling.",
    "error.insufficient_balance": "👛 Balans yetarli emas ({balance}). Avval hamyonni to'ldiring.",
    "error.discount_invalid": "🎟 Promokod noto'g'ri.",
    "error.discount_expired": "🎟 Promokod muddati tugagan.",
    "error.discount_exhausted": "🎟 Promokod limiti tugagan.",
    "error.discount_used": "🎟 Siz bu promokoddan allaqachon foydalangansiz.",
    "error.discount_not_applicable": "🎟 Bu promokod ushbu mahsulotga amal qilmaydi.",
    "error.discount_min_amount": "🎟 Bu promokod kamida {amount} lik buyurtma uchun.",
    "error.payment_verification": "⚠️ To'lovni tasdiqlab bo'lmadi. Iltimos, /paysupport ga yozing.",
    "error.payment_unknown": "Bu hisob endi amal qilmaydi. Iltimos, yangi buyurtma yarating.",
    "error.payment_not_pending": "Bu hisob allaqachon to'langan yoki bekor qilingan.",
    "error.payment_mismatch": "Hisob summasi o'zgargan. Iltimos, buyurtmani qayta oching.",
    "error.refund_failed": "Pulni qaytarib bo'lmadi. Keyinroq urinib ko'ring.",
    "error.refund_not_allowed": "Bu to'lovni qaytarib bo'lmaydi.",
    "error.validation": "⚠️ Qiymatni tekshirib, qayta urinib ko'ring.",
    "error.bad_username": "⚠️ To'g'ri Telegram username yuboring, masalan @premora_user",
    "error.bad_amount": "⚠️ Noto'g'ri miqdor.",
    "error.sales_disabled": "🛠 Sotuvlar vaqtincha to'xtatilgan. Keyinroq urinib ko'ring.",
    "error.text_too_long": "⚠️ Xabar juda uzun (ko'pi bilan {limit} belgi).",
    "topup.credited": "✅ Hamyoningizga <b>{amount}</b> tushdi.\n👛 Yangi balans: <b>{balance}</b>",
    "topup.rejected": "❌ <code>{topup_id}</code> to'ldirish ({amount}) tasdiqlanmadi.\nSabab: {reason}\n\nAgar pulni o'tkazgan bo'lsangiz, chek bilan /support ga yozing.",
    "error.topup_amount": "Summa {min} dan {max} gacha bo'lishi kerak.",
    "error.topup_method": "Bu to'lov usuli hozir mavjud emas.",
    "error.topup_state": "Bu to'ldirishni endi o'zgartirib bo'lmaydi.",
    "error.receipt_failed": "Chekni jamoamizga yuborib bo'lmadi. Qayta urinib ko'ring.",
    "error.receipt_duplicate": "Bu chek boshqa to'ldirish uchun allaqachon yuborilgan. Aynan shu to'lov chekini yuboring.",
    "error.topup_busy": "Hozir shu summadagi to'ldirishlar juda ko'p. Biroz boshqacha summa kiriting.",
    "error.receipt_too_large": "Fayl juda katta (ko'pi bilan 10 MB).",
    "error.receipt_not_image": "Chekning rasmini yoki skrinshotini yuklang (JPG, PNG yoki WEBP).",
    "start.open_shop": "🛍 Do'konni ochish",
    "btn.help": "💬 Yordam",
    "btn.open_order": "📦 Buyurtmani ko'rish",
    "product.premium_description": "Rasmiy Telegram Premium obunasi — bot uni to'g'ridan-to'g'ri akkauntga sovg'a qiladi.",
    "product.stars_description": "Stars'ni jamoamiz akkauntga yuboradi, odatda bir necha daqiqada.",
    "product.gifts_description": "Rasmiy Telegram sovg'asi — bot uni to'g'ridan-to'g'ri profilga yuboradi.",
}
