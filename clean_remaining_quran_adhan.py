import json
import re
from pathlib import Path

FILE_PATH = Path.home() / "adhan-repo" / "muezzins.json"

EXTRA_QURAN_WORDS = [
    "ترتيل", "ستوديو", "ختام", "مقدمة", "رائعة", "حفلة", "محفل",
    "يونس", "الأنبياء", "الانبياء", "التوبة", "التوبه", "الفرقان", "المائدة",
    "المائده", "الأحزاب", "الاحزاب", "القصص", "العنكبوت", "فصلت", "الشورى",
    "الزخرف", "الدخان", "الجاثية", "الجاثيه", "الأحقاف", "الاحقاف", "الفتح",
    "ق", "الذاريات", "الطور", "النجم", "القمر", "الواقعة", "الواقعه",
    "الحديد", "المجادلة", "المجادله", "الحشر", "الممتحنة", "الممتحنه",
    "الصف", "الجمعة", "الجمعه", "المنافقون", "التغابن", "الطلاق", "التحريم",
    "التحرم", "الملك", "القلم", "الحاقة", "الحاقه", "المعارج", "نوح", "الجن",
    "المزمل", "المدثر", "القيامة", "القيامه", "الإنسان", "الانسان", "المرسلات",
    "النبأ", "النازعات", "عبس", "التكوير", "الإنفطار", "الانفطار", "المطففين",
    "الإنشقاق", "الانشقاق", "البروج", "الطارق", "الأعلى", "الاعلى", "الغاشية",
    "الغاشيه", "البلد", "الشمس", "الليل", "الضحى", "الشرح", "التين", "العلق",
    "القدر", "البينة", "البينه", "الزلزلة", "الزلزله", "العاديات", "القارعة",
    "القارعه", "التكاثر", "العصر", "الهمزة", "الهمزه", "الفيل", "قريش",
    "الماعون", "الكوثر", "الكافرون", "النصر", "المسد", "الإخلاص", "الاخلاص",
    "الفلق", "الناس",
]

ADHAN_WORDS = ["أذان", "اذان", "آذان", "adhan", "azan"]


def is_false_adhan(item: dict) -> bool:
    blob = " ".join([
        str(item.get("id", "")),
        str(item.get("name", "")),
        str(item.get("muezzin", "")),
        str(item.get("title", "")),
        str(item.get("url", "")),
    ]).lower()

    has_adhan = any(w in blob for w in ADHAN_WORDS)
    for kw in EXTRA_QURAN_WORDS:
        k = kw.lower()
        if re.search(rf"(?<!\w){re.escape(k)}(?!\w)", blob):
            if not has_adhan:
                return True
    return False


def main():
    data = json.loads(FILE_PATH.read_text(encoding="utf-8"))
    before = len(data)
    cleaned = [x for x in data if not is_false_adhan(x)]
    removed = before - len(cleaned)
    FILE_PATH.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2), encoding="utf-8")

    harak_left = [x for x in cleaned if "عبد الناصر" in str(x)]
    print(f"العدد قبل التنظيف الإضافي: {before}")
    print(f"تم حذف تلاوات/مواد غير أذان إضافية: {removed}")
    print(f"العدد النهائي في muezzins.json: {len(cleaned)}")
    print(f"المتبقي باسم عبد الناصر: {len(harak_left)}")
    for x in harak_left[:15]:
        print(f"  - {x.get('id')} | {x.get('title')} | {x.get('url')}")


if __name__ == "__main__":
    main()
