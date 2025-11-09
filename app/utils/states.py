from aiogram.dispatcher.filters.state import State, StatesGroup


class AdminStates(StatesGroup):
    waiting_for_new_category_title = State()
    waiting_for_new_category_description = State()
    waiting_for_category_new_title = State()
    waiting_for_category_description_edit = State()
    waiting_for_category_photo = State()

    waiting_for_product_title = State()
    waiting_for_product_description = State()
    waiting_for_product_price = State()
    waiting_for_product_photo = State()

    waiting_for_stock_messages = State()

    waiting_for_balance_target = State()
    waiting_for_balance_amount = State()

    waiting_for_support_reply = State()

    waiting_for_product_edit_choice = State()
    waiting_for_product_new_value = State()


class UserStates(StatesGroup):
    waiting_for_topup_amount = State()
