import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO_DIR = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else Path.home() / "adhan-repo"
OUT_DIR = REPO_DIR / "reciters-catalog"
STATE_FILE = OUT_DIR / ".last_snapshot.json"
REPORT_FILE = OUT_DIR / "sync-report.json"

SOURCES = [
    {"name": "mp3quran_ar", "url": "https://www.mp3quran.net/api/v3/reciters?language=ar"},
    {"name": "mp3quran_en", "url": "https://www.mp3quran.net/api/v3/reciters?language=eng"},
    {"name": "qurancom_recitations", "url": "https://api.quran.com/api/v4/resources/recitations?language=ar"},
    {"name": "globalquran_reciters", "url": "https://raw.githubusercontent.com/globalquran/ayah/master/reciters.json"},
    {"name": "islamic_network_editions", "url": "https://api.alquran.cloud/v1/edition/format/audio"},
]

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

SEED_RECITERS = [
    {
        "reciterName": "صديق المنشاوي",
        "riwayah": "حفص عن عاصم",
        "style": "مجود",
        "source": "curated_bridge",
        "server": "https://server10.mp3quran.net/minsh/",
        "surah_list": ",".join(str(i) for i in range(1, 115)),
    },
    {
        "reciterName": "صديق المنشاوي",
        "riwayah": "حفص عن عاصم",
        "style": "مرتل",
        "source": "curated_bridge",
        "server": "https://server10.mp3quran.net/minsh/",
        "surah_list": ",".join(str(i) for i in range(1, 115)),
    },
    {
        "reciterName": "محمد صديق المنشاوي",
        "riwayah": "حفص عن عاصم",
        "style": "مجود",
        "source": "curated_bridge",
        "server": "https://server10.mp3quran.net/minsh/",
        "surah_list": ",".join(str(i) for i in range(1, 115)),
    },
    {
        "reciterName": "محمد صديق المنشاوي",
        "riwayah": "حفص عن عاصم",
        "style": "مرتل",
        "source": "curated_bridge",
        "server": "https://server10.mp3quran.net/minsh/",
        "surah_list": ",".join(str(i) for i in range(1, 115)),
    },
]


def slugify_ar(text: str) -> str:
    cleaned = re.sub(r"[^\w\u0600-\u06FF\s-]", "", text.strip())
    cleaned = re.sub(r"\s+", "-", cleaned).strip("-")
    return cleaned or "general"


def normalize_name(name: str) -> str:
    s = name.strip().lower()
    s = re.sub(r"[إأآا]", "ا", s)
    s = re.sub(r"ى", "ي", s)
    s = re.sub(r"ة", "ه", s)
    s = re.sub(r"\s+", " ", s)
    return s


def detect_riwayah(text: str) -> str:
    t = text.lower()
    if "ورش" in t or "warsh" in t:
        return "ورش عن نافع"
    if "قالون" in t or "qaloon" in t or "qalon" in t:
        return "قالون عن نافع"
    if "الدوري" in t or "douri" in t or "duri" in t:
        return "الدوري عن أبي عمرو"
    if "السوسي" in t or "susi" in t or "soussi" in t:
        return "السوسي عن أبي عمرو"
    if "شعبة" in t or "shu'bah" in t or "shubah" in t:
        return "شعبة عن عاصم"
    if "البزي" in t or "bazzi" in t:
        return "البزي عن ابن كثير"
    if "قنبل" in t or "qunbul" in t:
        return "قنبل عن ابن كثير"
    return "حفص عن عاصم"


def detect_style(text: str) -> str:
    t = text.lower()
    if "مجود" in t or "mujawwad" in t or "mojawwad" in t:
        return "مجود"
    if "معلم" in t or "muallim" in t or "teacher" in t:
        return "معلم"
    return "مرتل"


def fetch_json(url: str, timeout: int = 15):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "DarbAlMuslim-Sync/1.36 (Termux)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def build_surah_tracks(server: str, surah_list_csv: str):
    if not server:
        return []
    base = server if server.endswith("/") else server + "/"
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
            "audioUrl": f"{base}{num:03d}.mp3",
            "chorus": False,
        })
    return tracks


def extract_records(source_name: str, payload):
    records = []

    if isinstance(payload, dict) and isinstance(payload.get("reciters"), list):
        for r in payload["reciters"]:
            reciter_name = (r.get("name") or "").strip()
            if not reciter_name:
                continue
            for m in (r.get("moshaf") or []):
                m_name = (m.get("name") or "").strip()
                tracks = build_surah_tracks((m.get("server") or "").strip(), m.get("surah_list") or "")
                if tracks:
                    records.append({
                        "reciterName": reciter_name,
                        "riwayah": detect_riwayah(m_name),
                        "style": detect_style(m_name),
                        "source": source_name,
                        "tracksCount": len(tracks),
                        "tracks": tracks,
                    })

    elif isinstance(payload, dict) and isinstance(payload.get("recitations"), list):
        for item in payload["recitations"]:
            reciter_name = (
                item.get("reciter_name")
                or (item.get("translated_name") or {}).get("name")
                or ""
            ).strip()
            rel_path = str(item.get("relative_path") or "").strip("/")
            if reciter_name and rel_path:
                style_raw = str(item.get("style") or "")
                tracks = [
                    {
                        "surahNumber": num,
                        "surahName": name_ar,
                        "audioUrl": f"https://verses.quran.com/{rel_path}/{num:03d}.mp3",
                        "chorus": False,
                    }
                    for num, name_ar in SURAHS
                ]
                records.append({
                    "reciterName": reciter_name,
                    "riwayah": detect_riwayah(style_raw),
                    "style": detect_style(style_raw),
                    "source": source_name,
                    "tracksCount": len(tracks),
                    "tracks": tracks,
                })

    elif isinstance(payload, dict) and isinstance(payload.get("data"), list):
        for item in payload["data"]:
            if not isinstance(item, dict):
                continue
            reciter_name = (item.get("name") or item.get("englishName") or "").strip()
            ident = str(item.get("identifier") or "").strip()
            if reciter_name and ident:
                meta_text = f"{item.get('name', '')} {item.get('englishName', '')}"
                tracks = [
                    {
                        "surahNumber": num,
                        "surahName": name_ar,
                        "audioUrl": f"https://cdn.islamic.network/quran/audio-surah/128/{ident}/{num}.mp3",
                        "chorus": False,
                    }
                    for num, name_ar in SURAHS
                ]
                records.append({
                    "reciterName": reciter_name,
                    "riwayah": detect_riwayah(meta_text),
                    "style": detect_style(meta_text),
                    "source": source_name,
                    "tracksCount": len(tracks),
                    "tracks": tracks,
                })

    elif isinstance(payload, dict):
        for key, val in payload.items():
            if not isinstance(val, dict):
                continue
            reciter_name = str(val.get("name") or key or "").strip()
            subfolder = str(val.get("subfolder") or "").strip("/")
            if reciter_name and subfolder:
                tracks = [
                    {
                        "surahNumber": num,
                        "surahName": name_ar,
                        "audioUrl": f"https://everyayah.com/data/{subfolder}/{num:03d}001.mp3",
                        "chorus": False,
                    }
                    for num, name_ar in SURAHS
                ]
                records.append({
                    "reciterName": reciter_name,
                    "riwayah": detect_riwayah(str(val.get("riwayah") or "")),
                    "style": detect_style(str(val.get("style") or "")),
                    "source": source_name,
                    "tracksCount": len(tracks),
                    "tracks": tracks,
                })

    return records


def load_previous_snapshot():
    if not STATE_FILE.exists():
        return {}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("entries", {}) if isinstance(data, dict) else {}
    except Exception:
        return {}


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    prev_entries = load_previous_snapshot()

    seen = {}
    source_stats = {}
    fetched_sources = 0

    def add_record(rec, bucket_name):
        dedup_key = f"{normalize_name(rec['reciterName'])}||{normalize_name(rec['riwayah'])}||{normalize_name(rec['style'])}"
        source_stats[bucket_name] = source_stats.get(bucket_name, 0) + 1
        if dedup_key not in seen:
            rec_id = hashlib.sha1(dedup_key.encode("utf-8")).hexdigest()[:12]
            rec["id"] = rec_id
            rec["dedupKey"] = dedup_key
            seen[dedup_key] = rec

    for seed in SEED_RECITERS:
        tracks = build_surah_tracks(seed["server"], seed["surah_list"])
        if tracks:
            add_record({
                "reciterName": seed["reciterName"],
                "riwayah": seed["riwayah"],
                "style": seed["style"],
                "source": seed["source"],
                "tracksCount": len(tracks),
                "tracks": tracks,
            }, "curated_bridge")

    for src in SOURCES:
        try:
            data = fetch_json(src["url"])
            fetched_sources += 1
            for rec in extract_records(src["name"], data):
                add_record(rec, src["name"])
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, Exception) as err:
            print(f"[تحذير] المصدر '{src['name']}' لم يستجب: {err}")

    all_entries = sorted(seen.values(), key=lambda x: (x["riwayah"], x["style"], x["reciterName"]))

    added = []
    modified = []
    removed = []
    current_snapshot = {}
    created_files = 0

    for entry in all_entries:
        riw = entry["riwayah"]
        sty = entry["style"]
        key = entry["dedupKey"]
        rel_path = f"riwayah/{slugify_ar(riw)}/{slugify_ar(sty)}/{slugify_ar(entry['reciterName'])}-{entry['id']}.json"
        entry["catalogPath"] = rel_path

        # بصمة مقارنة دقيقة لاكتشاف أي تعديل حقيقي
        sig_payload = {
            "reciterName": entry["reciterName"],
            "riwayah": entry["riwayah"],
            "style": entry["style"],
            "source": entry["source"],
            "tracksCount": entry["tracksCount"],
            "firstAudio": entry["tracks"][0]["audioUrl"] if entry["tracks"] else "",
            "catalogPath": rel_path,
        }
        sig = hashlib.sha1(json.dumps(sig_payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()

        current_snapshot[key] = {
            "reciterName": entry["reciterName"],
            "riwayah": entry["riwayah"],
            "style": entry["style"],
            "source": entry["source"],
            "tracksCount": entry["tracksCount"],
            "catalogPath": rel_path,
            "sig": sig,
        }

        summary_item = {
            "id": entry["id"],
            "reciterName": entry["reciterName"],
            "riwayah": entry["riwayah"],
            "style": entry["style"],
            "source": entry["source"],
            "tracksCount": entry["tracksCount"],
            "path": rel_path,
        }

        if key not in prev_entries:
            added.append(summary_item)
        else:
            old = prev_entries[key]
            if old.get("sig") != sig:
                changes = []
                if old.get("tracksCount") != entry["tracksCount"]:
                    changes.append(f"عدد السور: {old.get('tracksCount')} -> {entry['tracksCount']}")
                if old.get("source") != entry["source"]:
                    changes.append(f"المصدر: {old.get('source')} -> {entry['source']}")
                if old.get("catalogPath") != rel_path:
                    changes.append(f"المسار: {old.get('catalogPath')} -> {rel_path}")
                if not changes:
                    changes.append("تحديث بيانات التلاوة أو الرابط")
                summary_item["changes"] = changes
                modified.append(summary_item)

        file_path = OUT_DIR / rel_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in entry.items() if k != "dedupKey"}, f, ensure_ascii=False, indent=2)
        created_files += 1

    for old_key, old_val in prev_entries.items():
        if old_key not in current_snapshot:
            removed.append({
                "reciterName": old_val.get("reciterName"),
                "riwayah": old_val.get("riwayah"),
                "style": old_val.get("style"),
                "source": old_val.get("source"),
                "path": old_val.get("catalogPath"),
            })

    by_riwayah = {}
    by_style = {}
    for entry in all_entries:
        by_riwayah.setdefault(entry["riwayah"], []).append(entry)
        by_style.setdefault(entry["style"], []).append(entry)

    for riw, items in by_riwayah.items():
        riw_path = OUT_DIR / "riwayah" / slugify_ar(riw) / "index.json"
        riw_path.parent.mkdir(parents=True, exist_ok=True)
        with open(riw_path, "w", encoding="utf-8") as f:
            json.dump({
                "riwayah": riw,
                "count": len(items),
                "reciters": [{k: v for k, v in item.items() if k not in ("tracks", "dedupKey")} for item in items],
            }, f, ensure_ascii=False, indent=2)

    style_dir = OUT_DIR / "styles"
    style_dir.mkdir(parents=True, exist_ok=True)
    for sty, items in by_style.items():
        with open(style_dir / f"{slugify_ar(sty)}.json", "w", encoding="utf-8") as f:
            json.dump({
                "style": sty,
                "count": len(items),
                "reciters": [{k: v for k, v in item.items() if k not in ("tracks", "dedupKey")} for item in items],
            }, f, ensure_ascii=False, indent=2)

    master_index = {
        "app": "Darb Al Muslim",
        "version": "1.36",
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "sourcesConfigured": [s["name"] for s in SOURCES] + ["curated_bridge"],
        "sourcesContacted": fetched_sources,
        "totalEntries": len(all_entries),
        "riwayat": {k: len(v) for k, v in by_riwayah.items()},
        "styles": {k: len(v) for k, v in by_style.items()},
        "reciters": [{k: v for k, v in item.items() if k not in ("tracks", "dedupKey")} for item in all_entries],
    }
    with open(OUT_DIR / "master-index.json", "w", encoding="utf-8") as f:
        json.dump(master_index, f, ensure_ascii=False, indent=2)

    report = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "isFirstRun": len(prev_entries) == 0,
        "sourcesContacted": f"{fetched_sources}/{len(SOURCES)}",
        "sourceRecordsScanned": source_stats,
        "previousEntriesCount": len(prev_entries),
        "currentEntriesCount": len(all_entries),
        "addedCount": len(added),
        "modifiedCount": len(modified),
        "removedCount": len(removed),
        "reciterFilesWritten": created_files,
        "riwayatCounts": {k: len(v) for k, v in by_riwayah.items()},
        "stylesCounts": {k: len(v) for k, v in by_style.items()},
        "added": added,
        "modified": modified,
        "removed": removed,
    }
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump({"updatedAt": report["generatedAt"], "entries": current_snapshot}, f, ensure_ascii=False)

    print("\n================ تقرير مزامنة قاعدة القراء ================")
    print(f"المصادر المستجيبة      : {fetched_sources}/{len(SOURCES)}")
    print(f"إجمالي المدخلات الحالية: {len(all_entries)} (السابق: {len(prev_entries)})")
    print(f"قراء/مدخلات جديدة مُضافة: {len(added)}")
    print(f"قراء/مدخلات تم تعديلها  : {len(modified)}")
    print(f"قراء/مدخلات محذوفة     : {len(removed)}")
    print(f"ملفات القراء المكتوبة   : {created_files}")
    print(f"حسب الرواية             : {master_index['riwayat']}")
    print(f"حسب النوع              : {master_index['styles']}")

    if added:
        print("\n--- الجديد اللي انضاف ---")
        for item in added[:25]:
            print(f"  + {item['reciterName']} | {item['riwayah']} | {item['style']} ({item['tracksCount']} سورة)")
        if len(added) > 25:
            print(f"  ... وباقي {len(added) - 25} مدخل مسجلين في sync-report.json")

    if modified:
        print("\n--- اللي اتعدل ---")
        for item in modified[:25]:
            print(f"  ~ {item['reciterName']} | {item['riwayah']} | {item['style']} -> {', '.join(item['changes'])}")

    if removed:
        print("\n--- اللي اختفى/اتشال ---")
        for item in removed[:25]:
            print(f"  - {item['reciterName']} | {item['riwayah']} | {item['style']}")

    print(f"\nتفاصيل التقرير كاملة محفوظة في: {REPORT_FILE}")
    print("==========================================================\n")


if __name__ == "__main__":
    main()
