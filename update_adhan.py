#!/usr/bin/env python3
import json, os, re, ssl, time, threading, subprocess, urllib.request, urllib.parse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

FILE = "muezzins.json"
CTX = ssl._create_unverified_context()
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"}
DOMAIN_LOCKS = defaultdict(lambda: threading.Semaphore(2))

def run_script(name):
    if os.path.exists(name):
        print(f"▶️ تشغيل {name}...")
        subprocess.run(["python3", name], check=False)

def get_url_key(it):
    for k in ("url", "audio", "audioUrl", "audio_url", "mp3", "link", "src", "file"):
        if k in it and isinstance(it[k], str) and it[k].strip():
            return k
    for k, v in it.items():
        if isinstance(v, str) and v.startswith("http") and not any(x in k.lower() for x in ("img", "image", "photo", "avatar", "icon")):
            return k
    return None

def get_name_key(it):
    for k in ("name", "title", "muezzin", "ar_name", "label"):
        if k in it:
            return k
    return "name"

def verify_url(url):
    url = str(url or "").strip()
    if not url:
        return (False, url)
    if not url.startswith("http"):
        return (os.path.isfile(url) and os.path.getsize(url) > 1024, url)

    variants = [url]
    if url.startswith("http://"):
        variants.append("https://" + url[7:])
    enc = urllib.parse.quote(url, safe=":/?&=%@#+-_.~")
    if enc not in variants:
        variants.append(enc)

    domain = urllib.parse.urlparse(url).netloc.lower() or "default"
    with DOMAIN_LOCKS[domain]:
        for cand in variants:
            for hdr in ({**UA, "Range": "bytes=0-1024"}, UA):
                try:
                    req = urllib.request.Request(cand, headers=hdr)
                    with urllib.request.urlopen(req, timeout=15, context=CTX) as r:
                        ct = (r.headers.get("Content-Type") or "").lower()
                        data = r.read(512)
                        if r.status in (200, 206) and "text/html" not in ct and len(data) > 100:
                            return (True, cand)
                except Exception:
                    continue
    return (False, url)

def main():
    # 1. السحب من السبيل فقط + تشغيل سكريبتات التسمية الأصلية
    run_script("fetch_assabile.py")
    run_script("fix_egypt.py")
    run_script("clean_muezzins.py")
    run_script("fix_muezzins_names.py")

    if not os.path.exists(FILE):
        print(f"❌ الملف {FILE} غير موجود.")
        raise SystemExit(1)

    with open(FILE, "r", encoding="utf-8") as f:
        raw = json.load(f)

    if isinstance(raw, list):
        items, container_key = raw, None
    else:
        container_key = next((k for k, v in raw.items() if isinstance(v, list)), None)
        items = raw[container_key] if container_key else []

    print(f"🔍 جاري فحص {len(items)} مؤذن من السبيل للتأكد إن الصوت شغال...")

    def worker(it):
        if not isinstance(it, dict):
            return (it, False, None, None)
        uk = get_url_key(it)
        if not uk:
            return (it, False, None, None)
        ok, good_url = verify_url(it[uk])
        return (it, ok, uk, good_url)

    with ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(worker, items))

    final_items = []
    seen_urls = set()
    dead_count = 0

    for it, ok, uk, good_url in results:
        if not ok:
            dead_count += 1
            continue
        if good_url in seen_urls:
            continue
        seen_urls.add(good_url)
        fixed = dict(it)
        fixed[uk] = good_url
        final_items.append(fixed)

    if not final_items:
        print("⚠️ لم يعمل أي رابط (تأكد من الإنترنت).")
        raise SystemExit(1)

    out = final_items if container_key is None else {**raw, container_key: final_items}
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(f"\n✅ شغال من السبيل: {len(final_items)} | ❌ تالف تم استبعاده: {dead_count}")

    print("🚀 جاري الرفع إلى GitHub...")
    subprocess.run(["git", "add", FILE], check=False)
    diff = subprocess.run(["git", "diff", "--cached", "--quiet"])
    if diff.returncode != 0:
        subprocess.run(["git", "commit", "-m", f"fix(muezzins): revert to Assabile only ({len(final_items)} working)"], check=True)
        subprocess.run(["git", "push"], check=True)
        print("✅ تم الرفع بنجاح!")
    else:
        print("ℹ️ لا توجد تغييرات جديدة للرفع.")

if __name__ == "__main__":
    main()
