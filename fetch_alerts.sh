#!/data/data/com.termux/files/usr/bin/bash
BASE_URL="https://raw.githubusercontent.com/sonjinwoo10s-hash/adhan-repo/main/alerts"

download_audio() {
  local folder="$1"
  local id="$2"
  local query="$3"
  local max_sec="$4"
  local out="alerts/$folder/${id}.mp3"

  echo "⬇️ جاري تحميل: $id ..."
  yt-dlp -f "bestaudio/best" --no-playlist -x --audio-format mp3 \
    --postprocessor-args "ffmpeg:-t $max_sec -b:a 64k -ac 1" \
    -o "alerts/$folder/${id}.%(ext)s" "ytsearch1:${query}" --quiet --no-warnings
}

# --- 1. أصوات الإقامة (حد أقصى 45 ثانية) ---
download_audio "iqama" "iqama_makkah" "اقامة الصلاة الحرم المكي علي ملا" 45
download_audio "iqama" "iqama_madinah" "اقامة الصلاة المسجد النبوي" 45
download_audio "iqama" "iqama_afasy" "اقامة الصلاة مشاري العفاسي" 45
download_audio "iqama" "iqama_abdulbasit" "اقامة الصلاة عبد الباسط عبد الصمد" 45
download_audio "iqama" "iqama_refaat" "اقامة الصلاة الشيخ محمد رفعت" 45
download_audio "iqama" "iqama_tobar" "اقامة الصلاة نصر الدين طوبار" 45

# --- 2. أصوات تنبيه قبل الأذان (مقاطع قصيرة 15 ثانية) ---
download_audio "pre_adhan" "pre_afasy" "الصلاة والسلام عليك يا رسول الله مشاري العفاسي" 15
download_audio "pre_adhan" "pre_naqshbandi" "مولاي اني ببابك النقشبندي مقطع قصير" 15
download_audio "pre_adhan" "pre_maher" "تكبيرات وتنبيه الصلاة ماهر المعيقلي" 15
download_audio "pre_adhan" "pre_dosari" "حي على الصلاة ياسر الدوسري" 15
download_audio "pre_adhan" "pre_minshawi" "الله اكبر الله اكبر المنشاوي" 15

# --- 3. إنشاء ملف alerts.json للملفات اللي اتحملت بنجاح فقط ---
python3 - << 'PYEOF'
import json, os

base = "https://raw.githubusercontent.com/sonjinwoo10s-hash/adhan-repo/main/alerts"

pre_list = [
    ("pre_afasy", "مشاري العفاسي - تنبيه الصلاة", "قراء مشهورين"),
    ("pre_naqshbandi", "الشيخ النقشبندي - ابتهال قصير", "مصر"),
    ("pre_maher", "ماهر المعيقلي - تنبيه الصلاة", "الحرمين"),
    ("pre_dosari", "ياسر الدوسري - حيّ على الصلاة", "الحرمين"),
    ("pre_minshawi", "محمد صديق المنشاوي - تنبيه", "مصر"),
]

iqama_list = [
    ("iqama_makkah", "إقامة الحرم المكي - علي ملا", "الحرمين"),
    ("iqama_madinah", "إقامة المسجد النبوي", "الحرمين"),
    ("iqama_afasy", "مشاري العفاسي - الإقامة", "قراء مشهورين"),
    ("iqama_abdulbasit", "عبد الباسط عبد الصمد - الإقامة", "مصر"),
    ("iqama_refaat", "الشيخ محمد رفعت - الإقامة", "مصر"),
    ("iqama_tobar", "نصر الدين طوبار - الإقامة", "مصر"),
]

data = {"pre_adhan": [], "iqama": []}

for fid, name, cat in pre_list:
    if os.path.exists(f"alerts/pre_adhan/{fid}.mp3"):
        data["pre_adhan"].append({"id": fid, "name": name, "category": cat, "url": f"{base}/pre_adhan/{fid}.mp3"})

for fid, name, cat in iqama_list:
    if os.path.exists(f"alerts/iqama/{fid}.mp3"):
        data["iqama"].append({"id": fid, "name": name, "category": cat, "url": f"{base}/iqama/{fid}.mp3"})

with open("alerts.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"✅ تم تجهيز alerts.json بنجاح: {len(data['pre_adhan'])} صوت قبل الأذان، {len(data['iqama'])} صوت إقامة.")
PYEOF

git add alerts alerts.json && git commit -m "Add pre-adhan and iqama audio library" && git push
