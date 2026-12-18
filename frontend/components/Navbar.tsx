"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";
import { useEffect, useState } from "react";
import { fetchLiveStats } from "@/services/api";
import { LiveStats } from "@/types";

const NAV_LINKS = [
  { href: "/", label: "Home" },
  { href: "/chat", label: "Chat" },
  { href: "/about", label: "About" },
  { href: "/safety", label: "Safety" },
];

export function Navbar() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [stats, setStats] = useState<LiveStats | null>(null);

  useEffect(() => {
    let active = true;
    const refresh = () => {
      fetchLiveStats().then((data) => {
        if (active && data) setStats(data);
      });
    };
    refresh();
    const timer = setInterval(refresh, 15000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  function isLinkActive(href: string): boolean {
    if (href === "/safety") {
      return (
        pathname === "/safety" ||
        pathname === "/guidelines" ||
        pathname === "/privacy"
      );
    }
    return pathname === href;
  }

  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-[#080a0f]/85 backdrop-blur-md">
      <div className="mx-auto flex h-14 max-w-5xl items-center justify-between px-4">
        <Link
          href="/"
          className="flex items-center gap-2.5 text-slate-100 hover:opacity-90 transition-opacity"
        >
          <Image
            src="/brand-logo.png"
            alt="MECognito logo"
            width={40}
            height={32}
            priority
            className="h-8 w-auto object-contain"
          />
          <span className="font-bold tracking-tight text-lg">
            <span className="text-[#7543f5]">MEC</span>
            <span className="text-white">ognito</span>
          </span>
        </Link>

        <div className="flex items-center gap-3">
          {stats !== null && (
            <span
              title={`${stats.active_users} active users (${stats.in_chat_users} chatting, ${stats.waiting_users} waiting)`}
              className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-500/10 px-2.5 py-1 text-xs font-medium text-emerald-300"
            >
              <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
              <span>{stats.active_users} active</span>
            </span>
          )}

          <nav className="hidden md:flex items-center gap-1">
            {NAV_LINKS.map((link) => {
              const active = isLinkActive(link.href);
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  className={`rounded-lg px-3 py-1.5 text-sm transition-colors ${
                    active
                      ? "bg-white/10 text-white font-medium"
                      : "text-slate-400 hover:text-slate-100 hover:bg-white/5"
                  }`}
                >
                  {link.label}
                </Link>
              );
            })}
          </nav>

          <button
            type="button"
            onClick={() => setOpen((prev) => !prev)}
            aria-label="Toggle navigation"
            className="md:hidden rounded-lg p-2 text-slate-300 hover:bg-white/10"
          >
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {open && (
        <nav className="md:hidden border-t border-white/10 bg-[#0d1018] px-4 py-3 flex flex-col gap-1">
          {NAV_LINKS.map((link) => {
            const active = isLinkActive(link.href);
            return (
              <Link
                key={link.href}
                href={link.href}
                onClick={() => setOpen(false)}
                className={`rounded-lg px-3 py-2 text-sm transition-colors ${
                  active
                    ? "bg-indigo-500/20 text-indigo-200 font-medium"
                    : "text-slate-300 hover:bg-white/5"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>
      )}
    </header>
  );
}
