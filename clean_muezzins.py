import json

with open("muezzins.json", "r", encoding="utf-8") as f:
    data = json.load(f)

cleaned = []
seen_keys = set()

for m in data:
    name = m["name"].strip()
    is_fajr = bool(m.get("isFajr", False))

    # تمييز أذان الفجر في الاسم
    display_name = f"{name} (أذان الفجر)" if is_fajr and "فجر" not in name else name

    # منع تكرار نفس الاسم نهائياً
    key = display_name.lower()
    if key in seen_keys:
        continue
    seen_keys.add(key)

    m["name"] = display_name
    cleaned.append(m)

with open("muezzins.json", "w", encoding="utf-8") as f:
    json.dump(cleaned, f, ensure_ascii=False, indent=2)

print(f"العدد قبل التنظيف: {len(data)}")
print(f"العدد بعد حذف التكرار: {len(cleaned)}")
