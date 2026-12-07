TEXTS: dict[str, str] = {
    # --- main menu (reply keyboard) ---------------------------------------
    "menu.premium": "💎 Telegram Premium",
    "menu.stars": "⭐ Telegram Stars",
    "menu.gifts": "🎁 Telegram Gifts",
    "menu.all": "🛍 All Products",
    "menu.orders": "📦 My Orders",
    "menu.wallet": "💳 My Wallet",
    "menu.support": "🎧 Support",
    "menu.about": "ℹ️ About PREMORA",
    "menu.placeholder": "Choose a section below 👇",
    # --- welcome ------------------------------------------------------------
    "welcome.new": "👑 <b>Welcome to PREMORA, {name}!</b>\n<i>Premium Experience, Without Limits.</i>\n\nTelegram Premium, Stars and gifts — for you or a friend, in a few taps.\n\n⚡ Fast delivery   🔒 Secure payments   🎧 Real support\n\nTap the button below to open the shop 👇",
    "welcome.back": "👑 <b>Welcome back, {name}!</b>\n\nThe shop opens in one tap 👇",
    "home": "👑 <b>PREMORA</b>\n\nTap the button below to open the shop 👇",
    # --- common buttons -----------------------------------------------------
    "btn.back": "🔙 Back",
    "btn.main_menu": "🏠 Main Menu",
    "btn.cancel": "✖️ Cancel",
    "btn.buy_now": "🛒 Buy Now",
    "btn.pay_now": "💳 Pay Now",
    "btn.pay_stars": "⭐ Pay {amount} with Telegram Stars",
    "btn.pay_wallet": "👛 Pay from wallet ({balance})",
    "btn.cancel_order": "❌ Cancel Order",
    "btn.apply_promo": "🎟 Apply promo code",
    "btn.remove_promo": "🗑 Remove promo code",
    "btn.change_recipient": "🎯 Send to someone else",
    "btn.recipient_me": "🙋 Send to me",
    "btn.order_support": "🎧 Help with this order",
    "btn.refresh": "🔄 Refresh",
    "btn.language": "🌐 Language",
    "btn.topup": "➕ Top up",
    "btn.history": "📜 History",
    "btn.new_ticket": "✍️ New request",
    "btn.my_tickets": "🗂 My requests",
    "btn.reply": "✍️ Reply",
    "btn.close_ticket": "✅ Close request",
    "btn.skip": "⏭ Skip",
    "btn.no_order": "💬 General question",
    "btn.prev": "◀️",
    "btn.next": "▶️",
    "btn.contact_support": "🎧 Contact support",
    "btn.open_orders": "📦 My Orders",
    # --- catalog ----------------------------------------------------------------
    "catalog.all_title": "🛍 <b>All Products</b>\n\nChoose a category:",
    "catalog.category_title": "{emoji} <b>{name}</b>\n{description}\n\nChoose a product:",
    "catalog.empty": "😔 Nothing is available here right now.\nPlease check back a little later.",
    "catalog.choose_package": "Choose a package 👇",
    "product.card": (
        "{emoji} <b>{name}</b>\n{divider}\n{description}\n\n🚚 {delivery}\n💰 From <b>{min_price}</b>"
    ),
    "variant.card": (
        "🧾 <b>{product}</b>\n"
        "{divider}\n"
        "📦 Package: <b>{variant}</b>\n"
        "🔢 Quantity: <b>{quantity}</b>\n"
        "💰 Price: <b>{price}</b>\n"
        "🚚 {delivery}"
    ),
    "delivery.auto": "Instant automatic delivery",
    "delivery.manual": "Delivered by the PREMORA team (usually within minutes)",
    "stock.left": "📊 Only <b>{stock}</b> left",
    # --- checkout ---------------------------------------------------------------
    "checkout.title": (
        "🧾 <b>Order confirmation</b>\n"
        "{divider}\n"
        "🆔 Order: <code>{order_id}</code>\n"
        "🛍 Product: <b>{product}</b>\n"
        "📦 Package: <b>{variant}</b>\n"
        "🔢 Quantity: <b>{quantity}</b>\n"
        "🎯 Recipient: <b>{recipient}</b>\n"
        "{discount_line}"
        "💰 Total: <b>{total}</b>\n"
        "💳 Payment method: <b>Telegram Stars</b>\n"
        "{divider}\n"
        "⏳ Please pay within {minutes} minutes.\n"
        "<i>Your order is confirmed only after Telegram confirms the payment.</i>"
    ),
    "checkout.discount_line": "🎟 Promo <code>{code}</code>: <b>−{discount}</b> (was {subtotal})\n",
    "checkout.recipient_me": "you ({name})",
    "checkout.ask_promo": "🎟 Send your promo code:",
    "checkout.promo_applied": "✅ Promo code applied: −{discount}",
    "checkout.promo_removed": "🗑 Promo code removed.",
    "checkout.ask_recipient": (
        "🎯 Send the Telegram <b>@username</b> of the person who should receive this product.\n\n"
        "<i>Gifts to another account are delivered by our team.</i>"
    ),
    "checkout.recipient_set": "✅ Recipient updated: @{username}",
    "checkout.invoice_sent": "⭐ Invoice sent — tap <b>Pay</b> on the invoice above to complete your order.",
    "checkout.cancelled": "❌ Order <code>{order_id}</code> has been cancelled.",
    "checkout.wallet_paid": "✅ Paid from your wallet. Order <code>{order_id}</code> is confirmed!",
    "checkout.need_username": (
        "ℹ️ Your account has no @username. Please set one in Telegram settings "
        "or choose another recipient so we can deliver this product."
    ),
    # --- payments -----------------------------------------------------------------
    "payment.order_paid": (
        "✅ <b>Payment received!</b>\n\n"
        "🆔 Order <code>{order_id}</code> · <b>{amount}</b>\n"
        "We're preparing your order now. You'll get a message as soon as it is delivered."
    ),
    "payment.topup_credited": "✅ <b>{amount}</b> added to your wallet.\n👛 New balance: <b>{balance}</b>",
    "payment.auto_refunded": (
        "↩️ We received a payment of <b>{amount}</b> that couldn't be matched to an open order "
        "(it may have expired). It has been refunded to your Telegram Stars balance."
    ),
    "payment.credited_to_wallet": (
        "👛 We received a payment of <b>{amount}</b> that couldn't be matched to an open order. "
        "It has been credited to your PREMORA wallet."
    ),
    # --- fulfillment notifications ------------------------------------------------
    "fulfillment.delivered": (
        "🎉 <b>Order delivered!</b>\n\n"
        "🆔 <code>{order_id}</code> · {product} — {variant}\n"
        "Thank you for choosing PREMORA 👑"
    ),
    "fulfillment.manual": (
        "⏳ <b>Order in progress</b>\n\n"
        "🆔 <code>{order_id}</code> is being prepared by our team. We'll notify you as soon as it's delivered."
    ),
    "fulfillment.failed": (
        "⚠️ <b>Delivery is taking longer than expected</b>\n\n"
        "🆔 <code>{order_id}</code> — our team has been notified and will resolve it shortly. "
        "Your payment is safe."
    ),
    "order.refunded_notice": "↩️ Order <code>{order_id}</code> has been refunded: <b>{amount}</b>.",
    "order.expired_notice": "⌛ Order <code>{order_id}</code> expired because it wasn't paid in time.",
    # --- orders -------------------------------------------------------------------
    "orders.title": "📦 <b>My Orders</b> — {group}",
    "orders.empty": "You don't have orders here yet.\nBrowse the catalog to find something you like 🛍",
    "orders.group.active": "🟡 Active",
    "orders.group.completed": "🟢 Completed",
    "orders.group.cancelled": "⚪ Cancelled",
    "order.details": (
        "🧾 <b>Order <code>{order_id}</code></b>\n"
        "{divider}\n"
        "🛍 {product} — {variant}\n"
        "🔢 Quantity: {quantity}\n"
        "🎯 Recipient: {recipient}\n"
        "💰 Total: <b>{total}</b>{discount}\n"
        "💳 Paid with: {method}\n"
        "📍 Status: <b>{status}</b>\n"
        "{divider}\n"
        "🕒 Created: {created}\n"
        "✅ Paid: {paid}\n"
        "🚚 Delivered: {delivered}"
    ),
    "status.PENDING": "🕓 Awaiting confirmation",
    "status.WAITING_FOR_PAYMENT": "⏳ Waiting for payment",
    "status.PAID": "💰 Paid",
    "status.PROCESSING": "⚙️ Processing",
    "status.DELIVERED": "✅ Delivered",
    "status.FAILED": "⚠️ Delivery issue",
    "status.CANCELLED": "❌ Cancelled",
    "status.REFUNDED": "↩️ Refunded",
    "method.TELEGRAM_STARS": "⭐ Telegram Stars",
    "method.WALLET": "👛 Wallet",
    "method.none": "—",
    # --- wallet ---------------------------------------------------------------------
    "wallet.title": (
        "💳 <b>My Wallet</b>\n"
        "{divider}\n"
        "👛 Balance: <b>{balance}</b>\n"
        "🛒 Orders: <b>{orders}</b> · Spent: <b>{spent}</b>\n\n"
        "<i>Top up with Telegram Stars and pay for orders in one tap.</i>"
    ),
    "wallet.choose_topup": "➕ <b>Top up your wallet</b>\n\nChoose an amount:",
    "wallet.history_title": "📜 <b>Wallet history</b>",
    "wallet.history_empty": "No transactions yet.",
    "tx.TOPUP": "➕ Top-up",
    "tx.PURCHASE": "🛒 Purchase",
    "tx.STARS_PAYMENT": "⭐ Stars payment",
    "tx.REFUND": "↩️ Refund",
    "tx.ADJUSTMENT": "🛠 Adjustment",
    # --- support --------------------------------------------------------------------------
    "support.title": (
        "🎧 <b>PREMORA Support</b>\n\n"
        "We're here to help with orders, payments and anything else.\n"
        "Open a request and our team will reply right here in the chat."
    ),
    "support.paysupport": (
        "💳 <b>Payment support</b>\n\n"
        "Problems with a payment or a refund? Choose the order it concerns and describe what happened. "
        "Payments are processed by Telegram; we'll check every detail and get back to you."
    ),
    "support.choose_order": "📦 Which order is your request about?",
    "support.describe": (
        "✍️ Describe your issue in one message.\n"
        "You can attach a <b>screenshot</b> or a <b>file</b> with a caption."
    ),
    "support.created": "✅ Request <b>#{ticket_id}</b> created. Our team will reply here soon.",
    "support.message_added": "✅ Message added to request <b>#{ticket_id}</b>.",
    "support.no_tickets": "You don't have any support requests yet.",
    "support.my_tickets": "🗂 <b>My requests</b>",
    "support.ticket_view": (
        "🎫 <b>Request #{ticket_id}</b> · {status}\n📦 Order: {order}\n{divider}\n{messages}"
    ),
    "support.admin_reply": "💬 <b>PREMORA Support</b> · request #{ticket_id}\n\n{text}",
    "support.closed": "✅ Request <b>#{ticket_id}</b> has been closed. Thank you!",
    "support.status_changed": "🎫 Request <b>#{ticket_id}</b> status: <b>{status}</b>",
    "support.unsupported": "Please send text, a photo or a document.",
    "support.you": "You",
    "support.team": "Support",
    "support.contact_direct": "\n\nYou can also write to @{username}.",
    "ticket.OPEN": "🟡 Open",
    "ticket.IN_PROGRESS": "🔵 In progress",
    "ticket.RESOLVED": "🟢 Resolved",
    "ticket.CLOSED": "⚪ Closed",
    # --- about / language ---------------------------------------------------------------
    "about.text": (
        "👑 <b>PREMORA</b>\n"
        "<i>Premium Experience, Without Limits.</i>\n"
        "{divider}\n"
        "PREMORA is a marketplace for premium Telegram services:\n"
        "💎 Telegram Premium\n⭐ Telegram Stars\n🎁 Telegram Gifts\n🛍 More digital products soon\n\n"
        "🔒 <b>Secure</b> — payments go through the official Telegram Stars system.\n"
        "⚡ <b>Fast</b> — many products are delivered automatically.\n"
        "🎧 <b>Supported</b> — real people answer every request.\n\n"
        "📜 Commands: /start · /support · /paysupport · /language"
    ),
    "language.choose": "🌐 Choose your language:",
    "language.changed": "✅ Language set to English.",
    # --- system / errors -------------------------------------------------------------------
    "system.blocked": "⛔ Your access to PREMORA has been restricted. Contact support if you think this is a mistake.",
    "system.maintenance": "🛠 PREMORA is under short maintenance. Please try again in a few minutes.",
    "system.outdated": "This button is no longer active. Please open the menu again.",
    "system.throttled": "⏳ Too fast — please wait a moment.",
    "system.action_cancelled": "✖️ Cancelled.",
    "system.unknown": "I didn't get that 🤔 Please use the menu buttons below.",
    "error.generic": "⚠️ Something went wrong. Please try again — if it repeats, contact /support.",
    "error.not_found": "🔍 Not found. It may have been removed.",
    "error.product_unavailable": "😔 This product is currently unavailable.",
    "error.out_of_stock": "😔 This package is sold out right now.",
    "error.order_state": "ℹ️ This order can't be changed anymore.",
    "error.order_expired": "⌛ This order has expired. Please create a new one.",
    "error.too_many_orders": "ℹ️ You have too many unpaid orders. Pay or cancel one in 📦 My Orders.",
    "error.insufficient_balance": "👛 Not enough balance ({balance}). Top up your wallet first.",
    "error.discount_invalid": "🎟 This promo code is not valid.",
    "error.discount_expired": "🎟 This promo code has expired.",
    "error.discount_exhausted": "🎟 This promo code has been fully used.",
    "error.discount_used": "🎟 You've already used this promo code.",
    "error.discount_not_applicable": "🎟 This promo code doesn't apply to this product.",
    "error.discount_min_amount": "🎟 This promo code requires an order of at least {amount}.",
    "error.payment_verification": "⚠️ We couldn't verify this payment. Please contact /paysupport.",
    "error.payment_unknown": "This invoice is not valid anymore. Please create a new order.",
    "error.payment_not_pending": "This invoice was already paid or cancelled.",
    "error.payment_mismatch": "The invoice amount has changed. Please open the order again.",
    "error.refund_failed": "Refund failed. Please try again later.",
    "error.refund_not_allowed": "This payment can't be refunded.",
    "error.validation": "⚠️ Please check the value and try again.",
    "error.bad_username": "⚠️ Please send a valid Telegram username, e.g. @premora_user",
    "error.bad_amount": "⚠️ Invalid amount.",
    "error.sales_disabled": "🛠 Sales are temporarily paused. Please try again later.",
    "error.text_too_long": "⚠️ The message is too long (max {limit} characters).",
    # --- admin error keys (admin UI is English) ----------------------------------------------
    "admin.error.bad_code": "Code must be 1–24 chars: lowercase letters, digits or '-'.",
    "admin.error.code_exists": "This code already exists.",
    "admin.error.name_length": "Name length is invalid.",
    "admin.error.bad_number": "Please send a valid positive number.",
    "admin.error.bad_price": "Price must be a whole number of Stars between 1 and 1,000,000.",
    "admin.error.premium_months": "Premium packages must be 3, 6 or 12 months.",
    "admin.error.gift_id": "A Telegram gift_id is required.",
    "admin.error.variant_exists": "A package with this name already exists.",
    "admin.error.discount_code": "Promo code: 3–32 letters/digits.",
    "admin.error.discount_value": "Percent must be 1–90, fixed amount must be positive.",
    "admin.error.bad_url": "URL must start with https:// (max 512 chars).",
    "admin.error.ad_text": "Ad text must be 1–1024 characters.",
    "topup.credited": "✅ <b>{amount}</b> added to your wallet.\n👛 New balance: <b>{balance}</b>",
    "topup.rejected": "❌ Your top-up <code>{topup_id}</code> ({amount}) was not confirmed.\nReason: {reason}\n\nIf you did send the money, contact /support with your receipt.",
    "error.topup_amount": "Amount must be between {min} and {max}.",
    "error.topup_method": "This payment method is not available right now.",
    "error.topup_state": "This top-up can no longer be changed.",
    "error.receipt_failed": "We could not deliver your receipt to our team. Please try again.",
    "error.receipt_duplicate": "This receipt was already sent for another top-up. Send the receipt of this payment.",
    "error.topup_busy": "Too many top-ups of this amount are open right now. Try a slightly different amount.",
    "error.receipt_too_large": "The file is too large (max 10 MB).",
    "error.receipt_not_image": "Please upload a photo or screenshot of the receipt (JPG, PNG or WEBP).",
    "start.open_shop": "🛍 Open the shop",
    "btn.help": "💬 Help",
    "btn.open_order": "📦 View order",
    "product.premium_description": "Official Telegram Premium subscription, gifted straight to the account by the bot.",
    "product.stars_description": "Stars are sent to the account by our team, usually within minutes.",
    "product.gifts_description": "An official Telegram gift, sent straight to the profile by the bot.",
}
