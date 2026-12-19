import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import { Navbar } from "@/components/Navbar";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "MECognito — Stay unknown. Feel connected.",
  description:
    "Anonymous, real-time 1-to-1 chat platform for the Mymensingh Engineering College community.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased dark`}
    >
      <body className="relative min-h-dvh flex flex-col bg-[#0b0c10] text-slate-100 selection:bg-[#ff3347]/30 selection:text-rose-100">
        <div
          aria-hidden="true"
          className="pointer-events-none fixed inset-0 -z-10 overflow-hidden"
        >
          <div className="absolute -top-28 -right-24 h-[440px] w-[440px] rounded-full bg-[#ff3347]/20 blur-[130px]" />
          <div className="absolute -bottom-32 right-[-6%] h-[480px] w-[560px] rounded-full bg-[#e11d48]/22 blur-[140px]" />
          <div className="absolute top-1/3 -left-32 h-[340px] w-[340px] rounded-full bg-white/[0.03] blur-[120px]" />
        </div>
        <Navbar />
        <main className="flex-1 flex flex-col">{children}</main>
      </body>
    </html>
  );
}
