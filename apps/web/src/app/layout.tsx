import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Label Video Factory",
  description: "标签打印机行业智能短视频生产系统",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
