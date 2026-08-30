# آگهی‌های املاک ساری از شیپور — سایت + اسکریپت خودکار (معماری بدون بلاک‌شدن)

## چرا این معماری؟

نسخه‌ی قبلی، مستقیماً از سرور Vercel به سایت شیپور درخواست می‌زد که باعث
بلاک شدن (IP دیتاسنتری) و تایم‌اوت می‌شد. در این نسخه:

```
[کامپیوتر شما]  --(هر چند ساعت با Task Scheduler)-->  اسکریپت پایتون
       |
       | نتیجه را در latest.json می‌نویسد و به گیت‌هاب پوش می‌کند
       v
[ریپوی GitHub]  <--(فقط خواندن فایل JSON، بدون هیچ اسکرپینگی)--  [سایت روی Vercel]
```

**نتیجه:** سایت همیشه سریع و پایدار بالا می‌آید (چون فقط یک فایل JSON استاتیک
می‌خواند)، و اسکرپینگ واقعی روی کامپیوتر خودتان (با IP خانگی، بدون بلاک شدن)
انجام می‌شود. فیلتر بازه‌ی زمانی هم آنی و سمت مرورگر روی همان داده اجرا می‌شود.

---

## مرحله‌ی ۱: ساخت ریپوی GitHub برای داده

1. یک ریپوی جدید (می‌تواند public باشد) در GitHub بسازید، مثلاً به اسم
   `sheypoor-data`.
2. آن را روی کامپیوترتان کلون کنید:
   ```powershell
   git clone https://github.com/USERNAME/sheypoor-data.git C:\Users\Armin\sheypoor-data
   ```
3. یک بار به‌صورت دستی داخلش یک فایل خالی `latest.json` بسازید و کامیت/پوش
   کنید (فقط برای اطمینان از این‌که remote درست تنظیم شده):
   ```powershell
   cd C:\Users\Armin\sheypoor-data
   echo {} > latest.json
   git add latest.json
   git commit -m "init"
   git push
   ```
   اگر موقع push از شما یوزرنیم/پسورد خواست، به‌جای پسورد باید از یک
   **Personal Access Token** استفاده کنید (GitHub → Settings → Developer
   settings → Personal access tokens → Generate new token، دسترسی `repo`
   را فعال کنید). ویندوز معمولاً این توکن را در Credential Manager ذخیره
   می‌کند تا دیگر لازم نباشد هر بار وارد کنید.

## مرحله‌ی ۲: تنظیم اسکریپت پایتون برای انتشار خودکار

در فایل `sheypoor_scraper.py`، مقدار `GIT_REPO_DIR` را به مسیر همان پوشه‌ای
که کلون کردید تغییر دهید:

```python
GIT_REPO_DIR = r"C:\Users\Armin\sheypoor-data"
```

از این به بعد، هر بار که اسکریپت را اجرا کنید، در پایان کار به‌صورت خودکار
فایل `latest.json` را در آن ریپو به‌روزرسانی و پوش می‌کند.

یک بار دستی اجرا کنید تا مطمئن شوید کار می‌کند:
```powershell
python sheypoor_scraper.py
```

## مرحله‌ی ۳: زمان‌بندی خودکار با Task Scheduler (ویندوز)

1. منوی استارت → «Task Scheduler» را جستجو و باز کنید.
2. **Create Task** (نه Basic Task، برای دسترسی به تنظیمات بیشتر).
3. تب **General**: یک اسم بدهید (مثلاً «شیپور ساری»). گزینه‌ی
   «Run whether user is logged on or not» را می‌توانید بزنید اگر می‌خواهید
   حتی وقتی قفل است هم اجرا شود.
4. تب **Triggers** → **New** → «Daily» را انتخاب کنید و «Repeat task every»
   را روی مثلاً **۲ ساعت** برای مدت «Indefinitely» تنظیم کنید.
5. تب **Actions** → **New**:
   - Program/script: مسیر کامل `python.exe` (مثلاً
     `C:\Users\Armin\AppData\Local\Programs\Python\Python311\python.exe`)
   - Add arguments: `sheypoor_scraper.py`
   - Start in: مسیر پوشه‌ی پروژه (مثلاً `C:\Users\Armin\Desktop\sheypoor project`)
6. OK بزنید و ذخیره کنید. برای تست فوری، روی تسک راست‌کلیک و **Run** بزنید.

## مرحله‌ی ۴: تنظیم سایت روی Vercel برای خواندن از همان ریپو

1. آدرس raw فایل خود را بسازید (جایگزین USERNAME/REPO کنید):
   ```
   https://raw.githubusercontent.com/USERNAME/sheypoor-data/main/latest.json
   ```
2. در داشبورد Vercel، پروژه‌ی سایت → **Settings → Environment Variables**:
   - Name: `NEXT_PUBLIC_DATA_URL`
   - Value: همان آدرس بالا
3. یک **Redeploy** بزنید تا تنظیم جدید اعمال شود.

بدون این تنظیم، سایت از یک فایل نمونه (`sample-data.json`) داخل خودش
استفاده می‌کند که فقط برای تست ظاهر سایت است.

---

## اجرای محلی سایت (برای تست)

```bash
npm install
npm run dev
```
مرورگر را روی `http://localhost:3000` باز کنید — با داده‌ی نمونه کار می‌کند.

## دیپلوی روی Vercel

```bash
npm install -g vercel
vercel login
vercel --prod
```
یا از طریق [vercel.com](https://vercel.com) → Add New → Project → انتخاب
ریپوی این پروژه → Deploy.

## ساختار پروژه

```
sheypoor-web/
├── app/page.js           # صفحه‌ی اصلی: می‌خواند از NEXT_PUBLIC_DATA_URL و فیلتر می‌کند
├── lib/config.js         # آدرس منبع داده
└── public/sample-data.json  # داده‌ی نمونه برای تست بدون نیاز به گیت‌هاب
```

## عیب‌یابی

- **«دریافت داده از منبع ناموفق بود»**: مطمئن شوید
  `NEXT_PUBLIC_DATA_URL` درست است و فایل واقعاً روی گیت‌هاب public قابل‌دیدن
  است (آدرس را مستقیم در مرورگر باز کنید).
- **هشدار زرد «داده قدیمی است»**: یعنی Task Scheduler مدتی اجرا نشده —
  Task Scheduler → History تسک را چک کنید که آیا با خطا مواجه شده.
- **آگهی‌ای نمی‌آید ولی روی کامپیوتر خروجی درست بود**: مطمئن شوید بعد از هر
  اجرای موفق، `git push` واقعاً انجام شده (پیام «با موفقیت به گیت‌هاب پوش
  شد» را در خروجی اسکریپت ببینید).
