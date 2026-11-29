import json
import re

with open("muezzins.json", "r", encoding="utf-8") as f:
    data = json.load(f)

egypt_keywords = [
    "مصر", "القاهرة", "القاهره", "الأزهر", "الازهر", "الإسكندرية", "الاسكندرية",
    "رفعت", "عبد الباسط", "عبدالباسط", "المنشاوي", "الحصري", "النقشبندي",
    "طوبار", "الفشني", "البنا", "مصطفى إسماعيل", "مصطفى اسماعيل", "إسلام صبحي",
    "اسلام صبحي", "عمران", "الطبلاوي", "شعيشع", "الشعشاعي", "غلوش", "البهتيمي",
    "نعينع", "جبريل", "الشحات", "الليثي", "الصياد", "هلال", "السباعي", "الحلفاوي",
    "عوض", "الزامل", "أحمد عامر", "احمد عامر", "ممدوح عامر", "egypt", "cairo", "azhar"
]

for m in data:
    # تنظيف الاسم من كلمة Adhan - أو الأذان المتكررة
    name = re.sub(r'^(Adhan\s*[-–:]\s*|أذان\s*[-–:]\s*)', '', m["name"], flags=re.IGNORECASE).strip()
    m["name"] = name

    text = f"{name} {m['url']}".lower()
    if any(k in text for k in egypt_keywords) and not m.get("isFajr"):
        m["region"] = "مصر"

with open("muezzins.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

egypt_list = [m["name"] for m in data if m["region"] == "مصر"]
print(f"عدد مؤذنين مصر بعد التعديل: {len(egypt_list)}")
for n in egypt_list:
    print(f"- {n}")
