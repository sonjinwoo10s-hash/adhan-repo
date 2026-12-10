import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

REPO = Path.home() / "adhan-repo"
CURRENT_FILE = REPO / "muezzins.json"
BACKUP_FILE = REPO / "backups" / "muezzins_20261129_132504.json"

QURAN_HINTS = [
    "tlawat", "tilawa", "tilawah", "تلاوة", "تلاوات", "تلاوه",
    "أمسية", "امسية", "مصحف", "ختمة", "سورة", "آية", "ايات",
    "طه", "الكوثر", "هود", "المنافقون", "التغابن", "البقرة",
    "آل عمران", "ال عمران", "النساء", "المائدة", "الأنعام", "الانعام",
    "الأعراف", "الاعراف", "يوسف", "إبراهيم", "ابراهيم", "الحجر",
    "النحل", "الإسراء", "الاسراء", "الكهف", "مريم", "الأنبياء",
    "الحج", "المؤمنون", "النور", "الفرقان", "الشعراء", "النمل",
    "القصص", "العنكبوت", "الروم", "لقمان", "السجدة", "الأحزاب",
    "سبأ", "فاطر", "يس", "الصافات", "الزمر", "غافر", "فصلت",
    "الشورى", "الزخرف", "الدخان", "الجاثية", "الأحقاف", "الفتح",
    "الحجرات", "الذاريات", "الطور", "النجم", "القمر", "الرحمن",
    "الواقعة", "الحديد", "المجادلة", "الحشر", "الممتحنة", "الصف",
    "الجمعة", "الطلاق", "التحريم", "الملك", "القلم", "الحاقة",
    "المعارج", "نوح", "الجن", "المزمل", "المدثر", "القيامة",
    "الإنسان", "المرسلات", "النبأ", "النازعات", "عبس", "التكوير",
    "الإنفطار", "المطففين", "الإنشقاق", "البروج", "الطارق", "الأعلى",
    "الغاشية", "الفجر", "البلد", "الشمس", "الليل", "الضحى", "الشرح",
    "التين", "العلق", "القدر", "البينة", "الزلزلة", "العاديات",
    "القارعة", "التكاثر", "العصر", "الهمزة", "الفيل", "قريش",
    "الماعون", "الكوثر", "الكافرون", "النصر", "المسد", "الإخلاص",
    "الفلق", "الناس",
]

ADHAN_HINTS = ["أذان", "اذان", "آذان", "adhan", "azan", "muazzin", "muezzin"]


def looks_like_quran_not_adhan(item: dict) -> bool:
    blob = " ".join([
        str(item.get("id", "")),
        str(item.get("name", "")),
        str(item.get("muezzin", "")),
        str(item.get("title", "")),
        str(item.get("url", "")),
    ]).lower()

    has_adhan = any(h in blob for h in ADHAN_HINTS)
    # لو فيه كلمة قرآنية صريحة أو تلاوة أو أمسية ومفيش كلمة أذان صريحة
    if any(re.search(rf"(?<!\w){re.escape(k.lower())}(?!\w)", blob) for k in QURAN_HINTS):
        if not has_adhan:
            return True
        # حتى لو فيها أذان لكن العنوان فيه سورة أو أمسية أو تلاوة
        if any(w in blob for w in ["تلاوة", "تلاوات", "tlawat", "أمسية", "امسية", "سورة"]):
            return True
    return False


def detect_region(text: str, fallback: str = "أخرى") -> str:
    t = (text or "").lower()
    if any(k in t for k in ["مكة", "الحرم", "المدينة", "النبوي", "النبوى"]):
        return "الحرمين"
    if any(k in t for k in ["مصر", "القاهرة", "القاهره", "الأزهر", "الازهر", "الإسكندرية", "الاسكندرية", "المحلة", "الحسين", "السيدة نفيسة"]):
        return "مصر"
    if any(k in t for k in ["السعودية", "الكويت", "الإمارات", "الامارات", "قطر", "الدوحة", "البحرين", "عمان", "اليمن"]):
        return "الخليج"
    if any(k in t for k in ["سوريا", "دمشق", "فلسطين", "الأقصى", "الاقصى", "القدس", "الأردن", "الاردن", "لبنان"]):
        return "الشام"
    if any(k in t for k in ["المغرب", "الجزائر", "تونس", "ليبيا"]):
        return "المغرب العربي"
    return fallback or "أخرى"


def normalize_entry(raw: dict, default_region: str = "أخرى") -> dict | None:
    url = str(raw.get("url") or raw.get("audioUrl") or raw.get("src") or "").strip()
    if not url or not url.startswith(("http://", "https://")):
        return None
    if looks_like_quran_not_adhan(raw):
        return None

    title = str(raw.get("title") or "").strip()
    name = str(raw.get("name") or "").strip()
    muezzin = str(raw.get("muezzin") or "").strip()

    # لو الاسم المنقول هو عبد الناصر حرك لكن العنوان يوضح اسم مؤذن آخر أو أذان عام
    display_name = name or muezzin or title
    if not display_name:
        return None

    # لو فيه أقواس ترقيم مثل (1) و(2) لشيخ واحد، نبقي الاسم واضحاً دون مسح الأسماء الحقيقية
    clean_name = re.sub(r"\s+", " ", display_name).strip()
    is_fajr = bool(raw.get("isFajr", False)) or any(w in f"{clean_name} {title}".lower() for w in ["فجر", "الفجر", "fajr"])
    region = str(raw.get("region") or "").strip()
    if not region or region == "أذان الفجر":
        region = detect_region(f"{clean_name} {title}", default_region)

    entry_id = str(raw.get("id") or "").strip()
    if not entry_id:
        entry_id = "adhan_" + hashlib.md5(url.encode("utf-8")).hexdigest()[:10]

    return {
        "id": entry_id,
        "name": clean_name,
        "muezzin": muezzin if muezzin and muezzin != "الشيخ عبد الناصر حرك" else clean_name,
        "title": title or clean_name,
        "region": region,
        "isFajr": is_fajr,
        "source": str(raw.get("source") or "Verified-Adhan"),
        "url": url,
    }


def main():
    if not CURRENT_FILE.exists():
        print("ملف muezzins.json غير موجود")
        return

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    bak_target = REPO / "backups" / f"muezzins_before_repair_{ts}.json"
    bak_target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(CURRENT_FILE, bak_target)

    sources = []
    if BACKUP_FILE.exists():
        try:
            bdata = json.loads(BACKUP_FILE.read_text(encoding="utf-8"))
            if isinstance(bdata, list):
                sources.extend(bdata)
        except Exception:
            pass

    try:
        cdata = json.loads(CURRENT_FILE.read_text(encoding="utf-8"))
        if isinstance(cdata, list):
            sources.extend(cdata)
    except Exception:
        pass

    repaired = []
    seen_urls = set()
    skipped_quran = 0

    for raw in sources:
        if not isinstance(raw, dict):
            continue
        url = str(raw.get("url") or raw.get("audioUrl") or raw.get("src") or "").strip()
        if looks_like_quran_not_adhan(raw):
            skipped_quran += 1
            continue
        norm = normalize_entry(raw)
        if not norm:
            continue
        if norm["url"] in seen_urls:
            continue
        seen_urls.add(norm["url"])
        repaired.append(norm)

    CURRENT_FILE.write_text(json.dumps(repaired, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"نسخة احتياطية قبل الإصلاح: {bak_target}")
    print(f"إجمالي العناصر الخام المفحوصة: {len(sources)}")
    print(f"تم استبعاد تلاوات/مواد غير أذان: {skipped_quran}")
    print(f"إجمالي المؤذنين/الأذان النظيف بعد الإصلاح: {len(repaired)}")
    print("أول 10 عناصر بعد الإصلاح:")
    for x in repaired[:10]:
        print(f"  - {x['name']} | {x['region']} | isFajr={x['isFajr']} | {x['url']}")


if __name__ == "__main__":
    main()
