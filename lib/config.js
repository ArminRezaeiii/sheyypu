// lib/config.js
// آدرس فایل JSON که اسکریپت پایتون (روی کامپیوتر شما) به‌صورت زمان‌بندی‌شده
// در آن می‌نویسد و به گیت‌هاب پوش می‌کند. سایت این فایل را می‌خواند و نشان
// می‌دهد — دیگر هیچ درخواست زنده‌ای از Vercel به سایت شیپور زده نمی‌شود.
//
// این مقدار را در تنظیمات Vercel، بخش Environment Variables، با نام
// NEXT_PUBLIC_DATA_URL مقدار واقعی ریپوی خودتان را قرار دهید. مثال:
// https://raw.githubusercontent.com/USERNAME/REPO/main/latest.json
export const DATA_URL =
  process.env.NEXT_PUBLIC_DATA_URL || "/sample-data.json";

// اگر داده از این تعداد ساعت قدیمی‌تر بود، یک هشدار «داده قدیمی است» نشان
// داده می‌شود (یعنی احتمالاً اسکریپت روی کامپیوترتان مدتی اجرا نشده است).
export const STALE_AFTER_HOURS = 6;
