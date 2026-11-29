import re
import json
import requests

URL = "https://ar.assabile.com/adhan-call-prayer"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
    "Referer": "https://ar.assabile.com/"
}

def classify_region(name, url):
    text = f"{name} {url}".lower()
    if any(k in text for k in ["فجر", "fajr", "الصلاة خير من النوم"]):
        return "أذان الفجر", True
    if any(k in text for k in ["مكة", "المدينة", "الحرم", "المسجد الحرام", "النبوي", "ملا", "بخاري", "حضراوي", "السريحي", "فيدة", "نعمان", "معروف", "قطان", "الشايع", "makkah", "madina"]):
        return "الحرمين الشريفين", False
    if any(k in text for k in ["مصر", "القاهرة", "رفعت", "عبد الباسط", "المنشاوي", "الحصري", "النقشبندي", "طوبار", "الفشني", "البنا", "مصطفى إسماعيل", "إسلام صبحي", "عمران", "الطبلاوي", "شعيشع", "egypt"]):
        return "مصر", False
    if any(k in text for k in ["العفاسي", "القطامي", "الدوسري", "الكويت", "السعودية", "الإمارات", "قطر", "البحرين", "عمان", "دغريري", "الزهراني", "الكندري", "الغامدي", "العجمي", "المعيقلي", "الشريم", "السديس", "الجبير", "الخليج"]):
        return "الخليج", False
    if any(k in text for k in ["الأقصى", "القدس", "فلسطين", "سوريا", "دمشق", "حلب", "الأردن", "لبنان", "الشام", "قزاز", "aqsa", "quds"]):
        return "الشام والأقصى", False
    return "تركيا والعالم الإسلامي", False

def decode_text(s):
    if "\\u" in s:
        try:
            s = s.encode("utf-8").decode("unicode_escape")
        except Exception:
            pass
    return re.sub(r"\s+", " ", s).strip(" -|•:\"'")

print("جاري سحب البيانات من أكواد الصفحة...")
resp = requests.get(URL, headers=HEADERS, timeout=20)
html = resp.text

muezzins = []
seen_urls = set()

# البحث عن كل كائن {...} يحتوي على رابط mp3 داخل الجافاسكريبت
objects = re.findall(r'\{[^{}]*?\.mp3[^{}]*?\}', html, re.IGNORECASE | re.DOTALL)

for obj in objects:
    url_match = re.search(r'(https?:\\?/\\?/[^\s"\'<>]+\.mp3)', obj, re.IGNORECASE)
    if not url_match:
        continue
    mp3_url = url_match.group(1).replace("\\/", "/")
    if mp3_url in seen_urls:
        continue
    seen_urls.add(mp3_url)

    # استخراج الاسم من مفاتيح الكائن (title / name / label / author / reciter)
    name = ""
    for key in ["title", "name", "reciter", "muezzin", "author", "artist", "label", "text", "description"]:
        m = re.search(rf'["\']?{key}["\']?\s*:\s*["\']([^"\']+)["\']', obj, re.IGNORECASE)
        if m:
            candidate = decode_text(m.group(1))
            if candidate and ".mp3" not in candidate.lower() and len(candidate) >= 3:
                name = candidate
                break

    if not name:
        # لو الاسم مش في المفاتيح، نأخذ أول نص عربي داخل نفس الكائن
        decoded_obj = decode_text(obj)
        ar = re.findall(r'[\u0600-\u06FF][\u0600-\u06FF\s\-]{3,50}', decoded_obj)
        if ar:
            name = ar[0].strip()

    if not name:
        name = mp3_url.split("/")[-1].replace(".mp3", "").replace("-", " ").replace("_", " ")

    region, is_fajr = classify_region(name, mp3_url)
    muezzins.append({
        "id": f"assabile_{len(muezzins) + 1}",
        "name": name[:65],
        "region": region,
        "isFajr": is_fajr,
        "url": mp3_url
    })

print(f"تم استخراج وتصنيف {len(muezzins)} مؤذن!")
if len(muezzins) > 0:
    with open("muezzins.json", "w", encoding="utf-8") as f:
        json.dump(muezzins, f, ensure_ascii=False, indent=2)
    print("\nعينة من أول 5 مؤذنين:")
    for m in muezzins[:5]:
        print(f"- {m['name']}  [{m['region']}]")
else:
    # طباعة عينة صغيرة حول أول رابط mp3 لنعرف شكل الكود بالضبط
    idx = html.lower().find(".mp3")
    if idx != -1:
        print("\nعينة من الكود حول أول رابط:")
        print(html[max(0, idx-200):idx+150])
