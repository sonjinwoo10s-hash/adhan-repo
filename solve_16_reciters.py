import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO_DIR = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else Path.home() / "adhan-repo"
CATALOG_DIR = REPO_DIR / "reciters-catalog"
REPORT_PATH = CATALOG_DIR / "solve-16-report.json"

SKIP_NAMES = {"index.json", "master-index.json", "sync-report.json", "fix-404-report.json", "solve-16-report.json", ".last_snapshot.json"}

KNOWN_RECITER_SERVERS = {
    "أبو بكر الشاطري": "https://server11.mp3quran.net/shatri",
    "أيمن سويد": "https://server8.mp3quran.net/swaid",
    "عبد الباسط عبد الصمد": "https://server7.mp3quran.net/basit",
    "مشاري راشد العفاسي": "https://server8.mp3quran.net/afs",
}


def normalize_ar(text: str) -> str:
    s = (text or "").strip().lower()
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"[إأآا]", "ا", s)
    s = re.sub(r"ى", "ي", s)
    s = re.sub(r"ة", "ه", s)
    s = re.sub(r"[^\w\u0600-\u06FF\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def check_url_ok(url: str, timeout: int = 8) -> bool:
    if not url:
        return False
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(
                url,
                method=method,
                headers={
                    "User-Agent": "DarbAlMuslim-Resolver/1.36 (Termux)",
                    "Range": "bytes=0-1" if method == "GET" else "",
                },
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                code = getattr(resp, "status", 200)
                if 200 <= code < 400:
                    return True
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (403, 405):
                continue
            return False
        except Exception:
            if method == "HEAD":
                continue
            return False
    return False


def match_known_server(reciter_name: str) -> str:
    norm = normalize_ar(reciter_name)
    for k_name, srv in KNOWN_RECITER_SERVERS.items():
        k_norm = normalize_ar(k_name)
        if norm == k_norm or (k_norm and k_norm in norm):
            return srv.rstrip("/")
    return ""


def main():
    if not CATALOG_DIR.exists():
        print(f"المجلد غير موجود: {CATALOG_DIR}")
        sys.exit(1)

    fixed_reciters = []
    flagged_non_quran_or_restricted = []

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
        status_flag = str(entry.get("urlStatus") or "")

        is_problematic = (
            "cdn.islamic.network/quran/audio-surah/" in first_url
            or status_flag.startswith("needs_own_source")
        )
        if not is_problematic:
            continue

        reciter_name = entry.get("reciterName", "")
        srv = match_known_server(reciter_name)

        if srv and check_url_ok(f"{srv}/001.mp3"):
            for tr in tracks:
                s_num = int(tr.get("surahNumber", 1))
                tr["audioUrl"] = f"{srv}/{s_num:03d}.mp3"
            entry["urlStatus"] = "resolved_direct_same_reciter"
            entry["isAudioTranslation"] = False
            path.write_text(json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8")
            fixed_reciters.append({
                "reciterName": reciter_name,
                "riwayah": entry.get("riwayah", ""),
                "style": entry.get("style", ""),
                "newSurah1Url": f"{srv}/001.mp3",
            })
        else:
            is_translation = not bool(re.search(r"[\u0600-\u06FF]", reciter_name))
            entry["isAudioTranslation"] = is_translation
            entry["streamBlockedByHost"] = True
            entry["urlStatus"] = "blocked_host_or_translation"
            path.write_text(json.dumps(entry, ensure_ascii=False, indent=2), encoding="utf-8")
            flagged_non_quran_or_restricted.append({
                "reciterName": reciter_name,
                "riwayah": entry.get("riwayah", ""),
                "style": entry.get("style", ""),
                "isAudioTranslation": is_translation,
                "oldUrl": first_url,
            })

    report = {
        "solvedAt": datetime.now(timezone.utc).isoformat(),
        "fixedCount": len(fixed_reciters),
        "flaggedCount": len(flagged_non_quran_or_restricted),
        "fixed": fixed_reciters,
        "flagged": flagged_non_quran_or_restricted,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n================ تقرير معالجة الـ 16 مدخل ================")
    print(f"تم إصلاح روابطهم مباشرة لنفس القارئ : {len(fixed_reciters)}")
    print(f"تم وسمهم بوضوح (ترجمة صوتية/محجوب) : {len(flagged_non_quran_or_restricted)}")

    if fixed_reciters:
        print("\n--- تم إصلاحهم ---")
        for item in fixed_reciters:
            print(f"  [OK] {item['reciterName']} -> {item['newSurah1Url']}")

    if flagged_non_quran_or_restricted:
        print("\n--- تم وسمهم بدون خلط أصوات ---")
        for item in flagged_non_quran_or_restricted:
            tag = "ترجمة صوتية/لغة أخرى" if item["isAudioTranslation"] else "محجوب من المضيف"
            print(f"  [{tag}] {item['reciterName']} | {item['riwayah']}")

    print(f"\nالتقرير محفوظ في: {REPORT_PATH}")
    print("=========================================================\n")


if __name__ == "__main__":
    main()
