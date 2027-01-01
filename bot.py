import asyncio
import json
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = int(os.environ["CHANNEL_ID"])
ADMIN_IDS = {int(x) for x in os.environ["ADMIN_IDS"].split(",")}
STICKERS_FILE = "stickers.json"

SHOPS = ["Wildberries", "Озон", "Обычный магазин"]
URGENCY = ["Не срочно", "Желательно поскорее", "Прям нужно"]

dp = Dispatcher()


class Order(StatesGroup):
    shop = State()
    item = State()
    price = State()
    urgency = State()
    comment = State()
    confirm = State()


class Setup(StatesGroup):
    sticker = State()


def load_stickers():
    if os.path.exists(STICKERS_FILE):
        with open(STICKERS_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_stickers(data):
    with open(STICKERS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def button(text, data):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text, callback_data=data)]])


def kb(options, prefix):
    rows = [[InlineKeyboardButton(text=o, callback_data=f"{prefix}:{i}")] for i, o in enumerate(options)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def order_text(d):
    return (f"🛒 Новый заказ\n\nМагазин: {d['shop']}\nТовар: {d['item']}\n"
            f"Цена: {d['price']}\nСрочность: {d['urgency']}\nКомментарий: {d['comment']}")


@dp.message(CommandStart(), F.from_user.id.in_(ADMIN_IDS))
async def start(m: Message, state: FSMContext):
    await state.clear()
    await state.set_state(Order.shop)
    await m.answer("Выбери магазин:", reply_markup=kb(SHOPS, "shop"))


@dp.message(Command("settings"), F.from_user.id.in_(ADMIN_IDS))
async def settings(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Для какого магазина добавить стикер?", reply_markup=kb(SHOPS, "stk"))


@dp.callback_query(F.data.startswith("stk:"), F.from_user.id.in_(ADMIN_IDS))
async def stk_choose(c: CallbackQuery, state: FSMContext):
    shop = SHOPS[int(c.data.split(":")[1])]
    await state.update_data(stk_shop=shop)
    await state.set_state(Setup.sticker)
    await c.message.answer(f"Пришли стикер для: {shop}")
    await c.answer()


@dp.message(Setup.sticker, F.sticker)
async def stk_save(m: Message, state: FSMContext):
    data = await state.get_data()
    stickers = load_stickers()
    stickers[data["stk_shop"]] = m.sticker.file_id
    save_stickers(stickers)
    await state.clear()
    await m.answer("Стикер сохранён.")


@dp.callback_query(Order.shop, F.data.startswith("shop:"))
async def pick_shop(c: CallbackQuery, state: FSMContext):
    await state.update_data(shop=SHOPS[int(c.data.split(":")[1])])
    await state.set_state(Order.item)
    await c.message.answer("Название товара или артикул:")
    await c.answer()


@dp.message(Order.item, F.text)
async def get_item(m: Message, state: FSMContext):
    await state.update_data(item=m.text)
    await state.set_state(Order.price)
    await m.answer("Цена:")


@dp.message(Order.price, F.text)
async def get_price(m: Message, state: FSMContext):
    await state.update_data(price=m.text)
    await state.set_state(Order.urgency)
    await m.answer("Срочность:", reply_markup=kb(URGENCY, "urg"))


@dp.callback_query(Order.urgency, F.data.startswith("urg:"))
async def pick_urgency(c: CallbackQuery, state: FSMContext):
    await state.update_data(urgency=URGENCY[int(c.data.split(":")[1])])
    await state.set_state(Order.comment)
    await c.message.answer("Сообщение к заказу:")
    await c.answer()


@dp.message(Order.comment, F.text)
async def get_comment(m: Message, state: FSMContext):
    await state.update_data(comment=m.text)
    await state.set_state(Order.confirm)
    await m.answer(order_text(await state.get_data()), reply_markup=button("Опубликовать", "pub"))


@dp.callback_query(Order.confirm, F.data == "pub")
async def publish(c: CallbackQuery, state: FSMContext, bot: Bot):
    d = await state.get_data()
    sticker = load_stickers().get(d["shop"])
    if sticker:
        await bot.send_sticker(CHANNEL_ID, sticker)
    await bot.send_message(CHANNEL_ID, order_text(d), reply_markup=button("Начать выполнение", "take"))
    await state.clear()
    await c.message.answer("Опубликовано. Новый заказ: /start")
    await c.answer()


@dp.callback_query(F.data == "take")
async def take(c: CallbackQuery):
    u = c.from_user
    name = f"@{u.username}" if u.username else u.full_name
    await c.message.edit_text(f"{c.message.text}\n\n✅ Выполняет: {name}", reply_markup=None)
    await c.answer("Заказ твой")


async def main():
    await dp.start_polling(Bot(TOKEN))


if __name__ == "__main__":
    asyncio.run(main())
