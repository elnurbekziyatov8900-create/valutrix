from __future__ import annotations

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from app.database.models import Advertisement
from app.handlers.common import show
from app.keyboards.admin import btn, cancel_kb, cb, confirm_kb, home_row, rows
from app.keyboards.callbacks import AdminCB
from app.services.container import Services
from app.states import AdminStates
from app.utils.text import esc, truncate

router = Router(name="admin.ads")


async def _ad_text(services: Services, ad: Advertisement) -> str:
    source = "🌐 all sources"
    if ad.source_id:
        src = await services.referrals.repo.get_source(ad.source_id)
        source = f"🔗 {src.code}" if src else "?"
    return (
        f"📢 <b>{esc(ad.name)}</b> {'🟢' if ad.is_active else '🔴'}\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"Source: {source} · Language: {ad.language or 'any'} · Weight: {ad.weight}\n"
        f"👁 Impressions: <b>{ad.impressions}</b>\n"
        f"🖼 Photo: {esc(ad.photo_url or '—')}\n"
        f"🔘 Button: {esc(ad.button_text)}\n\n"
        f"<b>Text:</b>\n{esc(truncate(ad.text, 900))}"
    )


async def _show_ad(event: CallbackQuery | Message, services: Services, ad_id: int) -> None:
    ad = await services.ads.get(ad_id)
    markup = rows(
        [
            btn("👁 Preview", "ads", "preview", ad.id),
            btn("🔴 Disable" if ad.is_active else "🟢 Enable", "ads", "toggle", ad.id),
        ],
        [btn("✏️ Edit text", "ads", "etext", ad.id), btn("🔘 Edit button", "ads", "ebutton", ad.id)],
        [btn("🗑 Delete", "ads", "delete", ad.id)],
        home_row(cb("ads")),
    )
    await show(event, await _ad_text(services, ad), markup)


@router.callback_query(AdminCB.filter((F.section == "ads") & (F.action == "")))
async def cb_ads(callback: CallbackQuery, state: FSMContext, services: Services) -> None:
    await state.clear()
    ads = await services.ads.list()
    buttons = [
        [
            btn(
                truncate(f"{'🟢' if a.is_active else '🔴'} {a.name} · 👁 {a.impressions}", 60),
                "ads",
                "view",
                a.id,
            )
        ]
        for a in ads
    ]
    buttons.append([btn("➕ New advertisement", "ads", "new"), btn("👁 Default promo", "ads", "preview", 0)])
    text = (
        "📢 <b>Advertisements</b>\n\n"
        "Promos are shown by your partner bots to <i>their own</i> users (welcome/menu), with a tracked "
        "PREMORA deep link. PREMORA never broadcasts or posts to groups by itself."
    )
    await show(callback, text, rows(*buttons, home_row()))


@router.callback_query(AdminCB.filter((F.section == "ads") & (F.action == "view")))
async def cb_view(
    callback: CallbackQuery, callback_data: AdminCB, state: FSMContext, services: Services
) -> None:
    await state.clear()
    await _show_ad(callback, services, callback_data.id)


@router.callback_query(AdminCB.filter((F.section == "ads") & (F.action == "preview")))
async def cb_preview(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    """Send the promo exactly as a partner bot would display it."""
    source = None
    if callback_data.id:
        ad = await services.ads.get(callback_data.id)
        if ad.source_id:
            source = await services.referrals.repo.get_source(ad.source_id)
        promo_text, photo, button_text = ad.text, ad.photo_url, ad.button_text
        link = ad.button_url or (
            services.referrals.deep_link(source.code)
            if source
            else f"https://t.me/{services.ctx.settings.bot_username}"
        )
    else:
        payload = await services.ads.render(None, "en", count_impression=False)
        promo_text, photo, button_text, link = (
            payload.text,
            payload.photo_url,
            payload.button_text,
            payload.button_url,
        )
    markup = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=button_text, url=link)]])
    await callback.answer()
    assert callback.message is not None
    try:
        if photo:
            await callback.message.answer_photo(photo, caption=promo_text, reply_markup=markup)
        else:
            await callback.message.answer(promo_text, reply_markup=markup)
    except TelegramAPIError as exc:
        await callback.message.answer(f"⚠️ Preview failed: {esc(str(exc))}\nCheck the HTML and photo URL.")


@router.callback_query(AdminCB.filter((F.section == "ads") & (F.action == "new")))
async def cb_new(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(AdminStates.ad_name)
    await show(callback, "📢 <b>New advertisement</b>\n\nSend an internal name:", cancel_kb(cb("ads")))


@router.message(AdminStates.ad_name, F.text)
async def ad_name(message: Message, state: FSMContext, services: Services) -> None:
    await state.update_data(name=(message.text or "")[:64])
    sources = await services.referrals.list_sources()
    buttons = [[btn(f"🔗 {s.code} — {s.name}", "ads", "newsrc", s.id)] for s in sources]
    buttons.append([btn("🌐 All sources (default)", "ads", "newsrc", 0)])
    await message.answer("Which source bot is this ad for?", reply_markup=rows(*buttons, home_row(cb("ads"))))


@router.callback_query(AdminCB.filter((F.section == "ads") & (F.action == "newsrc")))
async def ad_source(callback: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    await state.update_data(source_id=callback_data.id or None)
    await state.set_state(AdminStates.ad_text)
    await show(
        callback,
        "✍️ Send the ad text (Telegram HTML allowed: &lt;b&gt;, &lt;i&gt;, &lt;a&gt;). Max 1024 chars.",
        cancel_kb(cb("ads")),
    )


@router.message(AdminStates.ad_text, F.text)
async def ad_text(message: Message, state: FSMContext) -> None:
    await state.update_data(text=message.html_text)
    await state.set_state(AdminStates.ad_photo)
    await message.answer(
        "🖼 Send a public <b>https://</b> photo URL for the ad, or <code>-</code> for text only.\n"
        "<i>(A URL is needed because Telegram file_ids only work inside one bot.)</i>",
        reply_markup=cancel_kb(cb("ads")),
    )


@router.message(AdminStates.ad_photo, F.text)
async def ad_photo(message: Message, state: FSMContext) -> None:
    await state.update_data(photo_url=None if message.text == "-" else message.text)
    await state.set_state(AdminStates.ad_button)
    await message.answer(
        "🔘 Send the button text (or <code>-</code> for “🛍 Open PREMORA”):", reply_markup=cancel_kb(cb("ads"))
    )


@router.message(AdminStates.ad_button, F.text)
async def ad_button(message: Message, state: FSMContext, services: Services) -> None:
    data = await state.get_data()
    assert message.from_user
    if data.get("editing"):
        ad_id = int(data["ad_id"])
        await services.ads.update_button(ad_id, message.text or "", actor_id=message.from_user.id)
        await state.clear()
        await _show_ad(message, services, ad_id)
        return
    ad = await services.ads.create(
        name=str(data.get("name", "Promo")),
        text=str(data.get("text", "")),
        source_id=data.get("source_id"),
        button_text=None if message.text == "-" else message.text,
        photo_url=data.get("photo_url"),
        language=None,
        actor_id=message.from_user.id,
    )
    await state.clear()
    await _show_ad(message, services, ad.id)


@router.callback_query(AdminCB.filter((F.section == "ads") & F.action.in_({"etext", "ebutton"})))
async def cb_edit(callback: CallbackQuery, callback_data: AdminCB, state: FSMContext) -> None:
    await state.set_state(
        AdminStates.ad_edit_text if callback_data.action == "etext" else AdminStates.ad_button
    )
    await state.update_data(ad_id=callback_data.id, editing=True)
    prompt = "✍️ Send the new ad text:" if callback_data.action == "etext" else "🔘 Send the new button text:"
    await show(callback, prompt, cancel_kb(cb("ads", "view", callback_data.id)))


@router.message(AdminStates.ad_edit_text, F.text)
async def ad_edit_text(message: Message, state: FSMContext, services: Services) -> None:
    ad_id = int((await state.get_data())["ad_id"])
    assert message.from_user
    await services.ads.update_text(ad_id, message.html_text, actor_id=message.from_user.id)
    await state.clear()
    await _show_ad(message, services, ad_id)


@router.callback_query(AdminCB.filter((F.section == "ads") & (F.action == "toggle")))
async def cb_toggle(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    await services.ads.toggle(callback_data.id, actor_id=callback.from_user.id)
    await _show_ad(callback, services, callback_data.id)


@router.callback_query(AdminCB.filter((F.section == "ads") & (F.action == "delete")))
async def cb_delete(callback: CallbackQuery, callback_data: AdminCB) -> None:
    await show(
        callback,
        "🗑 Delete this advertisement?",
        confirm_kb(cb("ads", "delete_yes", callback_data.id), cb("ads", "view", callback_data.id)),
    )


@router.callback_query(AdminCB.filter((F.section == "ads") & (F.action == "delete_yes")))
async def cb_delete_yes(callback: CallbackQuery, callback_data: AdminCB, services: Services) -> None:
    await services.ads.delete(callback_data.id, actor_id=callback.from_user.id)
    await show(callback, "🗑 Deleted.", rows(home_row(cb("ads"))))
