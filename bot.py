import os
import re
import datetime
import sqlite3
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, CallbackQueryHandler

# ✅ Token ကို Environment Variable ကနေ ယူမယ်
TOKEN = os.environ.get("BOT_TOKEN")
if not TOKEN:
    raise ValueError("BOT_TOKEN environment variable is not set!")

# ✅ သင့်ရဲ့ TG Username
ADMIN_USERNAME = "kyawkyi198"

DB_FILE = "bot_users_v4.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            status TEXT DEFAULT 'pending',
            expiry_time TEXT,
            has_used_free INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

init_db()

def check_user_status(user_id):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT status, expiry_time, has_used_free FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return "not_registered", 0, 0
        
    status, expiry_str, has_used_free = row
    if status == "pending":
        return "pending", 0, has_used_free
        
    if expiry_str:
        expiry_time = datetime.datetime.fromisoformat(expiry_str)
        now = datetime.datetime.now()
        
        if now >= expiry_time:
            conn = sqlite3.connect(DB_FILE)
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET status = 'expired' WHERE user_id = ?", (user_id,))
            conn.commit()
            conn.close()
            return "expired", 0, has_used_free
            
        remaining_hours = (expiry_time - now).total_seconds() / 3600
        return "active", remaining_hours, has_used_free
        
    return status, 0, has_used_free

def round_ks(x):
    return round(x / 50) * 50

def round_baht(b):
    return round(b)

# ======================
# PACK LISTS
# ======================
MLBB_PACKS = {
    "web (Weekly Elite Bundle)": 39.00, "meb (Monthly Epic Bundle)": 196.50,
    "sv": 12.00, "55": 39.00, "165": 116.90, "275": 187.50, "565": 385.00,
    "wp": 76.00, "86": 61.50, "172": 122.00, "257": 177.50, "343": 239.00,
    "429": 299.50, "514": 355.00, "600": 416.50, "706": 480.00, "792": 541.50,
    "878": 602.00, "963": 657.50, "1049": 719.00, "1135": 779.50, "1220": 835.00,
    "1412": 960.00, "1584": 1082.00, "1755": 1199.00, "2195": 1453.00,
    "2901": 1940.00, "3688": 2424.00, "4390": 2906.00, "5532": 3660.00,
    "9288": 6079.00, "11483": 7532.00
}

MCGG_PACKS = {
    "55": 39.00, "165": 116.90, "275": 187.50, "565": 385.00, "wp": 76.00,
    "86": 61.50, "172": 122.00, "257": 177.50, "343": 239.00, "429": 299.50,
    "514": 355.00, "600": 416.50, "706": 480.00, "792": 541.50, "878": 602.00,
    "963": 657.50, "1049": 719.00, "1135": 779.50, "1220": 835.00, "2195": 1453.00,
    "3688": 2424.00, "5532": 3660.00, "9288": 6079.00
}

def generate_dynamic_list(data, coin_rate_1000, baht_rate=None):
    text = ""
    for name, coins in data.items():
        calculated_ks = (coin_rate_1000 / 1000) * coins
        new_ks = round_ks(calculated_ks * 1.0345)
        if baht_rate:
            baht = round_baht((new_ks * baht_rate) / 100000)
            text += f"- {name}: {new_ks:,.0f} Ks | {baht:,} Baht\n"
        else:
            text += f"- {name}: {new_ks:,.0f} Ks\n"
    return text

# ======================
# START COMMAND
# ======================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    username = update.effective_user.username
    
    # Admin auto-activate
    if username and username.lower() == ADMIN_USERNAME.lower():
        expiry = datetime.datetime.now() + datetime.timedelta(days=365)
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO users (user_id, status, expiry_time, has_used_free) VALUES (?, 'active', ?, 1)", (user_id, expiry.isoformat()))
        conn.commit()
        conn.close()

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("INSERT OR IGNORE INTO users (user_id, status) VALUES (?, 'pending')", (user_id,))
    conn.commit()
    conn.close()

    status, hours, has_used_free = check_user_status(user_id)
    
    if status == "active":
        days_left = max(1, round(hours / 24))
        admin_msg = "\n\n⭐ <b>You are Admin!</b>\n• /add [ID] [ရက်] [has_used_free? 0/1]\n• /remove [ID]\n• /users" if username and username.lower() == ADMIN_USERNAME.lower() else ""
        
        await update.message.reply_text(
            f"🤖 <b>Topup Bot အဆင်သင့်ရှိနေပါသည်</b>\n"
            f"⏳ သင့်သက်တမ်းကျန်ရှိရက်: {days_left} ရက်\n\n"
            f"• <code>/mlbb [စျေး] [ဘတ်စျေး]</code>\n"
            f"• <code>/mcgg [စျေး] [ဘတ်စျေး]</code>\n"
            f"• <code>/resell [အမြတ်%] [ဘတ်စျေး]</code>\n"
            f"• <b>/guide</b>{admin_msg}", parse_mode="HTML"
        )
        return

    if has_used_free == 1:
        welcome_text = (
            f"🤖 <b>Welcome to Topup Bot</b>\n"
            f"━━━━━━━━━━━━━━\n"
            f"🆔 <b>Your Telegram ID:</b> <code>{user_id}</code>\n"
            f"📞 <b>Contact Admin:</b> @{ADMIN_USERNAME}\n\n"
            f"❌ သင့်အကောင့်သည် ၁ ရက် Free စမ်းသုံးခွင့် ယူခဲ့ပြီးဖြစ်၍ ထပ်မံရယူ၍မရနိုင်တော့ပါ။\n\n"
            f"💰 <b>ဆက်လက်အသုံးပြုရန် (Free သုံးပြီးသား):</b>\n"
            f"➜ <b>5,000 Ks</b> / <b>40 Baht</b> (၂၇ ရက်)\n"
            f"━━━━━━━━━━━━━━"
        )
        keyboard = [[InlineKeyboardButton("🛒 ဝယ်ယူအသုံးပြုမည်", callback_data="buy_bot_used")]]
    else:
        welcome_text = (
            f"🤖 <b>Welcome to Topup Bot</b>\n"
            f"━━━━━━━━━━━━━━\n"
            f"🆔 <b>Your Telegram ID:</b> <code>{user_id}</code>\n"
            f"📞 <b>Contact Admin:</b> @{ADMIN_USERNAME}\n\n"
            f"💰 <b>Bot အသုံးပြုခွင့်စျေးနှုန်း:</b>\n"
            f"➜ Free မယူဘဲဝယ်ပါက: <b>4,500 Ks</b> / <b>36 Baht</b> (၃၀ ရက်)\n"
            f"➜ Free ယူပြီးမှဝယ်ပါက: <b>5,000 Ks</b> / <b>40 Baht</b> (၂၇ ရက်)\n"
            f"━━━━━━━━━━━━━━\n"
            f"ကျေးဇူးပြု၍ အောက်ပါ Choices များထဲမှ တစ်ခုကို ရွေးချယ်ပေးပါဗျာ -"
        )
        keyboard = [
            [
                InlineKeyboardButton("🛒 ဝယ်ယူအသုံးပြုမည် (၄၅၀၀/၃၆)", callback_data="buy_bot_fresh"),
                InlineKeyboardButton("🎁 ၁ ရက် Free စမ်းသုံးမည်", callback_data="free_bot")
            ]
        ]
        
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(welcome_text, reply_markup=reply_markup, parse_mode="HTML")

# ======================
# BUTTON CHOICES HANDLER
# ======================
async def button_click(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    status, _, has_used_free = check_user_status(user_id)
    
    if status == "active" and query.data == "free_bot":
        await query.edit_message_text("✅ သင်သည် လက်ရှိတွင် အသုံးပြုခွင့် ရရှိထားပြီးသား ဖြစ်ပါသည်ဗျာ။")
        return

    if query.data == "free_bot":
        if has_used_free == 1:
            await query.edit_message_text("❌ သင်သည် ၁ ရက် Free စမ်းသုံးခွင့်အား တစ်ကြိမ် ရယူထားပြီးဖြစ်၍ ထပ်မံရယူခွင့်မရှိပါ။")
            return
            
        expiry = datetime.datetime.now() + datetime.timedelta(days=1)
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET status = 'active', expiry_time = ?, has_used_free = 1 WHERE user_id = ?", (expiry.isoformat(), user_id))
        conn.commit()
        conn.close()
        
        success_text = (
            "🎁 <b>၁ ရက် အခမဲ့ စမ်းသုံးခွင့် ရရှိပါပြီ!</b>\n\n"
            "ယခုမှစ၍ ၂၄ နာရီအတွင်း Bot ကို လွတ်လပ်စွာ အသုံးပြုနိုင်ပါပြီ။\n"
            "စတင်ရန် `/start` ဟု ပြန်ရိုက်ပါဗျာ။\n\n"
            "💡 သတိပြုရန် - Free သုံးပြီးမှ တစ်လစာဝယ်ပါက လျှော့စျေးမရတော့ပါ (၅၀၀၀/၂၇ ရက်)"
        )
        await query.edit_message_text(success_text, parse_mode="HTML")
    
    elif query.data == "buy_bot_fresh":
        buy_text = (
            f"🛒 <b>ဝယ်ယူအသုံးပြုရန် အစီအစဉ် (Free မယူဖူးသူ)</b>\n\n"
            f"💵 ကျသင့်ငွေ: <b>4,500 Ks</b> သို့မဟုတ် <b>36 Baht</b>\n"
            f"⏳ သက်တမ်းရရှိမည့်ရက်: <b>၃၀ ရက် တိတိ</b>\n\n"
            f"⚠️ ငွေလွှဲရန်အတွက် အထက်ပါငွေနှင့် သင့်ရဲ့ ID <code>{user_id}</code> ကို ကူးယူပြီး "
            f"မန်နေဂျာ @{ADMIN_USERNAME} ထံသို့ လှမ်းပို့ပေးပါဗျာ။"
        )
        await query.edit_message_text(buy_text, parse_mode="HTML")
        
    elif query.data == "buy_bot_used":
        buy_text = (
            f"🛒 <b>ဝယ်ယူအသုံးပြုရန် အစီအစဉ် (Free သုံးပြီးသူ)</b>\n\n"
            f"💵 ကျသင့်ငွေ: <b>5,000 Ks</b> သို့မဟုတ် <b>40 Baht</b>\n"
            f"⏳ သက်တမ်းရရှိမည့်ရက်: <b>၂၇ ရက်</b> (၃၀ ရက်မှ ၃ ရက်ဖြတ်)\n\n"
            f"⚠️ ငွေလွှဲရန်အတွက် အထက်ပါငွေနှင့် သင့်ရဲ့ ID <code>{user_id}</code> ကို ကူးယူပြီး "
            f"မန်နေဂျာ @{ADMIN_USERNAME} ထံသို့ လှမ်းပို့ပေးပါဗျာ။"
        )
        await query.edit_message_text(buy_text, parse_mode="HTML")

# ======================
# GUIDE COMMAND 
# ======================
async def guide(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    status, _, _ = check_user_status(user_id)
    
    if status != "active":
        await update.message.reply_text("❌ သင့်မှာ အသုံးပြုခွင့် မရှိသေးပါ။ ရက်တိုးရန် /start ကို နှိပ်ပါ။")
        return

    guide_text = (
        "📖 <b>Business Topup Bot အသုံးပြုနည်းလမ်းညွှန်</b>\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "• <code>/mlbb [စျေး] [ဘတ်စျေး]</code> - MLBB ဈေးနှုန်းဇယား\n"
        "• <code>/mcgg [စျေး] [ဘတ်စျေး]</code> - MCGG ဈေးနှုန်းဇယား\n"
        "• <code>/resell [အမြတ်%] [ဘတ်စျေး]</code> - ပြန်ရောင်းစျေးတွက်\n\n"
        "📌 ဥပမာ:\n"
        "/mlbb 100 36\n"
        "/resell 20 36"
    )
    await update.message.reply_text(guide_text, parse_mode="HTML")

# ======================
# ADMIN COMMANDS
# ======================
async def add_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    username = update.effective_user.username
    if not username or username.lower() != ADMIN_USERNAME.lower():
        await update.message.reply_text("❌ You are not the ADMIN!")
        return

    if len(context.args) < 2:
        await update.message.reply_text("⚠️ /add [ID] [ရက်] [has_used_free? 0/1 optional]")
        return

    try:
        target_id = int(context.args[0])
        days = int(context.args[1])
        has_used_free = int(context.args[2]) if len(context.args) > 2 else 1
    except ValueError:
        await update.message.reply_text("❌ ဂဏန်းမှန်အောင်ထည့်ပါ။")
        return

    expiry = datetime.datetime.now() + datetime.timedelta(days=days)
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("INSERT OR REPLACE INTO users (user_id, status, expiry_time, has_used_free) VALUES (?, 'active', ?, ?)", 
                   (target_id, expiry.isoformat(), has_used_free))
    conn.commit()
    conn.close()

    free_status = "ထပ်မရနိုင်" if has_used_free == 1 else "နောက်မှ Free ထပ်ရနိုင်"
    await update.message.reply_text(f"✅ User ID: `{target_id}` ကို `{days}` ရက် သက်တမ်း တိုးပေးလိုက်ပါပြီ။\n🚫 Free သုံးခွင့်: {free_status}")

async def remove_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    username = update.effective_user.username
    if not username or username.lower() != ADMIN_USERNAME.lower():
        await update.message.reply_text("❌ You are not the ADMIN!")
        return

    if not context.args:
        await update.message.reply_text("⚠️ /remove [ID]")
        return

    try:
        target_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("❌ ID မှာ ဂဏန်းဖြစ်ရပါမည်။")
        return

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET status = 'expired', expiry_time = NULL, has_used_free = 1 WHERE user_id = ?", (target_id,))
    conn.commit()
    conn.close()

    await update.message.reply_text(f"❌ User ID: `{target_id}` ၏ သက်တမ်းကို ဖြတ်တောက်လိုက်ပါပြီ (Free ခလုတ် ပြန်မပေါ်အောင် ပိတ်ပြီးပါပြီ)။")

async def list_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    username = update.effective_user.username
    if not username or username.lower() != ADMIN_USERNAME.lower():
        return
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id, status, has_used_free FROM users")
    rows = cursor.fetchall()
    conn.close()
    msg = "👥 **အသုံးပြုသူများ စာရင်း:**\n"
    for row in rows:
        free_status = "Freeသုံးပြီး" if row[2] == 1 else "Freeမသုံးရသေး"
        msg += f"• ID: `{row[0]}` | Status: `{row[1]}` | {free_status}\n"
    await update.message.reply_text(msg, parse_mode="Markdown")

# ======================
# GAME COMMANDS WITH CHECK
# ======================
async def handle_game_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    status, _, _ = check_user_status(user_id)
    
    if status != "active":
        await update.message.reply_text("❌ သင့်မှာ အသုံးပြုခွင့် မရှိသေးပါ (သို့မဟုတ်) သက်တမ်းကုန်ဆုံးသွားပါပြီ။ /start နှိပ်ပါ။")
        return

    cmd = update.message.text.split()
    cmd_name = cmd[0].lower()
    
    if len(cmd) < 2:
        await update.message.reply_text("❌ Coin စျေးနှုန်း လိုအပ်ပါသည်။ နမူနာ: /mlbb 100 36")
        return
        
    try:
        coin_rate_1000 = float(cmd[1])
        baht_rate = float(cmd[2]) if len(cmd) >= 3 else None
    except ValueError:
        await update.message.reply_text("❌ ဂဏန်းသီးသန့်သာ ရိုက်ထည့်ပေးပါဗျာ။")
        return

    rate_info = f" | Rate: {baht_rate:,.0f}" if baht_rate else ""
    game_title = "MLBB" if "mlbb" in cmd_name else "MCGG"
    
    text = f"🔥 {game_title} PRICE LIST\n(1000 Coin: {coin_rate_1000:,.0f}{rate_info})\n\n"
    text += generate_dynamic_list(MLBB_PACKS if "mlbb" in cmd_name else MCGG_PACKS, coin_rate_1000, baht_rate)
    
    await update.message.reply_text(text)

# ======================
# RESELL COMMAND
# ======================
async def reprice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    status, _, _ = check_user_status(user_id)
    
    if status != "active":
        await update.message.reply_text("❌ သင့်မှာ အသုံးပြုခွင့် မရှိသေးပါ။ /start နှိပ်ပါ။")
        return

    raw_text = update.message.text
    lines = raw_text.split('\n')
    first_line_parts = lines[0].split()
    
    if len(first_line_parts) < 2:
        await update.message.reply_text("⚠️ နမူနာ: /resell 20 36")
        return
        
    try:
        profit_percent = float(first_line_parts[1].replace('%', ''))
        baht_rate = float(first_line_parts[2]) if len(first_line_parts) >= 3 else None
    except ValueError:
        await update.message.reply_text("❌ ဂဏန်းများဖြင့်သာ ရိုက်ပေးပါဗျာ။")
        return

    msg = "\n".join(lines[1:])
    profit_multiplier = 1 + (profit_percent / 100)

    def convert(match):
        old_ks = int(match.group(1).replace(",", ""))
        new_ks = round_ks(old_ks * profit_multiplier)
        if baht_rate:
            baht = round_baht((new_ks * baht_rate) / 100000)
            return f"{new_ks:,.0f} Ks | {baht:,} Baht"
        else:
            return f"{new_ks:,.0f} Ks"

    result = re.sub(r"([\d,]+)\s*(?:Ks|𝙺𝚜)", convert, msg, flags=re.IGNORECASE)
    baht_info = f"💰 ထိုင်း-မြန်မာငွေစျေး: {baht_rate:,.0f}\n" if baht_rate else ""
    header = f"✨ RESELL PRICE LIST\n📈 အမြတ်: {profit_percent}%\n{baht_info}━━━━━━━━━━━━━━\n"
    
    await update.message.reply_text(header + result + "\n\n✅ Done")

# ======================
# RUN BOT
# ======================
if __name__ == "__main__":
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_click))
    app.add_handler(CommandHandler("mlbb", handle_game_command))
    app.add_handler(CommandHandler("mcgg", handle_game_command))
    app.add_handler(CommandHandler("resell", reprice))
    app.add_handler(CommandHandler("guide", guide))
    
    app.add_handler(CommandHandler("add", add_user))
    app.add_handler(CommandHandler("remove", remove_user))
    app.add_handler(CommandHandler("users", list_users))

    print("Business Topup Bot Running with NEW Free System (1 day free, no repeat)...")
    app.run_polling()
