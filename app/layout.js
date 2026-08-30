import "./globals.css";

export const metadata = {
  title: "آگهی‌های املاک ساری | شیپور",
  description: "استخراج آگهی‌های املاک ساری از شیپور با فیلتر بازه‌ی زمانی و حذف آگهی‌های مشاور",
};

export default function RootLayout({ children }) {
  return (
    <html lang="fa" dir="rtl" className="h-full">
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
