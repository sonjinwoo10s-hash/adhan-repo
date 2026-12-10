import concurrent.futures
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO_DIR = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else Path.home() / "adhan-repo"
CATALOG_DIR = REPO_DIR / "reciters-catalog"
MASTER_INDEX = CATALOG_DIR / "master-index.json"

TIMEOUT_SEC = 10.0
SLOW_THRESHOLD_SEC = 2.5
MAX_WORKERS = 16


def resolve_reciter_file(item: dict) -> Path | None:
    for key in ("file", "path", "jsonPath", "url"):
        val = item.get(key)
        if not val:
            continue
        p = Path(str(val))
        if p.is_absolute() and p.exists():
            return p
        cand = CATALOG_DIR / str(val).lstrip("/")
        if cand.exists():
            return cand
        cand2 = REPO_DIR / str(val).lstrip("/")
        if cand2.exists():
            return cand2
    rec_id = item.get("id") or item.get("slug")
    if rec_id:
        matches = list(CATALOG_DIR.rglob(f"*{rec_id}*.json"))
        if matches:
            return matches[0]
    return None


def probe_url(url: str) -> tuple[str, int, float, str]:
    start = time.perf_counter()
    if not url or not url.startswith(("http://", "https://")):
        return ("broken", 0, 0.0, "رابط فارغ أو غير صالح")

    headers = {
        "User-Agent": "DarbAlMuslim-HealthCheck/1.36 (Termux)",
        "Range": "bytes=0-1",
    }

    for method in ("HEAD", "GET"):
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(url, method=method, headers=headers)
            with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
                code = getattr(resp, "status", 200)
                elapsed = time.perf_counter() - t0
                if 200 <= code < 400:
                    status = "slow" if elapsed >= SLOW_THRESHOLD_SEC else "ok"
                    return (status, code, elapsed, "")
                return ("broken", code, elapsed, f"HTTP {code}")
        except urllib.error.HTTPError as e:
            elapsed = time.perf_counter() - t0
            if method == "HEAD" and e.code in (403, 405):
                continue
            return ("broken", e.code, elapsed, f"HTTP {e.code}")
        except TimeoutError:
            elapsed = time.perf_counter() - t0
            return ("broken", 0, elapsed, "Timeout")
        except Exception as e:
            elapsed = time.perf_counter() - t0
            if method == "HEAD":
                continue
            return ("broken", 0, elapsed, str(e))

    return ("broken", 0, time.perf_counter() - start, "تعذر الوصول للرابط")


def check_entry(item: dict) -> dict:
    name = item.get("reciterName") or item.get("name") or "غير معروف"
    riwayah = item.get("riwayah") or ""
    style = item.get("style") or ""

    audio_url = item.get("firstSurahUrl") or item.get("audioUrl") or ""
    if not audio_url:
        fp = resolve_reciter_file(item)
        if fp:
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
                tracks = data.get("tracks") or []
                if tracks and isinstance(tracks, list):
                    audio_url = tracks[0].get("audioUrl") or ""
            except Exception as e:
                return {
                    "name": name,
                    "riwayah": riwayah,
                    "style": style,
                    "url": "",
                    "state": "broken",
                    "code": 0,
                    "elapsed": 0.0,
                    "reason": f"خطأ قراءة JSON: {e}",
                }

    state, code, elapsed, reason = probe_url(audio_url)
    return {
        "name": name,
        "riwayah": riwayah,
        "style": style,
        "url": audio_url,
        "state": state,
        "code": code,
        "elapsed": elapsed,
        "reason": reason,
    }


def main():
    if not MASTER_INDEX.exists():
        print(f"ملف الفهرس غير موجود: {MASTER_INDEX}")
        sys.exit(1)

    master = json.loads(MASTER_INDEX.read_text(encoding="utf-8"))
    entries = master.get("reciters") or master.get("entries") or (master if isinstance(master, list) else [])

    if not entries:
        print("لم يتم العثور على قراء داخل master-index.json")
        sys.exit(1)

    ok_count = 0
    slow_list = []
    broken_list = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = [pool.submit(check_entry, entry) for entry in entries]
        for fut in concurrent.futures.as_completed(futures):
            res = fut.result()
            if res["state"] == "ok":
                ok_count += 1
            elif res["state"] == "slow":
                slow_list.append(res)
            else:
                broken_list.append(res)

    slow_list.sort(key=lambda x: -x["elapsed"])

    print(f"\n=== فحص أول سورة لـ {len(entries)} قارئ (حد البطء: {SLOW_THRESHOLD_SEC}s) ===")
    print(f"سريع وسليم : {ok_count}")
    print(f"بطيء       : {len(slow_list)}")
    print(f"مكسور/فاشل : {len(broken_list)}")

    if broken_list:
        print("\n--- الروابط المكسورة أو الفاشلة ---")
        for r in broken_list:
            print(f"[BROKEN | code={r['code']} | {r['elapsed']:.2f}s] {r['name']} ({r['riwayah']} - {r['style']}) -> {r['url']} | {r['reason']}")

    if slow_list:
        print("\n--- الروابط البطيئة ---")
        for r in slow_list:
            print(f"[SLOW | code={r['code']} | {r['elapsed']:.2f}s] {r['name']} ({r['riwayah']} - {r['style']}) -> {r['url']}")

    if not broken_list and not slow_list:
        print("\nممتاز! جميع روابط أول سورة سليمة وسريعة.")


if __name__ == "__main__":
    main()
