import json
import requests

URL = "https://www.mp3quran.net/api/v3/reciters?language=ar"
print("جاري سحب قائمة القراء من MP3Quran...")
resp = requests.get(URL, timeout=25)
data = resp.json()

reciters = []
for r in data.get("reciters", []):
    name = r.get("name", "").strip()
    for moshaf in r.get("moshaf", []):
        if int(moshaf.get("surah_total", 0)) == 114:
            server = moshaf.get("server", "").strip()
            if not server.endswith("/"):
                server += "/"
            riwaya = moshaf.get("name", "حفص عن عاصم").strip()
            reciters.append({
                "id": f"reciter_{r['id']}_{moshaf['id']}",
                "name": name,
                "riwaya": riwaya,
                "server": server
            })

with open("reciters.json", "w", encoding="utf-8") as f:
    json.dump(reciters, f, ensure_ascii=False, indent=2)

print(f"تم استخراج {len(reciters)} مصحف كامل بنجاح!")
for item in reciters[:5]:
    print(f"- {item['name']} ({item['riwaya']})")
