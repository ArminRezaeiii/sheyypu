#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
استخراج آگهی‌های دسته «املاک» برای شهر ساری (استان مازندران) از سایت شیپور
و حذف آگهی‌هایی که در صفحه‌ی جزئیاتشان بخش «مشاور این آگهی» وجود دارد
(یعنی توسط مشاور املاک ثبت شده‌اند، نه فروشنده/مالک مستقیم).

⚠️ نکته‌ی مهم درباره‌ی این ویژگی:
  بخش «مشاور این آگهی» فقط در صفحه‌ی جزئیات هر آگهی نمایش داده می‌شود
  (نه در لیست آگهی‌ها). به همین دلیل اسکریپت برای هر آگهی، علاوه بر
  گرفتن اطلاعات از صفحه‌ی لیست، باید وارد صفحه‌ی جزئیاتش هم بشود تا
  چک کند این بخش وجود دارد یا نه. این یعنی حجم درخواست‌ها بیشتر و
  اجرای اسکریپت کندتر می‌شود (عمداً با فاصله‌ی زمانی بین درخواست‌ها).

نکات مهم قبل از استفاده:
  - فایل robots.txt سایت شیپور، دسترسی خودکار (کرالر) را محدود کرده است.
    استفاده از این اسکریپت مسئولیت شخصی شماست و باید با قوانین و ToS سایت
    و قوانین محلی هماهنگ باشد. برای استفاده‌ی شخصی/غیرتجاری و با فاصله‌ی
    زمانی معقول بین درخواست‌ها (تنظیم‌شده به‌صورت پیش‌فرض) استفاده کنید.
  - اگر سایت از Cloudflare / چالش JS استفاده کند، درخواست‌های ساده با
    requests ممکن است مسدود شوند. در آن صورت باید از روش Selenium
    (در پایین توضیح داده شده) استفاده کنید.
  - ساختار HTML سایت‌ها معمولاً تغییر می‌کند. اگر استخراج پشتیبان (fallback)
    نتیجه‌ای نداد، باید سلکتورهای CSS را در تابع
    `parse_listing_cards_fallback` با کمک Inspect مرورگر به‌روزرسانی کنید.

نصب پیش‌نیازها:
    pip install requests beautifulsoup4 lxml
"""

import csv
import json
import re
import sys
import time
import random
import subprocess
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from typing import List, Optional

import requests
from bs4 import BeautifulSoup

try:
    from pdf_report import build_pdf
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

# ------------------------------------------------------------------
# تنظیمات قابل تغییر
# ------------------------------------------------------------------

BASE_URL = "https://www.sheypoor.com/s/sari/real-estate"
CITY_NAME = "ساری"
PROVINCE_NAME = "مازندران"

# نام شهرهای دیگری که گاهی داخل بلوک «آگهی‌های مشابه»/JSON صفحه ظاهر می‌شوند
# و باید حذف شوند (فقط اسم صریح شهر دیگر باعث حذف می‌شود؛ چون خودِ URL
# درخواست از قبل روی شهر ساری اسکوپ شده، نبود اسم شهر باعث حذف نمی‌شود).
OTHER_CITIES = [
    "تهران", "مشهد", "اصفهان", "شیراز", "تبریز", "کرج", "قم", "اهواز",
    "بابل", "آمل", "قائم‌شهر", "قائمشهر", "بهشهر", "نکا", "جویبار", "نور", "چالوس", "رشت",
]

# عبارتی که در صفحه‌ی جزئیات آگهی نمایش داده می‌شود اگر آگهی توسط
# مشاور املاک ثبت شده باشد. آگهی‌هایی که این عبارت را دارند حذف می‌شوند.
ADVISOR_MARKER_TEXT = "مشاور این آگهی"

# پنجره‌ی زمانی‌ای که برای «خروجی وب» جمع‌آوری می‌شود (بر حسب ساعت).
# چون فیلتر دقیق بازه‌ی زمانی روی خود وب‌سایت و سمت مرورگر اعمال می‌شود،
# اینجا یک بازه‌ی نسبتاً وسیع (پیش‌فرض ۷ روز) جمع‌آوری می‌کنیم تا کاربر
# بتواند هر بازه‌ای داخل این محدوده را در سایت انتخاب کند.
WEB_EXPORT_WINDOW_HOURS = 168

MAX_PAGES = 20                 # حداکثر تعداد صفحاتی که از لیست آگهی‌ها واکشی می‌شود
MAX_DETAIL_CHECKS = 300        # حداکثر تعداد آگهی که صفحه‌ی جزئیاتش چک می‌شود (برای کنترل زمان اجرا)
MIN_DELAY = 2.5                # حداقل فاصله بین درخواست‌ها (ثانیه) - رعایت ادب کرال
MAX_DELAY = 5.0
REQUEST_TIMEOUT = 20
OUTPUT_CSV = "sheypoor_sari_real_estate.csv"
OUTPUT_JSON = "sheypoor_sari_real_estate.json"
OUTPUT_PDF = "sheypoor_sari_real_estate.pdf"
OUTPUT_WEB_JSON = "sheypoor_sari_real_estate_web.json"

# --- تنظیمات انتشار خودکار به گیت‌هاب (اختیاری) ---
# اگر می‌خواهید بعد از هر اجرا نتیجه خودکار به یک ریپوی گیت‌هاب پوش شود،
# GIT_REPO_DIR را به مسیر یک ریپوی از قبل clone‌شده روی همین کامپیوتر تنظیم کنید
# (که remote آن با یک Personal Access Token از قبل تنظیم شده باشد).
# اگر خالی بماند (None)، این مرحله رد می‌شود و فقط فایل‌های محلی ساخته می‌شوند.
GIT_REPO_DIR: Optional[str] = None   # مثال: r"C:\Users\Armin\sheypoor-data"
GIT_DATA_FILENAME = "latest.json"    # اسم فایلی که داخل ریپو نوشته می‌شود

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "fa-IR,fa;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


@dataclass
class Listing:
    title: str
    price: Optional[str]
    location: Optional[str]
    url: Optional[str]
    image: Optional[str]
    posted_at: Optional[str]


def fetch_page(url: str, params: Optional[dict] = None) -> Optional[str]:
    """واکشی یک صفحه با تلاش مجدد در صورت خطا."""
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 200:
                return resp.text
            print(f"  [!] وضعیت غیرمنتظره {resp.status_code} برای {resp.url}", file=sys.stderr)
            if resp.status_code in (403, 429):
                # احتمالاً بلاک موقت / کپچا - کمی بیشتر صبر کن
                time.sleep(8 + attempt * 5)
                continue
        except requests.RequestException as e:
            print(f"  [!] خطای شبکه: {e}", file=sys.stderr)
            time.sleep(3 + attempt * 3)
    return None


def extract_next_data(html: str) -> Optional[dict]:
    """
    بسیاری از سایت‌های ساخته‌شده با Next.js داده‌های صفحه را در یک
    تگ <script id="__NEXT_DATA__"> به‌صورت JSON قرار می‌دهند.
    این روش پایدارتر از پارس کردن HTML آگهی‌هاست.
    """
    soup = BeautifulSoup(html, "lxml")
    tag = soup.find("script", id="__NEXT_DATA__")
    if not tag or not tag.string:
        return None
    try:
        return json.loads(tag.string)
    except json.JSONDecodeError:
        return None


def find_listings_in_json(data) -> List[dict]:
    """
    جستجوی بازگشتی در ساختار JSON برای پیدا کردن لیستی از آگهی‌ها.
    چون ساختار دقیق __NEXT_DATA__ ممکن است در طول زمان تغییر کند،
    به‌جای مسیر ثابت، دنبال آرایه‌هایی می‌گردیم که شبیه لیست آگهی‌اند
    (هر آیتم دارای فیلدهایی مثل title و id/slug باشد).
    """
    found = []

    def looks_like_listing(item):
        if not isinstance(item, dict):
            return False
        keys = {k.lower() for k in item.keys()}
        has_title = any(k in keys for k in ("title", "name"))
        has_id = any(k in keys for k in ("id", "slug", "token", "adid", "ad_id"))
        return has_title and has_id

    def walk(node):
        if isinstance(node, dict):
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            if node and all(looks_like_listing(x) for x in node[:3]) and len(node) > 1:
                found.append(node)
            for v in node:
                walk(v)

    walk(data)
    # طولانی‌ترین آرایه‌ی معتبر معمولاً همان لیست آگهی‌هاست
    if not found:
        return []
    return max(found, key=len)


def normalize_json_listing(item: dict) -> Optional[Listing]:
    def pick(*keys):
        for k in keys:
            if k in item and item[k]:
                return item[k]
            # جستجوی case-insensitive ساده
            for actual_key in item.keys():
                if actual_key.lower() == k.lower() and item[actual_key]:
                    return item[actual_key]
        return None

    title = pick("title", "name")
    if not title:
        return None

    price = pick("price", "priceText", "price_text")
    location = pick("cityTitle", "location", "district", "neighborhood", "cityName")
    slug_or_id = pick("slug", "token", "id", "adId", "ad_id")
    image = pick("image", "thumbnail", "cover", "photo")
    posted_at = pick("createdAt", "publishedAt", "date", "created_at")

    url = None
    if isinstance(slug_or_id, str) and slug_or_id.startswith("http"):
        url = slug_or_id
    elif slug_or_id:
        url = f"https://www.sheypoor.com/v/{slug_or_id}"

    return Listing(
        title=str(title).strip(),
        price=str(price).strip() if price else None,
        location=str(location).strip() if location else None,
        url=url,
        image=str(image) if image else None,
        posted_at=str(posted_at) if posted_at else None,
    )


def parse_listing_cards_fallback(html: str) -> List[Listing]:
    """
    روش پشتیبان: پارس مستقیم کارت‌های آگهی از HTML.
    ⚠️ سلکتورهای زیر حدسی/عمومی هستند و باید بعد از اجرا با Inspect
    مرورگر روی صفحه‌ی واقعی شیپور تأیید/اصلاح شوند.
    برای اصلاح: در مرورگر روی یک کارت آگهی راست‌کلیک -> Inspect،
    و کلاس/تگ واقعی عنوان، قیمت و لینک را در پایین جایگزین کنید.
    """
    soup = BeautifulSoup(html, "lxml")
    listings = []

    # حدس اول: تگ‌های <a> که به صفحه‌ی آگهی (/v/...) لینک می‌دهند
    candidate_links = soup.select('a[href*="/v/"]')

    seen_urls = set()
    for a in candidate_links:
        href = a.get("href", "")
        if not href or href in seen_urls:
            continue
        seen_urls.add(href)

        title_el = a.select_one("h2, h3, .title, [class*=title]") or a
        title = title_el.get_text(strip=True)
        if not title:
            continue

        price_el = a.select_one(".price, [class*=price]")
        price = price_el.get_text(strip=True) if price_el else None

        loc_el = a.select_one(".location, [class*=location], [class*=city]")
        location = loc_el.get_text(strip=True) if loc_el else None

        img_el = a.select_one("img")
        image = img_el.get("src") or img_el.get("data-src") if img_el else None

        url = href if href.startswith("http") else f"https://www.sheypoor.com{href}"

        listings.append(
            Listing(title=title, price=price, location=location, url=url, image=image, posted_at=None)
        )

    return listings


def scrape() -> List[Listing]:
    all_listings: List[Listing] = []
    seen_titles_urls = set()

    for page in range(1, MAX_PAGES + 1):
        print(f"[*] در حال واکشی صفحه {page} ...")
        html = fetch_page(BASE_URL, params={"page": page})
        if not html:
            print(f"  [!] واکشی صفحه {page} ناموفق بود؛ توقف.", file=sys.stderr)
            break

        page_listings: List[Listing] = []

        next_data = extract_next_data(html)
        if next_data:
            raw_items = find_listings_in_json(next_data)
            for item in raw_items:
                norm = normalize_json_listing(item)
                if norm:
                    page_listings.append(norm)

        if not page_listings:
            page_listings = parse_listing_cards_fallback(html)

        if not page_listings:
            print(f"  [!] هیچ آگهی‌ای در صفحه {page} پیدا نشد. احتمالاً پایان نتایج یا نیاز به اصلاح سلکتورها.")
            break

        new_count = 0
        for item in page_listings:
            key = item.url or item.title
            if key in seen_titles_urls:
                continue
            seen_titles_urls.add(key)
            all_listings.append(item)
            new_count += 1

        print(f"  -> {new_count} آگهی جدید (مجموع تاکنون: {len(all_listings)})")

        if new_count == 0:
            break

        time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))

    return all_listings


PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"


def _fa_to_en_digits(text: str) -> str:
    """تبدیل ارقام فارسی به انگلیسی برای پارس کردن راحت‌تر."""
    table = str.maketrans(PERSIAN_DIGITS, "0123456789")
    return text.translate(table)


def is_target_city(item: "Listing") -> bool:
    """
    بررسی می‌کند آیا آگهی واقعاً متعلق به شهر ساری است یا نه.
    چون بلوک JSON صفحه گاهی شامل «آگهی‌های مشابه» از شهرهای دیگر هم هست،
    این فیلتر صریح لازم است. فقط وقتی نام یک شهر *دیگر* صراحتاً دیده شود
    رد می‌شود (چون خودِ URL درخواست از قبل روی ساری اسکوپ شده است).
    """
    haystack = f"{item.location or ''} {item.title or ''}"
    if CITY_NAME in haystack:
        return True
    if any(city in haystack for city in OTHER_CITIES):
        return False
    return True  # نه ساری نه شهر دیگری ذکر نشده -> با اعتماد به اسکوپ URL قبول می‌شود


def parse_relative_time_to_date(posted_at: Optional[str], now: Optional[datetime] = None) -> Optional[datetime]:
    """
    تخمین تاریخ/ساعت واقعی آگهی از روی برچسب زمانی نسبی (مثل «۳ ساعت پیش»).
    این مقدار برای فیلتر دقیق بازه‌ی زمانی در وب‌سایت استفاده می‌شود.
    """
    if not posted_at:
        return None
    now = now or datetime.now()
    text = _fa_to_en_digits(posted_at).replace("\u200c", " ").strip()

    if any(kw in text for kw in ["لحظ", "هم‌اکنون", "هم اکنون", "اکنون"]):
        return now
    if "امروز" in text:
        return now - timedelta(hours=6)
    if "دیروز" in text:
        return now - timedelta(hours=24)

    m = re.search(r"(\d+)\s*دقیقه", text)
    if m:
        return now - timedelta(minutes=int(m.group(1)))

    m = re.search(r"(\d+)\s*ساعت", text)
    if m:
        return now - timedelta(hours=int(m.group(1)))

    m = re.search(r"(\d+)\s*روز", text)
    if m:
        return now - timedelta(days=int(m.group(1)))

    m = re.search(r"(\d+)\s*هفته", text)
    if m:
        return now - timedelta(weeks=int(m.group(1)))

    m = re.search(r"(\d+)\s*ماه", text)
    if m:
        return now - timedelta(days=int(m.group(1)) * 30)

    m = re.search(r"(\d+)\s*سال", text)
    if m:
        return now - timedelta(days=int(m.group(1)) * 365)

    return None


def is_posted_within_24h(posted_at: Optional[str]) -> bool:
    """
    بررسی می‌کند که آیا برچسب زمانی نسبی آگهی (مثل «امروز»، «دیروز»،
    «۳ ساعت پیش»، «۲ روز پیش») در محدوده‌ی «همان روز تا روز قبل»
    (یعنی حدود ۲۴ ساعت اخیر) قرار دارد یا نه.

    قوانین:
      - «چند لحظه پیش» / «هم‌اکنون» / «امروز» / دقیقه‌ها / ساعت‌های تا ۲۴ -> بله
      - «دیروز» یا «۱ روز پیش» -> بله (چون کاربر خواسته «تا روز قبل» را هم شامل شود)
      - «۲ روز پیش» یا بیشتر -> خیر
      - برچسب ناشناس/تاریخ کامل که نتوانیم پارس کنیم -> برای احتیاط خیر
        (تا آگهی‌های قدیمی اشتباهی وارد نتیجه نشوند)
    """
    if not posted_at:
        return False

    text = _fa_to_en_digits(posted_at).strip()
    text = text.replace("\u200c", " ")  # نیم‌فاصله را به فاصله تبدیل کن

    # موارد «همین حالا / چند لحظه پیش / امروز»
    if any(kw in text for kw in ["لحظ", "هم‌اکنون", "هم اکنون", "امروز", "اکنون"]):
        return True

    # «دیروز»
    if "دیروز" in text:
        return True

    # الگوی «X دقیقه پیش»
    m = re.search(r"(\d+)\s*دقیقه", text)
    if m:
        return True  # دقیقه‌ها همیشه داخل ۲۴ ساعت‌اند

    # الگوی «X ساعت پیش»
    m = re.search(r"(\d+)\s*ساعت", text)
    if m:
        hours = int(m.group(1))
        return hours <= 24

    # الگوی «X روز پیش»
    m = re.search(r"(\d+)\s*روز", text)
    if m:
        days = int(m.group(1))
        return days <= 1

    # الگوی «X هفته / ماه / سال پیش» -> قطعاً قدیمی‌تر از ۲۴ ساعت
    if any(kw in text for kw in ["هفته", "ماه", "سال"]):
        return False

    # برچسب ناشناس (مثلاً یک تاریخ کامل) -> برای احتیاط رد می‌شود
    print(f"    [?] برچسب زمانی ناشناس نادیده گرفته شد: «{posted_at}»", file=sys.stderr)
    return False


def filter_by_recent(listings: List["Listing"]) -> List["Listing"]:
    """فقط آگهی‌های ثبت‌شده در ۲۴ ساعت اخیر (بر اساس برچسب زمانی سایت) را نگه می‌دارد."""
    return [l for l in listings if is_posted_within_24h(l.posted_at)]


def has_advisor_marker(detail_html: str) -> bool:
    """
    بررسی می‌کند که آیا در صفحه‌ی جزئیات آگهی، بخش «مشاور این آگهی»
    وجود دارد یا نه. این بخش یعنی آگهی توسط مشاور املاک ثبت شده است.
    از جستجوی متنی ساده استفاده می‌کنیم تا وابسته به کلاس/ساختار CSS
    خاصی نباشیم (که ممکن است در طول زمان تغییر کند).
    """
    if not detail_html:
        return False
    # نرمال‌سازی فاصله‌ها (نیم‌فاصله / space های مختلف) قبل از جستجو
    normalized = detail_html.replace("\u200c", " ")
    marker_normalized = ADVISOR_MARKER_TEXT.replace("\u200c", " ")
    return marker_normalized in normalized


def check_listings_against_detail_pages(listings: List[Listing]) -> List[Listing]:
    """
    برای هر آگهی، وارد صفحه‌ی جزئیاتش می‌شود و اگر بخش «مشاور این آگهی»
    را داشته باشد، آن را حذف می‌کند. فقط آگهی‌هایی که این بخش را
    ندارند (احتمالاً ثبت مستقیم توسط مالک) باقی می‌مانند.

    توجه: اگر واکشی صفحه‌ی جزئیات شکست بخورد، آگهی به‌صورت فیل‌کلوز
    (fail-closed) حذف می‌شود تا هیچ آگهی مشاورداری اشتباهاً از این فیلتر
    عبور نکند.
    """
    kept: List[Listing] = []
    total = min(len(listings), MAX_DETAIL_CHECKS)
    failed_checks = [0]  # لیست تک‌عضوی برای mutable closure

    if len(listings) > MAX_DETAIL_CHECKS:
        print(
            f"[!] تعداد آگهی‌ها ({len(listings)}) بیشتر از سقف بررسی جزئیات "
            f"({MAX_DETAIL_CHECKS}) است؛ فقط {MAX_DETAIL_CHECKS} آگهی اول بررسی می‌شود. "
            f"برای تغییر این سقف، مقدار MAX_DETAIL_CHECKS را در بالای فایل تغییر دهید."
        )

    for idx, item in enumerate(listings[:total], start=1):
        if not item.url:
            # بدون لینک نمی‌توان صفحه‌ی جزئیات را چک کرد؛ برای احتیاط نگه می‌داریم
            kept.append(item)
            continue

        print(f"  [{idx}/{total}] بررسی: {item.title[:40]}...")
        detail_html = fetch_page(item.url)

        if detail_html is None:
            # فیل‌کلوز: اگر نتوانستیم صفحه‌ی جزئیات را بررسی کنیم، برای
            # اطمینان از رعایت دقیق فیلتر «بدون مشاور»، آگهی حذف می‌شود
            # (نه نگه‌داری با حدس خوش‌بینانه).
            print(f"    [!] واکشی صفحه‌ی جزئیات ناموفق بود؛ برای احتیاط این آگهی حذف می‌شود.")
            failed_checks[0] += 1
        elif has_advisor_marker(detail_html):
            print(f"    -> حذف شد (دارای «{ADVISOR_MARKER_TEXT}»)")
        else:
            kept.append(item)

        time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))

    if failed_checks[0] > 0:
        print(
            f"  [!] {failed_checks[0]} آگهی به‌دلیل شکست در واکشی صفحه‌ی جزئیات "
            f"(برای احتیاط) حذف شدند."
        )

    return kept


def save_web_json(listings: List[Listing]):
    """
    ساخت فایل JSON مخصوص وب‌سایت: شامل زمان تولید گزارش و برای هر آگهی،
    هم برچسب زمانی خام (posted_at) و هم تخمین تاریخ دقیق (estimated_posted_at)
    که سایت روی Vercel از آن برای فیلتر بازه‌ی زمانی سمت مرورگر استفاده می‌کند.
    """
    now = datetime.now()
    web_listings = []
    for l in listings:
        estimated = parse_relative_time_to_date(l.posted_at, now)
        web_listings.append(
            {
                **asdict(l),
                "estimated_posted_at": estimated.isoformat() if estimated else None,
            }
        )

    payload = {
        "generated_at": now.isoformat(),
        "city": CITY_NAME,
        "province": PROVINCE_NAME,
        "count": len(web_listings),
        "listings": web_listings,
    }

    with open(OUTPUT_WEB_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print(f"    - {OUTPUT_WEB_JSON}  (فایل مخصوص وب‌سایت)")
    return payload


def publish_to_git():
    """
    اگر GIT_REPO_DIR تنظیم شده باشد، فایل OUTPUT_WEB_JSON را داخل آن ریپو
    کپی کرده و commit + push می‌کند تا وب‌سایت روی Vercel نسخه‌ی جدید را
    از GitHub بخواند. اگر GIT_REPO_DIR تنظیم نشده باشد، این مرحله رد می‌شود.
    """
    if not GIT_REPO_DIR:
        print("  [i] GIT_REPO_DIR تنظیم نشده؛ مرحله‌ی انتشار به گیت‌هاب رد شد.")
        return

    import shutil
    import os

    dest_path = os.path.join(GIT_REPO_DIR, GIT_DATA_FILENAME)
    try:
        shutil.copyfile(OUTPUT_WEB_JSON, dest_path)
        subprocess.run(["git", "-C", GIT_REPO_DIR, "add", GIT_DATA_FILENAME], check=True)
        commit_msg = f"update listings {datetime.now().isoformat(timespec='minutes')}"
        result = subprocess.run(
            ["git", "-C", GIT_REPO_DIR, "commit", "-m", commit_msg],
            capture_output=True, text=True,
        )
        if result.returncode != 0 and "nothing to commit" not in result.stdout:
            print(f"  [!] خطا در commit: {result.stdout}\n{result.stderr}", file=sys.stderr)
            return
        subprocess.run(["git", "-C", GIT_REPO_DIR, "push"], check=True)
        print("  [+] با موفقیت به گیت‌هاب پوش شد.")
    except subprocess.CalledProcessError as e:
        print(f"  [!] خطا در انتشار به گیت‌هاب: {e}", file=sys.stderr)
    except Exception as e:
        print(f"  [!] خطای غیرمنتظره در انتشار به گیت‌هاب: {e}", file=sys.stderr)


def save_outputs(listings: List[Listing]):
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["عنوان", "قیمت", "موقعیت", "لینک", "تصویر", "تاریخ ثبت"])
        for l in listings:
            writer.writerow([l.title, l.price, l.location, l.url, l.image, l.posted_at])

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump([asdict(l) for l in listings], f, ensure_ascii=False, indent=2)

    print(f"[+] {len(listings)} آگهی ذخیره شد در:")
    print(f"    - {OUTPUT_CSV}")
    print(f"    - {OUTPUT_JSON}")

    if PDF_AVAILABLE:
        try:
            build_pdf(
                [asdict(l) for l in listings],
                OUTPUT_PDF,
                title="آگهی‌های املاک ساری - شیپور",
                subtitle=f"حذف‌شده: آگهی‌های دارای بخش «{ADVISOR_MARKER_TEXT}»",
            )
            print(f"    - {OUTPUT_PDF}")
        except Exception as e:
            print(f"  [!] ساخت PDF ناموفق بود: {e}", file=sys.stderr)
    else:
        print("  [!] برای ساخت PDF، فایل pdf_report.py و پوشه‌ی fonts باید کنار این اسکریپت باشند.")

    save_web_json(listings)
    publish_to_git()


def filter_by_web_window(listings: List["Listing"]) -> List["Listing"]:
    """
    برای «خروجی وب»، به‌جای فیلتر ثابت ۲۴ ساعته، یک پنجره‌ی وسیع‌تر
    (WEB_EXPORT_WINDOW_HOURS ساعت، پیش‌فرض ۷ روز) جمع‌آوری می‌شود تا
    کاربر بتواند هر بازه‌ای داخل این محدوده را روی خود وب‌سایت انتخاب کند.
    """
    now = datetime.now()
    cutoff = now - timedelta(hours=WEB_EXPORT_WINDOW_HOURS)
    result = []
    for l in listings:
        estimated = parse_relative_time_to_date(l.posted_at, now)
        if estimated and estimated >= cutoff:
            result.append(l)
    return result


def main():
    print(f"=== استخراج آگهی‌های املاک | استان: {PROVINCE_NAME} | شهر: {CITY_NAME} ===")
    print(f"پنجره‌ی جمع‌آوری برای وب: تا {WEB_EXPORT_WINDOW_HOURS} ساعت اخیر")
    print(f"حذف آگهی‌هایی که در صفحه‌ی جزئیاتشان بخش '{ADVISOR_MARKER_TEXT}' دارند\n")

    print("--- مرحله ۱: گرفتن لیست آگهی‌ها ---")
    raw_listings = scrape()
    print(f"\n[*] مجموع آگهی‌های خام یافت‌شده: {len(raw_listings)}")

    if not raw_listings:
        print("[!] هیچ آگهی‌ای برای ذخیره وجود ندارد. اسکریپت یا سلکتورها را بررسی کنید.")
        return

    print(f"\n--- مرحله ۲: فیلتر شهر (فقط {CITY_NAME}) ---")
    city_filtered = [l for l in raw_listings if is_target_city(l)]
    removed_city = len(raw_listings) - len(city_filtered)
    print(f"[*] {removed_city} آگهی به‌دلیل تعلق به شهر دیگر حذف شد.")

    print(f"\n--- مرحله ۳: فیلتر بازه‌ی زمانی (تا {WEB_EXPORT_WINDOW_HOURS} ساعت اخیر) ---")
    recent_listings = filter_by_web_window(city_filtered)
    removed_old = len(city_filtered) - len(recent_listings)
    print(f"[*] {removed_old} آگهی قدیمی‌تر از بازه حذف شد.")
    print(f"[*] {len(recent_listings)} آگهی در بازه‌ی زمانی مورد نظر باقی ماند.\n")

    if not recent_listings:
        print("=" * 50)
        print("آگهی جدیدی بارگذاری نشد.")
        print("=" * 50)
        # حتی وقتی هیچ آگهی‌ای نیست، یک فایل وب خالی منتشر می‌کنیم تا سایت
        # بداند «آخرین بررسی» چه زمانی بوده و پیام مناسب نشان دهد.
        save_web_json([])
        publish_to_git()
        return

    print(f"--- مرحله ۴: بررسی صفحه‌ی جزئیات هر آگهی برای '{ADVISOR_MARKER_TEXT}' ---")
    clean_listings = check_listings_against_detail_pages(recent_listings)
    removed = len(recent_listings) - len(clean_listings)
    print(f"\n[*] {removed} آگهی به دلیل داشتن بخش '{ADVISOR_MARKER_TEXT}' (یا شکست در بررسی) حذف شد.")
    print(f"[*] {len(clean_listings)} آگهی نهایی (بدون مشاور، شهر درست) باقی ماند.\n")

    if clean_listings:
        save_outputs(clean_listings)
    else:
        print("=" * 50)
        print("آگهی جدیدی بارگذاری نشد.")
        print("=" * 50)
        save_web_json([])
        publish_to_git()


if __name__ == "__main__":
    main()
