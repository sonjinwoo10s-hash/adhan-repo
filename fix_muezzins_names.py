import html
import json
import re
import requests

URL = "https://ar.assabile.com/adhan-call-prayer"
print("جاري سحب المؤذنين بأسمائهم الحقيقية...")
text = requests.get(URL, timeout=25).text

matches = re.findall(r"data-track='(\{.*?\})'", text)
muezzins = []
seen_urls = set()

for raw in matches:
    try:
        item = json.loads(html.unescape(raw))
    except Exception:
        continue

    url = item.get("src", "").strip()
    if not url or url in seen_urls:
        continue
    seen_urls.add(url)

    title = item.get("title", "").strip()
    subtitle = item.get("subtitle", "").strip()
    name = subtitle if subtitle else re.sub(r'^(الآذان|الأذان|أذان)\s*[-–:]\s*', '', title).strip()

    full_text = f"{title} {subtitle}".lower()
    is_fajr = any(k in full_text for k in ["فجر", "الفجر", "fajr"])

    if any(k in full_text for k in ["مكة", "الحرم", "المدينة", "النبوي", "النبوى"]):
        region = "الحرمين"
    elif any(k in full_text for k in ["مصر", "القاهرة", "القاهره", "الأزهر", "الازهر", "الإسكندرية"]):
        region = "مصر"
    elif any(k in full_text for k in ["السعودية", "الكويت", "الإمارات", "قطر", "البحرين", "عمان", "اليمن"]):
        region = "الخليج"
    elif any(k in full_text for k in ["سوريا", "دمشق", "فلسطين", "الأقصى", "القدس", "الأردن", "لبنان"]):
        region = "الشام"
    elif any(k in full_text for k in ["المغرب", "الجزائر", "تونس", "ليبيا"]):
        region = "المغرب العربي"
    else:
        region = "أخرى"

    muezzins.append({
        "id": item.get("id", f"m_{len(muezzins)+1}"),
        "name": name,
        "region": region,
        "isFajr": is_fajr,
        "url": url
    })

with open("muezzins.json", "w", encoding="utf-8") as f:
    json.dump(muezzins, f, ensure_ascii=False, indent=2)

egypt = [m["name"] for m in muezzins if m["region"] == "مصر"]
print(f"إجمالي المؤذنين: {len(muezzins)}")
print(f"عدد مؤذنين مصر: {len(egypt)}")
for n in egypt[:15]:
    print(f"- {n}")
