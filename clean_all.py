import json
import re

with open("muezzins.json", "r", encoding="utf-8") as f:
    data = json.load(f)

unique = []
seen = set()

for m in data:
    base_name = re.sub(r'\s*\(.*?\)', '', m["name"]).strip()
    key = base_name.lower()

    # حذف المنشاوي
    if "منشاوي" in base_name or "منشاوى" in base_name or "minshawi" in key:
        continue

    # منع أي تكرار نهائياً (تسجيل واحد لكل مؤذن)
    if key in seen:
        continue
    seen.add(key)

    m["name"] = base_name
    unique.append(m)

with open("muezzins.json", "w", encoding="utf-8") as f:
    json.dump(unique, f, ensure_ascii=False, indent=2)

print(f"تم التنظيف بنجاح! العدد النهائي: {len(unique)}")
