from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class CheckoutStates(StatesGroup):
    promo_code = State()
    recipient = State()


class SupportStates(StatesGroup):
    describe = State()
    reply = State()


class AdminStates(StatesGroup):
    user_search = State()
    order_search = State()
    order_note = State()
    order_fail_reason = State()
    product_name = State()
    product_description = State()
    product_edit_name = State()
    product_edit_description = State()
    product_image = State()
    variant_name = State()
    variant_quantity = State()
    variant_price = State()
    variant_extra = State()
    variant_edit_price = State()
    variant_edit_stock = State()
    ad_name = State()
    ad_text = State()
    ad_photo = State()
    ad_button = State()
    ad_edit_text = State()
    source_code = State()
    source_name = State()
    source_bot = State()
    campaign_code = State()
    discount_code = State()
    discount_value = State()
    discount_max_uses = State()
    ticket_reply = State()
    support_username = State()
    topup_amount = State()
    topup_reason = State()
    card_add = State()
    topup_limits = State()
    banner_photo = State()
    balance_adjust = State()
