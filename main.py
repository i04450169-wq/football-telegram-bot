import telebot
import requests
from apscheduler.schedulers.background import BackgroundScheduler
import time

# تم وضع التوكن الخاص بك هنا بنجاح
BOT_TOKEN = "8824427760:AAEo1XavbG0b1DYJIXBXSICsAh5v9Qr2DdE"

# تم وضع مفتاح الـ API الخاص بك هنا بنجاح
FOOTBALL_API_KEY = "b89ac5508d844e9f8c4dbff01dd9f01e"

bot = telebot.TeleBot(BOT_TOKEN)

# قائمة لحفظ معرفات الشات (IDs) للمشتركين عشان البوت يبعتلهم لوحده
subscribers = set()

# ذاكرة مؤقتة لحفظ حالة المباريات لمعرفة الأهداف الجديدة
matches_cache = {}

# دالة جلب وترتيب مباريات اليوم (عند الطلب بأمر /today)
def get_today_matches():
    url = "https://api.football-data.org/v4/matches" 
    headers = {"X-Auth-Token": FOOTBALL_API_KEY}
    try:
        response = requests.get(url, headers=headers).json()
        matches = response.get('matches', [])
        if not matches:
            return "📅 لا توجد مباريات مجدولة لليوم."
            
        matches_text = "⚽️ **جدول مباريات اليوم والنتائج الحية:**\n\n"
        for match in matches:
            home_team = match['homeTeam']['name']
            away_team = match['awayTeam']['name']
            status = match['status']
            home_score = match.get('score', {}).get('fullTime', {}).get('home', 0)
            away_score = match.get('score', {}).get('fullTime', {}).get('away', 0)
            
            if status in ["LIVE", "IN_PLAY", "PAUSED"]:
                matches_text += f"🔴 **{home_team}** {home_score} - {away_score} **{away_team}** *(مباشر الآن)*\n"
            elif status == "FINISHED":
                matches_text += f"🏁 **{home_team}** {home_score} - {away_score} **{away_team}** *(انتهت)*\n"
            else:
                matches_text += f"🔹 **{home_team}** ضد **{away_team}** *(لم تبدأ بعد)*\n"
        return matches_text
    except:
        return "❌ عذراً، حدث خطأ أثناء جلب بيانات المباريات."

# عند كتابة /start، يتم إضافة المستخدم لقائمة الإشعارات التلقائية
@bot.message_handler(commands=['start'])
def send_welcome(message):
    chat_id = message.chat.id
    subscribers.add(chat_id)  # حفظ المستخدم في القائمة
    
    welcome_text = (
        "مرحباً بك في بوت كرة القدم! ⚽️\n\n"
        "تم تفعيل الإشعارات التلقائية لك بنجاح! 🔔\n"
        "البوت سيبعتلك رسالة لوحده فوراً عند:\n"
        "◀️ بداية أي مباراة.\n"
        "⚽️ تسجيل أي هدف (جون).\n"
        "🏁 نهاية المباراة.\n\n"
        "لمعرفة جدول اليوم في أي وقت، اضغط على /today."
    )
    bot.send_message(chat_id, welcome_text, parse_mode="Markdown")

# الاستجابة لأمر /today
@bot.message_handler(commands=['today'])
def send_today_matches(message):
    chat_id = message.chat.id
    waiting_msg = bot.send_message(chat_id, "⏳ جاري جلب المباريات الحالية...")
    text = get_today_matches()
    bot.edit_message_text(text, chat_id, waiting_msg.message_id, parse_mode="Markdown")

# دالة الفحص التلقائي وإرسال الإشعارات لوحده
def check_live_updates():
    if not subscribers:  # لو مفيش مشتركين لسه، مش هنعمل فحص
        return
        
    url = "https://api.football-data.org/v4/matches" 
    headers = {"X-Auth-Token": FOOTBALL_API_KEY}
    
    try:
        response = requests.get(url, headers=headers).json()
        matches = response.get('matches', [])
        
        for match in matches:
            match_id = match['id']
            home_team = match['homeTeam']['name']
            away_team = match['awayTeam']['name']
            status = match['status']
            home_score = match.get('score', {}).get('fullTime', {}).get('home', 0)
            away_score = match.get('score', {}).get('fullTime', {}).get('away', 0)
            
            # أول مرة يشوف الماتش، بيحفظ النتيجة الحالية في الذاكرة بس
            if match_id not in matches_cache:
                matches_cache[match_id] = {'status': status, 'home_score': home_score, 'away_score': away_score}
                continue
                
            old_data = matches_cache[match_id]
            notification_text = ""
            
            # 1. إشعار تلقائي: بداية المباراة
            if old_data['status'] not in ["LIVE", "IN_PLAY"] and status in ["LIVE", "IN_PLAY"]:
                notification_text = f"🟢 **بدأت الآن مباراة:**\n⚽️ {home_team} ضد {away_team}"
                
            # 2. إشعار تلقائي: دخول هدف (جون)
            elif (home_score > old_data['home_score']) or (away_score > old_data['away_score']):
                notification_text = f"⚽️ **قووووووول! هدف جديد سجّل الآن:**\n🔥 {home_team}  {home_score} - {away_score}  {away_team}"
                
            # 3. إشعار تلقائي: نهاية المباراة
            elif old_data['status'] != "FINISHED" and status == "FINISHED":
                notification_text = f"🏁 **صافرة النهاية! انتهت المباراة:**\n🏆 {home_team} {home_score} - {away_score} {away_team}"
                
            # لو في إشعار جاهز، ابعته لكل المشتركين لوحدهم
            if notification_text:
                for chat_id in subscribers:
                    try:
                        bot.send_message(chat_id, notification_text, parse_mode="Markdown")
                    except Exception as e:
                        print(f"لم نتمكن من الإرسال لـ {chat_id}: {e}")
                        
            # تحديث الذاكرة بالبيانات الجديدة
            matches_cache[match_id] = {'status': status, 'home_score': home_score, 'away_score': away_score}
            
    except Exception as e:
        print(f"Error in background live check: {e}")

# تشغيل الفحص التلقائي في الخلفية كل 60 ثانية
scheduler = BackgroundScheduler()
scheduler.add_job(check_live_updates, 'interval', minutes=1)
scheduler.start()

if __name__ == "__main__":
    print("البوت يعمل الآن بنجاح ومستعد لإرسال الإشعارات تلقائياً...")
    bot.infinity_polling()