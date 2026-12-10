import json
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

REPO = Path.home() / "adhan-repo"
MUEZZINS_FILE = REPO / "muezzins.json"
REPORT_FILE = REPO / "muezzins-links-report.json"

FAST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36",
    "Range": "bytes=0-1024",
}

QUIET_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36",
    "Accept": "*/*",
}


def fast_check(item: dict) -> tuple[dict, bool, int | None, str | None]:
    url = str(item.get("url", "")).strip()
    if not url.startswith(("http://", "https://")):
        return item, False, None, "Invalid URL"
    try:
        req = urllib.request.Request(url, headers=FAST_HEADERS, method="GET")
        with urllib.request.urlopen(req, timeout=8) as resp:
            code = getattr(resp, "status", None) or resp.getcode()
            return item, code in (200, 206), code, None
    except urllib.error.HTTPError as e:
        return item, False, e.code, f"HTTP {e.code}"
    except Exception as e:
        return item, False, None, str(e)


def quiet_recheck(url: str) -> tuple[bool, int | None, str | None]:
    last_code = None
    last_err = None
    for _ in range(2):
        try:
            req = urllib.request.Request(url, headers=QUIET_HEADERS, method="GET")
            with urllib.request.urlopen(req, timeout=12) as resp:
                code = getattr(resp, "status", None) or resp.getcode()
                if code in (200, 206):
                    return True, code, None
                last_code = code
        except urllib.error.HTTPError as e:
            last_code = e.code
            last_err = f"HTTP {e.code}"
            if e.code in (404, 410):
                break
        except Exception as e:
            last_err = str(e)
        time.sleep(1.2)
    return False, last_code, last_err


def main():
    if not MUEZZINS_FILE.exists():
        print("ملف muezzins.json غير موجود")
        return

    data = json.loads(MUEZZINS_FILE.read_text(encoding="utf-8"))
    print(f"فحص {len(data)} رابط...")

    working = []
    suspects = []

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(fast_check, item) for item in data]
        for fut in as_completed(futures):
            item, ok, code, err = fut.result()
            if ok:
                working.append(item)
            else:
                suspects.append((item, code, err))

    dead = []
    for item, code, err in suspects:
        ok, r_code, r_err = quiet_recheck(str(item.get("url", "")).strip())
        if ok:
            working.append(item)
        else:
            dead.append({
                "id": item.get("id"),
                "name": item.get("name"),
                "url": item.get("url"),
                "status": r_code or code,
                "error": r_err or err,
            })
        time.sleep(0.6)

    # الحفاظ على الترتيب الأصلي للعناصر الشغالة
    working_urls = {str(x.get("url", "")).strip() for x in working}
    final_list = [x for x in data if str(x.get("url", "")).strip() in working_urls]

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    bak_file = REPO / "backups" / f"muezzins_pre_linkclean_{ts}.json"
    bak_file.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(MUEZZINS_FILE, bak_file)

    MUEZZINS_FILE.write_text(json.dumps(final_list, ensure_ascii=False, indent=2), encoding="utf-8")
    REPORT_FILE.write_text(json.dumps({
        "total_before": len(data),
        "working_after": len(final_list),
        "removed_broken": len(dead),
        "removed_items": dead,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"الشغال والمحفوظ: {len(final_list)} | المستبعد لعدم العمل: {len(dead)}")

    subprocess.run(["git", "add", "muezzins.json", "muezzins-links-report.json", "sync_clean_muezzins.py"], cwd=REPO, check=True)
    commit_res = subprocess.run(
        ["git", "commit", "-m", f"Keep {len(final_list)} working adhan links and remove {len(dead)} broken ones"],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    if commit_res.returncode == 0:
        subprocess.run(["git", "push"], cwd=REPO, check=True)
        print("تم الرفع على GitHub بنجاح.")
    else:
        print("لا توجد تغييرات جديدة للرفع.")


if __name__ == "__main__":
    main()
