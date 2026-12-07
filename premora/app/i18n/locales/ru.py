TEXTS: dict[str, str] = {
    "menu.premium": "💎 Telegram Premium",
    "menu.stars": "⭐ Telegram Stars",
    "menu.gifts": "🎁 Подарки Telegram",
    "menu.all": "🛍 Все товары",
    "menu.orders": "📦 Мои заказы",
    "menu.wallet": "💳 Мой кошелёк",
    "menu.support": "🎧 Поддержка",
    "menu.about": "ℹ️ О PREMORA",
    "menu.placeholder": "Выберите раздел ниже 👇",
    "welcome.new": "👑 <b>Добро пожаловать в PREMORA, {name}!</b>\n<i>Premium Experience, Without Limits.</i>\n\nTelegram Premium, Stars и подарки — себе или другу, в пару касаний.\n\n⚡ Быстрая выдача   🔒 Безопасная оплата   🎧 Живая поддержка\n\nНажмите кнопку ниже, чтобы открыть магазин 👇",
    "welcome.back": "👑 <b>С возвращением, {name}!</b>\n\nМагазин открывается в одно касание 👇",
    "home": "👑 <b>PREMORA</b>\n\nНажмите кнопку ниже, чтобы открыть магазин 👇",
    "btn.back": "🔙 Назад",
    "btn.main_menu": "🏠 Главное меню",
    "btn.cancel": "✖️ Отмена",
    "btn.buy_now": "🛒 Купить",
    "btn.pay_now": "💳 Оплатить",
    "btn.pay_stars": "⭐ Оплатить {amount} через Telegram Stars",
    "btn.pay_wallet": "👛 Оплатить с кошелька ({balance})",
    "btn.cancel_order": "❌ Отменить заказ",
    "btn.apply_promo": "🎟 Ввести промокод",
    "btn.remove_promo": "🗑 Убрать промокод",
    "btn.change_recipient": "🎯 Отправить другому человеку",
    "btn.recipient_me": "🙋 Отправить мне",
    "btn.order_support": "🎧 Помощь по заказу",
    "btn.refresh": "🔄 Обновить",
    "btn.language": "🌐 Язык",
    "btn.topup": "➕ Пополнить",
    "btn.history": "📜 История",
    "btn.new_ticket": "✍️ Новое обращение",
    "btn.my_tickets": "🗂 Мои обращения",
    "btn.reply": "✍️ Ответить",
    "btn.close_ticket": "✅ Закрыть обращение",
    "btn.skip": "⏭ Пропустить",
    "btn.no_order": "💬 Общий вопрос",
    "btn.prev": "◀️",
    "btn.next": "▶️",
    "btn.contact_support": "🎧 Написать в поддержку",
    "btn.open_orders": "📦 Мои заказы",
    "catalog.all_title": "🛍 <b>Все товары</b>\n\nВыберите категорию:",
    "catalog.category_title": "{emoji} <b>{name}</b>\n{description}\n\nВыберите товар:",
    "catalog.empty": "😔 Сейчас здесь ничего нет.\nПожалуйста, загляните чуть позже.",
    "catalog.choose_package": "Выберите пакет 👇",
    "product.card": (
        "{emoji} <b>{name}</b>\n{divider}\n{description}\n\n🚚 {delivery}\n💰 От <b>{min_price}</b>"
    ),
    "variant.card": (
        "🧾 <b>{product}</b>\n"
        "{divider}\n"
        "📦 Пакет: <b>{variant}</b>\n"
        "🔢 Количество: <b>{quantity}</b>\n"
        "💰 Цена: <b>{price}</b>\n"
        "🚚 {delivery}"
    ),
    "delivery.auto": "Мгновенная автоматическая доставка",
    "delivery.manual": "Доставляет команда PREMORA (обычно за несколько минут)",
    "stock.left": "📊 Осталось всего <b>{stock}</b>",
    "checkout.title": (
        "🧾 <b>Подтверждение заказа</b>\n"
        "{divider}\n"
        "🆔 Заказ: <code>{order_id}</code>\n"
        "🛍 Товар: <b>{product}</b>\n"
        "📦 Пакет: <b>{variant}</b>\n"
        "🔢 Количество: <b>{quantity}</b>\n"
        "🎯 Получатель: <b>{recipient}</b>\n"
        "{discount_line}"
        "💰 Итого: <b>{total}</b>\n"
        "💳 Способ оплаты: <b>Telegram Stars</b>\n"
        "{divider}\n"
        "⏳ Пожалуйста, оплатите в течение {minutes} минут.\n"
        "<i>Заказ подтверждается только после подтверждения оплаты Telegram.</i>"
    ),
    "checkout.discount_line": "🎟 Промокод <code>{code}</code>: <b>−{discount}</b> (было {subtotal})\n",
    "checkout.recipient_me": "вы ({name})",
    "checkout.ask_promo": "🎟 Отправьте промокод:",
    "checkout.promo_applied": "✅ Промокод применён: −{discount}",
    "checkout.promo_removed": "🗑 Промокод удалён.",
    "checkout.ask_recipient": (
        "🎯 Отправьте Telegram <b>@username</b> человека, который получит этот товар.\n\n"
        "<i>Подарки на другой аккаунт доставляет наша команда.</i>"
    ),
    "checkout.recipient_set": "✅ Получатель обновлён: @{username}",
    "checkout.invoice_sent": "⭐ Счёт отправлен — нажмите <b>Pay</b> в счёте выше, чтобы завершить заказ.",
    "checkout.cancelled": "❌ Заказ <code>{order_id}</code> отменён.",
    "checkout.wallet_paid": "✅ Оплачено с кошелька. Заказ <code>{order_id}</code> подтверждён!",
    "checkout.need_username": (
        "ℹ️ У вашего аккаунта нет @username. Установите его в настройках Telegram "
        "или выберите другого получателя, чтобы мы могли доставить товар."
    ),
    "payment.order_paid": (
        "✅ <b>Оплата получена!</b>\n\n"
        "🆔 Заказ <code>{order_id}</code> · <b>{amount}</b>\n"
        "Мы уже готовим ваш заказ и сообщим, как только он будет доставлен."
    ),
    "payment.topup_credited": "✅ На кошелёк зачислено <b>{amount}</b>.\n👛 Новый баланс: <b>{balance}</b>",
    "payment.auto_refunded": (
        "↩️ Платёж на <b>{amount}</b> не удалось сопоставить с открытым заказом (возможно, он истёк). "
        "Средства возвращены на ваш баланс Telegram Stars."
    ),
    "payment.credited_to_wallet": (
        "👛 Платёж на <b>{amount}</b> не удалось сопоставить с открытым заказом. "
        "Средства зачислены на ваш кошелёк PREMORA."
    ),
    "fulfillment.delivered": (
        "🎉 <b>Заказ доставлен!</b>\n\n"
        "🆔 <code>{order_id}</code> · {product} — {variant}\n"
        "Спасибо, что выбрали PREMORA 👑"
    ),
    "fulfillment.manual": (
        "⏳ <b>Заказ в работе</b>\n\n"
        "🆔 <code>{order_id}</code> готовит наша команда. Мы сообщим, как только он будет доставлен."
    ),
    "fulfillment.failed": (
        "⚠️ <b>Доставка занимает больше времени</b>\n\n"
        "🆔 <code>{order_id}</code> — команда уже уведомлена и скоро всё решит. Ваш платёж в безопасности."
    ),
    "order.refunded_notice": "↩️ По заказу <code>{order_id}</code> оформлен возврат: <b>{amount}</b>.",
    "order.expired_notice": "⌛ Заказ <code>{order_id}</code> отменён, так как не был оплачен вовремя.",
    "orders.title": "📦 <b>Мои заказы</b> — {group}",
    "orders.empty": "Здесь пока нет заказов.\nЗагляните в каталог 🛍",
    "orders.group.active": "🟡 Активные",
    "orders.group.completed": "🟢 Завершённые",
    "orders.group.cancelled": "⚪ Отменённые",
    "order.details": (
        "🧾 <b>Заказ <code>{order_id}</code></b>\n"
        "{divider}\n"
        "🛍 {product} — {variant}\n"
        "🔢 Количество: {quantity}\n"
        "🎯 Получатель: {recipient}\n"
        "💰 Итого: <b>{total}</b>{discount}\n"
        "💳 Оплата: {method}\n"
        "📍 Статус: <b>{status}</b>\n"
        "{divider}\n"
        "🕒 Создан: {created}\n"
        "✅ Оплачен: {paid}\n"
        "🚚 Доставлен: {delivered}"
    ),
    "status.PENDING": "🕓 Ожидает подтверждения",
    "status.WAITING_FOR_PAYMENT": "⏳ Ожидает оплаты",
    "status.PAID": "💰 Оплачен",
    "status.PROCESSING": "⚙️ В обработке",
    "status.DELIVERED": "✅ Доставлен",
    "status.FAILED": "⚠️ Проблема с доставкой",
    "status.CANCELLED": "❌ Отменён",
    "status.REFUNDED": "↩️ Возвращён",
    "method.TELEGRAM_STARS": "⭐ Telegram Stars",
    "method.WALLET": "👛 Кошелёк",
    "method.none": "—",
    "wallet.title": (
        "💳 <b>Мой кошелёк</b>\n"
        "{divider}\n"
        "👛 Баланс: <b>{balance}</b>\n"
        "🛒 Заказов: <b>{orders}</b> · Потрачено: <b>{spent}</b>\n\n"
        "<i>Пополняйте через Telegram Stars и оплачивайте заказы в одно касание.</i>"
    ),
    "wallet.choose_topup": "➕ <b>Пополнение кошелька</b>\n\nВыберите сумму:",
    "wallet.history_title": "📜 <b>История кошелька</b>",
    "wallet.history_empty": "Операций пока нет.",
    "tx.TOPUP": "➕ Пополнение",
    "tx.PURCHASE": "🛒 Покупка",
    "tx.STARS_PAYMENT": "⭐ Оплата Stars",
    "tx.REFUND": "↩️ Возврат",
    "tx.ADJUSTMENT": "🛠 Корректировка",
    "support.title": (
        "🎧 <b>Поддержка PREMORA</b>\n\n"
        "Поможем с заказами, оплатой и любыми вопросами.\n"
        "Создайте обращение — команда ответит прямо в этом чате."
    ),
    "support.paysupport": (
        "💳 <b>Поддержка по оплате</b>\n\n"
        "Проблема с платежом или возвратом? Выберите заказ и опишите, что произошло. "
        "Платежи проводит Telegram; мы всё проверим и ответим вам."
    ),
    "support.choose_order": "📦 К какому заказу относится обращение?",
    "support.describe": (
        "✍️ Опишите проблему одним сообщением.\nМожно прикрепить <b>скриншот</b> или <b>файл</b> с подписью."
    ),
    "support.created": "✅ Обращение <b>#{ticket_id}</b> создано. Команда скоро ответит здесь.",
    "support.message_added": "✅ Сообщение добавлено в обращение <b>#{ticket_id}</b>.",
    "support.no_tickets": "У вас пока нет обращений.",
    "support.my_tickets": "🗂 <b>Мои обращения</b>",
    "support.ticket_view": (
        "🎫 <b>Обращение #{ticket_id}</b> · {status}\n📦 Заказ: {order}\n{divider}\n{messages}"
    ),
    "support.admin_reply": "💬 <b>Поддержка PREMORA</b> · обращение #{ticket_id}\n\n{text}",
    "support.closed": "✅ Обращение <b>#{ticket_id}</b> закрыто. Спасибо!",
    "support.status_changed": "🎫 Статус обращения <b>#{ticket_id}</b>: <b>{status}</b>",
    "support.unsupported": "Пожалуйста, отправьте текст, фото или документ.",
    "support.you": "Вы",
    "support.team": "Поддержка",
    "support.contact_direct": "\n\nТакже можно написать @{username}.",
    "ticket.OPEN": "🟡 Открыто",
    "ticket.IN_PROGRESS": "🔵 В работе",
    "ticket.RESOLVED": "🟢 Решено",
    "ticket.CLOSED": "⚪ Закрыто",
    "about.text": (
        "👑 <b>PREMORA</b>\n"
        "<i>Premium Experience, Without Limits.</i>\n"
        "{divider}\n"
        "PREMORA — маркетплейс премиальных сервисов Telegram:\n"
        "💎 Telegram Premium\n⭐ Telegram Stars\n🎁 Подарки Telegram\n🛍 Скоро — другие цифровые товары\n\n"
        "🔒 <b>Безопасно</b> — оплата через официальную систему Telegram Stars.\n"
        "⚡ <b>Быстро</b> — многие товары доставляются автоматически.\n"
        "🎧 <b>С поддержкой</b> — на каждое обращение отвечают живые люди.\n\n"
        "📜 Команды: /start · /support · /paysupport · /language"
    ),
    "language.choose": "🌐 Выберите язык:",
    "language.changed": "✅ Язык изменён на русский.",
    "system.blocked": "⛔ Ваш доступ к PREMORA ограничен. Если это ошибка, напишите в поддержку.",
    "system.maintenance": "🛠 В PREMORA идут короткие технические работы. Попробуйте через несколько минут.",
    "system.outdated": "Эта кнопка больше не активна. Откройте меню заново.",
    "system.throttled": "⏳ Слишком быстро — подождите немного.",
    "system.action_cancelled": "✖️ Отменено.",
    "system.unknown": "Не понял 🤔 Пожалуйста, используйте кнопки меню ниже.",
    "error.generic": "⚠️ Что-то пошло не так. Попробуйте ещё раз — если повторится, напишите в /support.",
    "error.not_found": "🔍 Не найдено. Возможно, это было удалено.",
    "error.product_unavailable": "😔 Этот товар сейчас недоступен.",
    "error.out_of_stock": "😔 Этот пакет сейчас закончился.",
    "error.order_state": "ℹ️ Этот заказ уже нельзя изменить.",
    "error.order_expired": "⌛ Срок заказа истёк. Создайте новый.",
    "error.too_many_orders": "ℹ️ У вас слишком много неоплаченных заказов. Оплатите или отмените один в 📦 Мои заказы.",
    "error.insufficient_balance": "👛 Недостаточно средств ({balance}). Сначала пополните кошелёк.",
    "error.discount_invalid": "🎟 Промокод недействителен.",
    "error.discount_expired": "🎟 Срок действия промокода истёк.",
    "error.discount_exhausted": "🎟 Лимит промокода исчерпан.",
    "error.discount_used": "🎟 Вы уже использовали этот промокод.",
    "error.discount_not_applicable": "🎟 Этот промокод не действует для этого товара.",
    "error.discount_min_amount": "🎟 Промокод действует для заказов от {amount}.",
    "error.payment_verification": "⚠️ Не удалось проверить платёж. Напишите в /paysupport.",
    "error.payment_unknown": "Этот счёт больше не действителен. Создайте новый заказ.",
    "error.payment_not_pending": "Этот счёт уже оплачен или отменён.",
    "error.payment_mismatch": "Сумма счёта изменилась. Откройте заказ заново.",
    "error.refund_failed": "Не удалось оформить возврат. Попробуйте позже.",
    "error.refund_not_allowed": "Этот платёж нельзя вернуть.",
    "error.validation": "⚠️ Проверьте значение и попробуйте снова.",
    "error.bad_username": "⚠️ Отправьте корректный username Telegram, например @premora_user",
    "error.bad_amount": "⚠️ Неверная сумма.",
    "error.sales_disabled": "🛠 Продажи временно приостановлены. Попробуйте позже.",
    "error.text_too_long": "⚠️ Сообщение слишком длинное (максимум {limit} символов).",
    "topup.credited": "✅ На ваш кошелёк зачислено <b>{amount}</b>.\n👛 Новый баланс: <b>{balance}</b>",
    "topup.rejected": "❌ Пополнение <code>{topup_id}</code> ({amount}) не подтверждено.\nПричина: {reason}\n\nЕсли вы отправили деньги, напишите в /support и приложите чек.",
    "error.topup_amount": "Сумма должна быть от {min} до {max}.",
    "error.topup_method": "Этот способ оплаты сейчас недоступен.",
    "error.topup_state": "Это пополнение уже нельзя изменить.",
    "error.receipt_failed": "Не удалось отправить чек нашей команде. Попробуйте ещё раз.",
    "error.receipt_duplicate": "Этот чек уже отправлен для другого пополнения. Отправьте чек именно этого платежа.",
    "error.topup_busy": "Сейчас открыто слишком много пополнений на эту сумму. Укажите немного другую сумму.",
    "error.receipt_too_large": "Файл слишком большой (максимум 10 МБ).",
    "error.receipt_not_image": "Загрузите фото или скриншот чека (JPG, PNG или WEBP).",
    "start.open_shop": "🛍 Открыть магазин",
    "btn.help": "💬 Помощь",
    "btn.open_order": "📦 Открыть заказ",
    "product.premium_description": "Официальная подписка Telegram Premium — бот дарит её прямо на аккаунт.",
    "product.stars_description": "Stars на аккаунт отправит наша команда, обычно за несколько минут.",
    "product.gifts_description": "Официальный подарок Telegram — бот отправит его прямо в профиль.",
}
