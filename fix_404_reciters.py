import concurrent.futures
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REPO_DIR = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else Path.home() / "adhan-repo"
CATALOG_DIR = REPO_DIR / "reciters-catalog"
FIX_REPORT = CATALOG_DIR / "fix-404-report.json"

MP3QURAN_AR_URL = "https://www.mp3quran.net/api/v3/reciters?language=ar"
MP3QURAN_EN_URL = "https://www.mp3quran.net/api/v3/reciters?language=eng"

SKIP_NAMES = {"index.json", "master-index.json", "sync-report.json", "fix-404-report.json", ".last_snapshot.json"}


def normalize_ar(text: str) -> str:
    s = (text or "").strip().lower()
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"[إأآا]", "ا", s)
    s = re.sub(r"ى", "ي", s)
    s = re.sub(r"ة", "ه", s)
    s = re.sub(r"[^\w\u0600-\u06FF\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def detect_riwayah_key(text: str) -> str:
    t = (text or "").lower()
    if "ورش" in t or "warsh" in t:
        return "warsh"
    if "قالون" in t or "qaloon" in t or "qalon" in t:
        return "qaloon"
    if "الدوري" in t or "douri" in t or "duri" in t:
        return "douri"
    if "السوسي" in t or "susi" in t or "soussi" in t:
        return "susi"
    if "شعبة" in t or "shu'bah" in t or "shubah" in t:
        return "shubah"
    return "hafs"


def detect_style_key(text: str) -> str:
    t = (text or "").lower()
    if "مجود" in t or "mujawwad" in t or "mojawwad" in t:
        return "mujawwad"
    if "معلم" in t or "muallim" in t or "teacher" in t:
        return "muallim"
    return "murattal"


def fetch_json(url: str, timeout: int = 15):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "DarbAlMuslim-404Fixer/1.36 (Termux)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def check_url_status(url: str, timeout: int = 8) -> int:
    if not url:
        return 0
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(
                url,
                method=method,
                headers={
                    "User-Agent": "DarbAlMuslim-404Fixer/1.36 (Termux)",
                    "Range": "bytes=0-1" if method == "GET" else "",
                },
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                code = getattr(resp, "status", 200)
                if 200 <= code < 400:
                    return code
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 404
            if method == "HEAD" and e.code in (403, 405):
                continue
            return e.code
        except Exception:
            if method == "HEAD":
                continue
            return 0
    return 0


def load_mp3quran_pool() -> list:
    pool = []
    for url in (MP3QURAN_AR_URL, MP3QURAN_EN_URL):
        try:
            data = fetch_json(url)
            for r in (data.get("reciters") or []):
                r_name = (r.get("name") or "").strip()
                for m in (r.get("moshaf") or []):
                    srv = (m.get("server") or "").strip()
                    m_name = (m.get("name") or "").strip()
                    if r_name and srv:
                        pool.append({
                            "name": r_name,
                            "norm_name": normalize_ar(r_name),
                            "riwayah_key": detect_riwayah_key(m_name),
                            "style_key": detect_style_key(m_name),
                            "server": srv.rstrip("/"),
                        })
        except Exception:
            pass
    return pool


def find_same_reciter_candidates(entry: dict, bad_url: str, mp3quran_pool: list) -> list:
    """يبحث فقط عن روابط تخص نفس القارئ بعينه (وليس قارئاً آخر)."""
    surah_num = 1
    m = re.search(r"/(\d{1,3})\.mp3(?:\?.*)?$", bad_url or "")
    if m:
        surah_num = int(m.group(1))
    code3 = f"{surah_num:03d}"

    rec_norm = normalize_ar(entry.get("reciterName", ""))
    riw_key = detect_riwayah_key(entry.get("riwayah", ""))
    sty_key = detect_style_key(entry.get("style", ""))

    if not rec_norm:
        return []

    same_exact = []
    same_reciter = []

    for item in mp3quran_pool:
        if item["norm_name"] == rec_norm:
            if item["riwayah_key"] == riw_key and item["style_key"] == sty_key:
                same_exact.append(item)
            else:
                same_reciter.append(item)

    candidates = []
    seen = set()
    for pool in (same_exact, same_reciter):
        for cand in pool:
            u = f"{cand['server']}/{code3}.mp3"
            if u and u != bad_url and u not in seen:
                seen.add(u)
                candidates.append(u)
    return candidates


def process_reciter_file(path: Path, mp3quran_pool: list) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        entry = json.load(f)

    tracks = entry.get("tracks") or []
    sample_track = tracks[0] if tracks else None
    result = {
        "file": str(path.relative_to(CATALOG_DIR)),
        "reciterName": entry.get("reciterName", ""),
        "riwayah": entry.get("riwayah", ""),
        "style": entry.get("style", ""),
        "status": "ok",
        "oldUrl": sample_track.get("audioUrl", "") if sample_track else "",
        "newUrl": "",
        "httpCode": 200,
    }

    if not sample_track or not sample_track.get("audioUrl"):
        result["status"] = "no_audio"
        result["httpCode"] = 0
        return result

    test_url = sample_track["audioUrl"]
    code = check_url_status(test_url)
    result["httpCode"] = code

    if 200 <= code < 400:
        return result

    # البحث فقط عن بديل لنفس القارئ بعينه بدون خلط الأصوات
    candidates = find_same_reciter_candidates(entry, test_url, mp3quran_pool)
    working_base = None
    working_code = code

    for cand_url in candidates:
        c_code = check_url_status(cand_url)
        if 200 <= c_code < 400:
            working_code = c_code
            m = re.match(r"^(.*)/(\d{3})\.mp3(?:\?.*)?$", cand_url)
            working_base = m.group(1) if m else cand_url
            break

    if working_base:
        old_base_match = re.match(r"^(.*)/(\d{3})\.mp3(?:\?.*)?$", test_url)
        if old_base_match and "/" in working_base and not working_base.endswith(".mp3"):
            for tr in tracks:
                s_num = int(tr.get("surahNumber", 1))
                tr["audioUrl"] = f"{working_base}/{s_num:03d}.mp3"
        else:
            sample_track["audioUrl"] = working_base

        entry["urlStatus"] = "repaired_same_reciter"
        entry["lastCheckedCode"] = working_code
        with open(path, "w", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False, indent=2)

        result["status"] = "repaired"
        result["newUrl"] = tracks[0].get("audioUrl", "")
        result["httpCode"] = working_code
    else:
        entry["urlStatus"] = f"needs_own_source_{code or 'unreachable'}"
        entry["lastCheckedCode"] = code
        with open(path, "w", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False, indent=2)

        result["status"] = "unresolved_kept"
        result["httpCode"] = code

    return result


def main():
    if not CATALOG_DIR.exists():
        print(f"المجلد غير موجود: {CATALOG_DIR}")
        sys.exit(1)

    reciter_files = sorted(
        p for p in CATALOG_DIR.rglob("*.json")
        if p.name not in SKIP_NAMES
        and p.parent.name != "styles"
        and isinstance(json.loads(p.read_text(encoding="utf-8")), dict)
        and "tracks" in json.loads(p.read_text(encoding="utf-8"))
    )

    mp3quran_pool = load_mp3quran_pool()

    ok_list = []
    repaired_list = []
    unresolved_list = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        futures = [pool.submit(process_reciter_file, fp, mp3quran_pool) for fp in reciter_files]
        for fut in concurrent.futures.as_completed(futures):
            res = fut.result()
            if res["status"] == "ok":
                ok_list.append(res)
            elif res["status"] == "repaired":
                repaired_list.append(res)
            else:
                unresolved_list.append(res)

    report = {
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "totalReciterFiles": len(reciter_files),
        "healthyCount": len(ok_list),
        "repairedCount": len(repaired_list),
        "unresolvedKeptCount": len(unresolved_list),
        "repaired": repaired_list,
        "unresolvedKept": unresolved_list,
    }
    with open(FIX_REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print("\n================ تقرير فحص وإصلاح روابط 404 (بدون خلط أصوات) ================")
    print(f"إجمالي ملفات القراء المفحوصة : {len(reciter_files)}")
    print(f"روابط سليمة مباشرة           : {len(ok_list)}")
    print(f"روابط تم إصلاحها لنفس القارئ : {len(repaired_list)}")
    print(f"قراء يحتاجون رابطاً خاصاً بهم (محفوظون بلا حذف): {len(unresolved_list)}")

    if repaired_list:
        print("\n--- القراء اللي اتصلحت روابطهم بنفس صوتهم ---")
        for item in repaired_list[:30]:
            print(f"  [OK] {item['reciterName']} | {item['riwayah']} | {item['style']} -> {item['newUrl']}")

    if unresolved_list:
        print("\n--- القراء اللي محتاجين رابط خاص بيهم (محفوظون ولم يُحذفوا) ---")
        for item in unresolved_list[:30]:
            print(f"  [404/ERR {item['httpCode']}] {item['reciterName']} | {item['riwayah']} | {item['style']} | {item['oldUrl']}")

    print(f"\nتفاصيل التقرير الكاملة محفوظة في: {FIX_REPORT}")
    print("===========================================================================\n")


if __name__ == "__main__":
    main()
