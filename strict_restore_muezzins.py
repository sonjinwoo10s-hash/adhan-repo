import json
import re
import shutil
from datetime import datetime
from pathlib import Path

REPO = Path.home() / "adhan-repo"
CURRENT = REPO / "muezzins.json"
PREFERRED_BACKUP = REPO / "backups" / "muezzins_20261129_132504.json"

FORBIDDEN_TERMS = [
    "إذاعة القرآن", "اذاعة القران", "إذاعة", "اذاعة", "حوار", "حمدان",
    "تلاوة", "تلاوات", "تلاوه", "ترتيل", "مصحف", "ختمة", "سورة", "آية", "ايات",
    "أمسية", "امسية", "ستوديو", "ختام", "مقدمة", "رائعة", "حفلة", "محفل",
    "tlawat", "tilawa", "radio", "interview", "quran", "koran"
]

REQUIRED_ADHAN_TERMS = [
    "أذان", "اذان", "آذان", "الآذان", "الأذان", "مؤذن", "adhan", "azan", "muazzin"
]


def is_strict_adhan(item: dict) -> bool:
    if not isinstance(item, dict):
        return False
    url = str(item.get("url") or item.get("audioUrl") or item.get("src") or "").strip()
    if not url.startswith(("http://", "https://")):
        return False

    blob = " ".join([
        str(item.get("id", "")),
        str(item.get("name", "")),
        str(item.get("muezzin", "")),
        str(item.get("title", "")),
        str(item.get("region", "")),
        url,
    ]).lower()

    if any(term.lower() in blob for term in FORBIDDEN_TERMS):
        return False

    return any(term.lower() in blob for term in REQUIRED_ADHAN_TERMS)


def main():
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    if CURRENT.exists():
        shutil.copy2(CURRENT, REPO / "backups" / f"muezzins_before_strict_{ts}.json")

    candidates = []
    if PREFERRED_BACKUP.exists():
        try:
            bdata = json.loads(PREFERRED_BACKUP.read_text(encoding="utf-8"))
            if isinstance(bdata, list):
                candidates.extend(bdata)
        except Exception:
            pass

    if CURRENT.exists():
        try:
            cdata = json.loads(CURRENT.read_text(encoding="utf-8"))
            if isinstance(cdata, list):
                candidates.extend(cdata)
        except Exception:
            pass

    strict_list = []
    seen_urls = set()

    for raw in candidates:
        if not is_strict_adhan(raw):
            continue
        url = str(raw.get("url") or raw.get("audioUrl") or raw.get("src") or "").strip()
        if url in seen_urls:
            continue
        seen_urls.add(url)

        name = re.sub(r"\s+", " ", str(raw.get("name") or raw.get("muezzin") or raw.get("title") or "")).strip()
        strict_list.append({
            "id": str(raw.get("id") or f"adhan_{len(strict_list)+1}"),
            "name": name,
            "muezzin": str(raw.get("muezzin") or name).strip(),
            "title": str(raw.get("title") or name).strip(),
            "region": str(raw.get("region") or "أخرى").strip(),
            "isFajr": bool(raw.get("isFajr", False)) or any(k in f"{name} {raw.get('title','')}".lower() for k in ["فجر", "الفجر", "fajr"]),
            "source": str(raw.get("source") or "Verified-Adhan").strip(),
            "url": url,
        })

    CURRENT.write_text(json.dumps(strict_list, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"إجمالي العناصر الصارمة للأذان فقط: {len(strict_list)}")
    print("أول 15 عنصر:")
    for x in strict_list[:15]:
        print(f"  - {x['name']} | {x['url']}")
    print("فحص وجود (إذاعة / حوار / حمدان / تلاوة):",
          sum(1 for x in strict_list if any(w in str(x).lower() for w in ["إذاعة", "اذاعة", "حوار", "حمدان", "تلاوة", "ترتيل"])))


if __name__ == "__main__":
    main()
