# 🤖 Telegram AI Shaxsiy Yordamchi

Sizning kuchli shaxsiy Telegram botingiz! Gemini AI bilan ishlaydi.

## ✨ Imkoniyatlar

| Funksiya | Tavsif |
|----------|--------|
| 📅 Kunlik reja | Vazifalarni tuzish, kuzatish, kanalga yuborish |
| 💰 Qarz tracker | Bergan/olgan qarzlarni saqlash va tahlil |
| 💸 Xarajat hisobi | Oylik xarajat va daromadlarni kuzatish |
| ⏰ Eslatmalar | Avtomatik eslatma yuborish |
| 🌅 Ertalabki brief | Har kuni soat 7:00 da avtomatik xulosa |
| 🌙 Kechki hisobot | Har kuni soat 21:00 da yakuniy hisobot |
| 🎤 Audio | Ovozli xabarlarni tushunish |
| 📊 Statistika | Moliyaviy hisobotlar |

---

## 🚀 O'rnatish

### 1-qadam: Telegram Bot yaratish

1. Telegramda [@BotFather](https://t.me/BotFather) ga yozing
2. `/newbot` buyrug'ini yuboring
3. Bot nomini kiriting (masalan: `Shaxsiy Yordamchim`)
4. Username kiriting (masalan: `mening_botim_bot`)
5. Bergan **TOKEN** ni saqlang

### 2-qadam: Kanallar yaratish

**Reja kanali:**
1. Yangi kanal yarating → "Mening Rejalarim" (private)
2. Botni admin qiling (xabar yuborish huquqi bilan)
3. Kanal ID ni oling:
   - Kanalga biror xabar yuboring
   - `https://api.telegram.org/bot<TOKEN>/getUpdates` da ID ni toping
   - ID manfiy raqam bo'ladi: `-1001234567890`

**Qarz kanali:**
- Xuddi shunday, "Mening Qarzlarim" nomli kanal yarating

### 3-qadam: Gemini API olish

1. [Google AI Studio](https://aistudio.google.com/) ga kiring
2. "Get API key" tugmasini bosing
3. **Bepul** API key oling (kuniga 1500 so'rov)

### 4-qadam: O'z User ID ni aniqlash

1. [@userinfobot](https://t.me/userinfobot) ga `/start` yuboring
2. Bergan raqamni (masalan: `123456789`) saqlang

### 5-qadam: Loyihani sozlash

```bash
# Reponi klonlash
git clone https://github.com/SIZNING_USERNAME/telegram-ai-bot.git
cd telegram-ai-bot

# Virtual muhit (ixtiyoriy)
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# Kutubxonalarni o'rnatish
pip install -r requirements.txt

# .env faylini sozlash
cp .env.example .env
nano .env  # Yoki istalgan editor
```

### 6-qadam: .env faylini to'ldirish

```env
TELEGRAM_BOT_TOKEN=1234567890:AAH...
ADMIN_USER_ID=123456789
PLAN_CHANNEL_ID=-1001234567890
DEBT_CHANNEL_ID=-1001234567891
GEMINI_API_KEY=AIzaSy...
TIMEZONE=Asia/Tashkent
MORNING_BRIEF_HOUR=7
EVENING_REPORT_HOUR=21
```

### 7-qadam: Mahalliy ishga tushirish

```bash
python main.py
```

---

## ☁️ Railway Deploy

### Avtomatik usul (tavsiya etiladi)

1. [Railway.app](https://railway.app) ga kiring
2. "New Project" → "Deploy from GitHub repo"
3. Reponi tanlang
4. **Variables** bo'limiga o'ting va barcha `.env` qiymatlarini qo'shing:
   - `TELEGRAM_BOT_TOKEN`
   - `ADMIN_USER_ID`
   - `PLAN_CHANNEL_ID`
   - `DEBT_CHANNEL_ID`
   - `GEMINI_API_KEY`
   - `TIMEZONE`
5. Deploy tugmasini bosing ✅

### Muhim: Railway sozlamalari

- **Start Command:** `python main.py`
- **Builder:** Nixpacks (avtomatik)
- **Volume:** `/app` ga volume qo'shing (database uchun)

---

## 📱 Foydalanish

### Qarz qo'shish
```
Sardorga 500 ming so'm berdim
Temurdan 1.5 mln oldim, 15-fevralgacha qaytaradi
Akbar 200k berdi
```

### Reja tuzish
```
Bugun: bank, bozor, sport, hisobot yozish
Ertalab 9 da uchrashuv, tushdan keyin do'xtorga
```

### Xarajat/Daromad
```
Taksi 15 ming tushdi
Kino uchun 80k sarfladim
Bugun oylik 3.5 mln oldim
```

### Eslatma
```
Ertaga soat 10 da shifokorga borish
5-yanvarda qarz to'lash muddati
```

### Buyruqlar
```
/start  - Bosh menyu
/plan   - Bugungi reja
/debts  - Qarzlar ro'yxati
/stats  - Oylik statistika
/brief  - Ertalabki xulosa
/help   - Yordam
```

---

## 🏗️ Loyiha Tuzilmasi

```
telegram-ai-bot/
├── main.py                 # Asosiy fayl
├── requirements.txt        # Kutubxonalar
├── .env.example           # Muhit o'zgaruvchilari namunasi
├── railway.toml           # Railway sozlamalari
├── Procfile               # Process sozlamalari
├── database/
│   ├── __init__.py
│   └── db.py              # SQLite database
├── services/
│   ├── __init__.py
│   └── ai_service.py      # Gemini AI integratsiya
├── handlers/
│   ├── __init__.py
│   ├── command_handler.py # /start, /help va boshqalar
│   ├── message_handler.py # Matn xabarlar
│   └── voice_handler.py   # Audio xabarlar
├── scheduler/
│   ├── __init__.py
│   └── tasks.py           # Avtomatik vazifalar
└── utils/
    ├── __init__.py
    └── formatters.py      # Formatlash yordamchilari
```

---

## 🆓 Bepul Limitlar

| Xizmat | Bepul | Yetarlimi? |
|--------|-------|-----------|
| Telegram Bot API | Cheksiz | ✅ |
| Gemini 2.0 Flash | 1500 req/kun | ✅ Juda yetarli |
| Railway | 5$/oy kredit | ✅ Kichik bot uchun |
| SQLite | Cheksiz | ✅ |

---

## 🐛 Muammolar

**Bot javob bermayapti:**
- Token to'g'riligini tekshiring
- `ADMIN_USER_ID` o'zingizniki ekanini tekshiring

**Kanalga yubormiyor:**
- Bot kanal adminmi tekshiring
- Kanal ID `-100` bilan boshlanishi kerak

**Gemini xatolik:**
- API key to'g'riligini tekshiring
- Bepul limit tugagandir, ertasiga yangilanadi

---

## 📞 Yordam

Muammo bo'lsa, GitHub Issues bo'limida yozing.
