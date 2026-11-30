# SFIDM Desktop (Windows)

SFIDM Android অ্যাপের কম্পিউটার ভার্সন — IDM-এর মতো দ্রুত মাল্টি-থ্রেড ডাউনলোড ম্যানেজার।

## যা যা আছে
- **মাল্টি-থ্রেড ডাউনলোড** — ফাইলকে ৪/৮/১৬/৩২ ভাগে ভাগ করে একসাথে নামায়। কোনো ভাগ আগে শেষ হলে সে অন্য বড় ভাগের অর্ধেক কাজ নিয়ে নেয় (IDM-এর মতো), তাই শেষ পর্যন্ত স্পিড কমে না।
- **Pause / Resume** — অ্যাপ বন্ধ করে বা কম্পিউটার রিস্টার্ট দিলেও যেখানে থেমেছিল সেখান থেকে চলবে।
- **YouTube, Facebook, TikTok, Instagram, Pinterest সহ ১০০০+ সাইট** — yt-dlp ইঞ্জিন; Best / 1080p / 720p / 480p / MP3 বেছে নেওয়া যায়। pin.it, fb.watch, youtu.be-র মতো ছোট লিংকও চলে। Pinterest-এর ছবির পিনও নামে।
- শেয়ার লিংক দিলে ১৩ বাইটের HTML ফাইল নামে না — অ্যাপ নিজে বুঝে ভিডিও ইঞ্জিনে পাঠায়।
- **ক্লিপবোর্ড ধরা** — যেকোনো লিংক কপি করলেই ওপরে "ডাউনলোড" বাটন আসে। মূল উইন্ডোতে Ctrl+V চাপলেও হয়। একসাথে অনেক লিংক (প্রতি লাইনে একটি) দেওয়া যায়।
- **অটো ক্যাটাগরি ফোল্ডার** — `Downloads\SFIDM\Videos, Audio, Images, Documents, Archives, Programs, Others`
- **শিডিউলার** (নির্দিষ্ট সময়ে শুরু), **স্পিড লিমিট**, **একসাথে কয়টি ডাউনলোড** চলবে তা ঠিক করা।
- **৬টি ডার্ক থিম** (Android অ্যাপের মতোই) আর **বাংলা / English** এক ক্লিকে।
- কার্ডে ডান-ক্লিক: ফাইল খুলুন, ফোল্ডারে দেখান, লিংক কপি, আবার চেষ্টা, পুরো এরর দেখুন, ফাইলসহ মুছুন।

## GitHub থেকে .exe বানানো (কম্পিউটারে কিছু ইনস্টল লাগবে না)
1. ZIP আনজিপ করুন।
2. GitHub-এ নতুন **Private** রিপোজিটরি বানান (যেমন `SFIDM-Desktop`), *Add a README file*-এ টিক দিন।
3. **Add file → Create new file**, নাম দিন `.github/workflows/build.yml`, আনজিপ করা ফোল্ডারের `.github/workflows/build.yml`-এর লেখা পেস্ট করে **Commit changes**।
4. **Add file → Upload files**, আনজিপ করা ফোল্ডারের ভেতরের `sfidm`, `tests`, `assets` ফোল্ডার আর `main.py`, `requirements.txt`, `README.md` টেনে এনে ছেড়ে দিন → **Commit changes**।
5. **Actions** ট্যাবে ৫–৮ মিনিট পর সবুজ টিক (✅) এলে দুইভাবে ডাউনলোড করা যায়:
   - রিপোর ডানদিকের **Releases → SFIDM Desktop (latest build) → SFIDM-Desktop-Windows.zip**, অথবা
   - রানের ভেতরে **Artifacts → SFIDM-Desktop-Windows**
6. আনজিপ করে `SFIDM.exe` চালান। (Windows "unknown publisher" দেখালে **More info → Run anyway**।)

প্রতি সোমবার GitHub নিজে থেকে সবচেয়ে নতুন yt-dlp দিয়ে আবার বিল্ড করে — YouTube/Facebook কিছু বদলালে নতুন ZIP নামিয়ে নিলেই ঠিক হয়ে যাবে। চাইলে Actions → Run workflow দিয়ে যখন খুশি বিল্ড দিতে পারেন।

## Setup দিয়ে ইনস্টল (সবচেয়ে সহজ)
**Releases → SFIDM Desktop (latest build) → `SFIDM-Setup.exe`** নামিয়ে চালান → Next → Install।
Desktop আর Start Menu-তে শর্টকাট হবে, Admin পাসওয়ার্ড লাগবে না। আনইনস্টল: Settings → Apps → SFIDM Desktop।
নতুন ভার্সন এলে নতুন Setup চালালেই আগেরটার ওপর আপডেট হয়ে যাবে (ডাউনলোড তালিকা ও সেটিংস থেকে যাবে)।

## নিজের কম্পিউটারে চালাতে চাইলে (ঐচ্ছিক)
```
pip install -r requirements.txt
python main.py
python -m unittest discover -s tests -v
```
