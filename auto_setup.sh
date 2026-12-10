#!/data/data/com.termux/files/usr/bin/bash
clear
echo "======================================"
echo "🔥 ZEUS AUTO SECRETS SETUP 🔥"
echo "======================================"

# 1. التأكد من الأدوات
pkg install gh openjdk-17 coreutils -y > /dev/null 2>&1

# 2. التأكد من تسجيل الدخول
if ! gh auth status > /dev/null 2>&1; then
    echo "⚠️ محتاجين تسجل دخول لحساب GitHub بتاعك الأول."
    gh auth login
fi

# 3. سؤال عن اسم المستودع
read -p "📦 اكتب اسم المستودع بالشكل ده (username/repo): " REPO
if [ -z "$REPO" ]; then echo "❌ لازم تكتب اسم المستودع!"; exit 1; fi

# 4. توليد باسورد قوي (طريقة مضمونة بدون openssl)
PASS=$(head -c 32 /dev/urandom | base64 | tr -dc 'a-zA-Z0-9' | head -c 16)
echo -e "\n🔑 الباسورد اللي اتولد (احفظه في مكان آمن جداً): $PASS"

# 5. عمل الـ Keystore أوتوماتيك
echo -e "\n⏳ جاري إنشاء ملف التوقيع (Keystore)..."
keytool -genkey -v -keystore zeus-release.jks -keyalg RSA -keysize 2048 -validity 10000 -alias zeus -storepass "$PASS" -keypass "$PASS" -dname "CN=ZEUS, OU=Dev, O=ZEUS, L=Cairo, ST=Cairo, C=EG" > /dev/null 2>&1

if [ ! -f "zeus-release.jks" ]; then echo "❌ فشل إنشاء الملف!"; exit 1; fi

# 6. تحويل لـ Base64
echo "⏳ جاري توليد الـ Base64..."
base64 -w 0 zeus-release.jks > zeus.base64
B64=$(cat zeus.base64)

# 7. رفع الـ Secrets على GitHub
echo "⏳ جاري رفع الإعدادات على GitHub..."
gh secret set KEYSTORE_BASE64 -b"$B64" -R "$REPO"
gh secret set KEYSTORE_PASSWORD -b"$PASS" -R "$REPO"
gh secret set KEY_ALIAS -b"zeus" -R "$REPO"
gh secret set KEY_PASSWORD -b"$PASS" -R "$REPO"

# 8. تنظيف الملفات المؤقتة
rm -f zeus.base64

echo -e "\n✅✅✅ تم كل حاجة بنجاح! ✅✅✅"
echo "الملف (zeus-release.jks) موجود على جهازك، والباسورد هو: $PASS"
echo "روح لتاب Actions في GitHub وشوف الـ Build هينجح إن شاء الله."
