"use client";

import { useState, useMemo, useEffect } from "react";
import { DATA_URL, STALE_AFTER_HOURS } from "@/lib/config";

function toLocalInputValue(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}

const PRESETS = [
  { label: "۲۴ ساعت اخیر", hours: 24 },
  { label: "۴۸ ساعت اخیر", hours: 48 },
  { label: "۳ روز اخیر", hours: 72 },
  { label: "یک هفته اخیر", hours: 168 },
];

function formatRelative(dateIso) {
  if (!dateIso) return "نامشخص";
  const diffMs = Date.now() - new Date(dateIso).getTime();
  const mins = Math.round(diffMs / 60000);
  if (mins < 1) return "همین الان";
  if (mins < 60) return `${mins} دقیقه پیش`;
  const hours = Math.round(mins / 60);
  if (hours < 24) return `${hours} ساعت پیش`;
  const days = Math.round(hours / 24);
  return `${days} روز پیش`;
}

export default function Home() {
  const now = useMemo(() => new Date(), []);
  const yesterday = useMemo(() => new Date(now.getTime() - 24 * 60 * 60 * 1000), [now]);

  const [fromValue, setFromValue] = useState(toLocalInputValue(yesterday));
  const [toValue, setToValue] = useState(toLocalInputValue(now));
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [data, setData] = useState(null); // { generated_at, listings: [...] }

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        // cache: "no-store" تا همیشه آخرین نسخه‌ی فایل از گیت‌هاب خوانده شود
        const res = await fetch(DATA_URL, { cache: "no-store" });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const json = await res.json();
        if (!cancelled) setData(json);
      } catch (err) {
        if (!cancelled) {
          setError(
            "دریافت داده از منبع (گیت‌هاب) ناموفق بود. مطمئن شوید آدرس NEXT_PUBLIC_DATA_URL درست تنظیم شده و اسکریپت حداقل یک‌بار اجرا و پوش شده است."
          );
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, []);

  function applyPreset(hours) {
    const to = new Date();
    const from = new Date(to.getTime() - hours * 60 * 60 * 1000);
    setFromValue(toLocalInputValue(from));
    setToValue(toLocalInputValue(to));
  }

  const filteredListings = useMemo(() => {
    if (!data?.listings) return [];
    const from = fromValue ? new Date(fromValue) : null;
    const to = toValue ? new Date(toValue) : null;
    return data.listings.filter((item) => {
      if (!item.estimated_posted_at) return false;
      const d = new Date(item.estimated_posted_at);
      if (from && d < from) return false;
      if (to && d > to) return false;
      return true;
    });
  }, [data, fromValue, toValue]);

  const isStale =
    data?.generated_at &&
    Date.now() - new Date(data.generated_at).getTime() > STALE_AFTER_HOURS * 60 * 60 * 1000;

  function downloadCsv() {
    if (!filteredListings.length) return;
    const header = ["عنوان", "قیمت", "موقعیت", "لینک", "تاریخ ثبت"];
    const rows = filteredListings.map((l) => [l.title, l.price, l.location, l.url, l.posted_at]);
    const csvContent =
      "\uFEFF" +
      [header, ...rows]
        .map((r) => r.map((cell) => `"${(cell ?? "").toString().replace(/"/g, '""')}"`).join(","))
        .join("\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "sheypoor_sari_real_estate.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <main className="flex-1 max-w-3xl mx-auto w-full px-4 py-10">
      <header className="mb-8 text-center">
        <h1 className="text-2xl md:text-3xl font-bold mb-2">
          آگهی‌های املاک ساری از شیپور
        </h1>
        <p className="text-sm text-white/60">
          بازه‌ی زمانی را انتخاب کن — فیلتر روی داده‌ی از پیش جمع‌آوری‌شده و آنی اعمال می‌شود.
        </p>
        {data?.generated_at && (
          <p className={`text-xs mt-2 ${isStale ? "text-amber-400" : "text-white/40"}`}>
            آخرین به‌روزرسانی داده: {formatRelative(data.generated_at)}
            {isStale && " — ممکن است اسکریپت روی کامپیوترتان مدتی اجرا نشده باشد"}
          </p>
        )}
      </header>

      <div className="bg-white/5 border border-white/10 rounded-2xl p-5 md:p-6 mb-8 space-y-5">
        <div>
          <p className="text-sm mb-2 text-white/70">میانبرهای بازه‌ی زمانی</p>
          <div className="flex flex-wrap gap-2">
            {PRESETS.map((p) => (
              <button
                key={p.hours}
                type="button"
                onClick={() => applyPreset(p.hours)}
                className="text-sm px-3 py-1.5 rounded-full bg-white/10 hover:bg-white/20 transition"
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <label className="flex flex-col gap-1.5 text-sm">
            از تاریخ/ساعت
            <input
              type="datetime-local"
              value={fromValue}
              onChange={(e) => setFromValue(e.target.value)}
              className="bg-white/10 border border-white/15 rounded-lg px-3 py-2 outline-none focus:border-white/40"
            />
          </label>
          <label className="flex flex-col gap-1.5 text-sm">
            تا تاریخ/ساعت
            <input
              type="datetime-local"
              value={toValue}
              onChange={(e) => setToValue(e.target.value)}
              className="bg-white/10 border border-white/15 rounded-lg px-3 py-2 outline-none focus:border-white/40"
            />
          </label>
        </div>
      </div>

      {loading && (
        <div className="text-center text-white/50 py-10">در حال بارگذاری داده...</div>
      )}

      {error && (
        <div className="bg-red-500/10 border border-red-500/30 text-red-300 rounded-xl p-4 mb-6 text-sm">
          {error}
        </div>
      )}

      {!loading && !error && data && (
        <section>
          {filteredListings.length === 0 ? (
            <div className="bg-white/5 border border-white/10 rounded-xl p-6 text-center text-white/70">
              آگهی جدیدی بارگذاری نشد.
            </div>
          ) : (
            <>
              <div className="flex items-center justify-between mb-4">
                <p className="text-sm text-white/60">{filteredListings.length} آگهی یافت شد</p>
                <button
                  onClick={downloadCsv}
                  className="text-sm px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 transition"
                >
                  دانلود CSV
                </button>
              </div>

              <div className="space-y-3">
                {filteredListings.map((item, i) => (
                  <a
                    key={item.url || i}
                    href={item.url || "#"}
                    target="_blank"
                    rel="noreferrer"
                    className="block bg-white/5 hover:bg-white/10 border border-white/10 rounded-xl p-4 transition"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <h3 className="font-bold text-base">{item.title}</h3>
                      {item.price && (
                        <span className="text-emerald-400 text-sm whitespace-nowrap">
                          {item.price}
                        </span>
                      )}
                    </div>
                    <div className="flex items-center justify-between mt-2 text-xs text-white/50">
                      <span>{item.location || "-"}</span>
                      <span>{item.posted_at || ""}</span>
                    </div>
                  </a>
                ))}
              </div>
            </>
          )}
        </section>
      )}

      <footer className="mt-12 text-center text-xs text-white/30">
        داده‌ها به‌صورت زمان‌بندی‌شده از سایت شیپور جمع‌آوری می‌شوند. استفاده مسئولیت شخصی شماست.
      </footer>
    </main>
  );
}
