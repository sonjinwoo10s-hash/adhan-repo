import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO_DIR = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else Path.home() / "adhan-repo"
CATALOG_DIR = REPO_DIR / "reciters-catalog"
REPORT_PATH = CATALOG_DIR / "clean-link-report.json"

MP3QURAN_AR = "https://www.mp3quran.net/api/v3/reciters?language=ar"
MP3QURAN_EN = "https://www.mp3quran.net/api/v3/reciters?language=eng"

SKIP_NAMES = {
    "index.json", "master-index.json", "sync-report.json",
    "fix-404-report.json", "solve-16-report.json", "clean-link-report.json", ".last_snapshot.json"
}

SURAHS = [
    (1, "الفاتحة"), (2, "البقرة"), (3, "آل عمران"), (4, "النساء"), (5, "المائدة"),
    (6, "الأنعام"), (7, "الأعراف"), (8, "الأنفال"), (9, "التوبة"), (10, "يونس"),
    (11, "هود"), (12, "يوسف"), (13, "الرعد"), (14, "إبراهيم"), (15, "الحجر"),
    (16, "النحل"), (17, "الإسراء"), (18, "الكهف"), (19, "مريم"), (20, "طه"),
    (21, "الأنبياء"), (22, "الحج"), (23, "المؤمنون"), (24, "النور"), (25, "الفرقان"),
    (26, "الشعراء"), (27, "النمل"), (28, "القصص"), (29, "العنكبوت"), (30, "الروم"),
    (31, "لقمان"), (32, "السجدة"), (33, "الأحزاب"), (34, "سبأ"), (35, "فاطر"),
    (36, "يس"), (37, "الصافات"), (38, "ص"), (39, "الزمر"), (40, "غافر"),
    (41, "فصلت"), (42, "الشورى"), (43, "الزخرف"), (44, "الدخان"), (45, "الجاثية"),
    (46, "الأحقاف"), (47, "محمد"), (48, "الفتح"), (49, "الحجرات"), (50, "ق"),
    (51, "الذاريات"), (52, "الطور"), (53, "النجم"), (54, "القمر"), (55, "الرحمن"),
    (56, "الواقعة"), (57, "الحديد"), (58, "المجادلة"), (59, "الحشر"), (60, "الممتحنة"),
    (61, "الصف"), (62, "الجمعة"), (63, "المنافقون"), (64, "التغابن"), (65, "الطلاق"),
    (66, "التحريم"), (67, "الملك"), (68, "القلم"), (69, "الحاقة"), (70, "المعارج"),
    (71, "نوح"), (72, "الجن"), (73, "المزمل"), (74, "المدثر"), (75, "القيامة"),
    (76, "الإنسان"), (77, "المرسلات"), (78, "النبأ"), (79, "النازعات"), (80, "عبس"),
    (81, "التكوير"), (82, "الانفطار"), (83, "المطففين"), (84, "الانشقاق"), (85, "البروج"),
    (86, "الطارق"), (87, "الأعلى"), (88, "الغاشية"), (89, "الفجر"), (90, "البلد"),
    (91, "الشمس"), (92, "الليل"), (93, "الضحى"), (94, "الشرح"), (95, "التين"),
    (96, "العلق"), (97, "القدر"), (98, "البينة"), (99, "الزلزلة"), (100, "العاديات"),
    (101, "القارعة"), (102, "التكاثر"), (103, "العصر"), (104, "الهمزة"), (105, "الفيل"),
    (106, "قريش"), (107, "الماعون"), (108, "الكوثر"), (109, "الكافرون"), (110, "النصر"),
    (111, "المسد"), (112, "الإخلاص"), (113, "الفلق"), (114, "الناس"),
]


def norm(text: str) -> str:
    s = (text or "").strip().lower()
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"[إأآا]", "ا", s)
    s = re.sub(r"ى", "ي", s)
    s = re.sub(r"ة", "ه", s)
    s = re.sub(r"[^\w\u0600-\u06FF\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def fetch_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "DarbAlMuslim-Cleaner/1.36"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def load_mp3quran_servers() -> dict:
    mapping = {}
    for u in (MP3QURAN_AR, MP3QURAN_EN):
        try:
            data = fetch_json(u)
            for r in (data.get("reciters") or []):
                r_norm = norm(r.get("name") or "")
                for m in (r.get("moshaf") or []):
                    srv = (m.get("server") or "").strip().rstrip("/")
                    if r_norm and srv and r_norm not in mapping:
                        mapping[r_norm] = {
                            "server": srv,
                            "surah_list": m.get("surah_list") or "",
                        }
        except Exception:
            pass
    return mapping


def build_tracks(server: str, surah_list_csv: str):
    allowed = set()
    if surah_list_csv:
        for part in str(surah_list_csv).split(","):
            part = part.strip()
            if part.isdigit():
                allowed.add(int(part))
    tracks = []
    for num, name_ar in SURAHS:
        if allowed and num not in allowed:
            continue
        tracks.append({
            "surahNumber": num,
            "surahName": name_ar,
            "audioUrl": f"{server}/{num:03d}.mp3",
            "chorus": False,
        })
    return tracks


def main():
    if not CATALOG_DIR.exists():
        print("CATALOG_DIR missing")
        sys.exit(1)

    mp3_map = load_mp3quran_servers()
    linked = []
    removed_blocked_translations = []

    for path in sorted(CATALOG_DIR.rglob("*.json")):
        if path.name in SKIP_NAMES or path.parent.name == "styles":
            continue
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(entry, dict) or "tracks" not in entry:
            continue

        tracks = entry.get("tracks") or []
        first_url = tracks[0].get("audioUrl", "") if tracks else ""
        is_403_host = "cdn.islamic.network/quran/audio-surah/" in first_url or entry.get("streamBlockedByHost")

        if not is_403_host:
            continue

        r_norm = norm(entry.get("reciterName") or "")
        matched = None
        if r_norm in mp3_map:
            matched = mp3_map[r_norm]
        else:
            for k, v in mp3_map.items():
                if len(r_norm) >= 6 and (r_norm in k or k in r_norm):
                    matched = v
                    break

        if matched:
            new_tracks = build_tracks(matched["server"], matched["surah_list"])
            if new_tracks:
                entry["tracks"] = new_tracks
                entry["tracksCount"] = len(new_tracks)
                entry["source"] = "mp3quran_verified"
                entry["urlStatus"] = "linked_mp3quran"
                entry.pop("streamBlockedByHost", None)
                entry.pop("isAudioTranslation", None)
                path.write_text(json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8")
                linked.append({
                    "reciterName": entry.get("reciterName"),
                    "server": matched["server"],
                    "tracksCount": len(new_tracks),
                })
                continue

        # لو لم يكن قارئاً موجوداً بسيرفر مباشر (مثل ترجمة صوتية/رابط محجوب 403): نحذف الملف المكسور عشان المشغل ما يعلقش
        removed_blocked_translations.append({
            "reciterName": entry.get("reciterName"),
            "file": str(path.relative_to(CATALOG_DIR)),
            "oldUrl": first_url,
        })
        path.unlink(missing_ok=True)

    # تحديث master-index.json بناءً على ملفات القراء المتبقية فعلياً
    remaining = []
    by_riwayah = {}
    by_style = {}
    for path in sorted(CATALOG_DIR.rglob("*.json")):
        if path.name in SKIP_NAMES or path.parent.name == "styles":
            continue
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(entry, dict) and "reciterName" in entry and "tracks" in entry:
            meta = {k: v for k, v in entry.items() if k != "tracks"}
            remaining.append(meta)
            by_riwayah.setdefault(entry.get("riwayah", "حفص عن عاصم"), []).append(meta)
            by_style.setdefault(entry.get("style", "مرتل"), []).append(meta)

    master = {
        "app": "Darb Al Muslim",
        "version": "1.36",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "totalEntries": len(remaining),
        "riwayat": {k: len(v) for k, v in by_riwayah.items()},
        "styles": {k: len(v) for k, v in by_style.items()},
        "reciters": remaining,
    }
    (CATALOG_DIR / "master-index.json").write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding="utf-8")

    report = {
        "cleanedAt": datetime.now(timezone.utc).isoformat(),
        "linkedFromMp3QuranCount": len(linked),
        "removedBlockedOrTranslationCount": len(removed_blocked_translations),
        "finalTotalEntries": len(remaining),
        "linked": linked,
        "removed": removed_blocked_translations,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n================ تقرير تنظيف وربط القراء ================")
    print(f"تم ربطهم بسيرفرات MP3Quran مباشرة : {len(linked)}")
    print(f"تم حذفهم لعدم توفر رابط شغال (403/ترجمة): {len(removed_blocked_translations)}")
    print(f"إجمالي القراء النهائي في الفهرس : {len(remaining)}")
    if linked:
        print("\n--- القراء اللي اتربطوا مباشرة ---")
        for x in linked:
            print(f"  [LINKED] {x['reciterName']} -> {x['server']} ({x['tracksCount']} سورة)")
    print("=========================================================\n")


if __name__ == "__main__":
    main()
