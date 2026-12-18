"use client";

import { ArrowRight, Lock, ShieldCheck, Sparkles, Users } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AnonymousAvatar } from "@/components/AnonymousAvatar";
import { InterestSelector } from "@/components/InterestSelector";
import { RandomPollCard } from "@/components/RandomPollCard";
import {
  ensureGuestSession,
  fetchLiveStats,
  updateGuestProfile,
} from "@/services/api";
import { GuestProfile, LiveStats } from "@/types";

export default function HomePage() {
  const router = useRouter();
  const [profile, setProfile] = useState<GuestProfile | null>(null);
  const [stats, setStats] = useState<LiveStats | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;
    ensureGuestSession().then((data) => {
      if (active) {
        setProfile(data);
        fetchLiveStats().then((live) => {
          if (active && live) setStats(live);
        });
      }
    });
    const timer = setInterval(() => {
      fetchLiveStats().then((live) => {
        if (active && live) setStats(live);
      });
    }, 15000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  function handleToggleInterest(interest: string) {
    if (!profile) return;
    const exists = profile.interests.includes(interest);
    const nextInterests = exists
      ? profile.interests.filter((item) => item !== interest)
      : [...profile.interests, interest];
    setProfile({ ...profile, interests: nextInterests });
  }

  function handleDepartmentChange(department: string | null) {
    if (!profile) return;
    setProfile({ ...profile, department });
  }

  function handleBatchChange(batch: string | null) {
    if (!profile) return;
    setProfile({ ...profile, batch });
  }

  async function handleFindStranger() {
    if (!profile) return;
    setSaving(true);
    await updateGuestProfile({
      interests: profile.interests,
      department: profile.department,
      batch: profile.batch,
    });
    setSaving(false);
    router.push("/chat?auto=1");
  }

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-1 flex-col justify-center px-4 py-10 sm:py-14">
      <div className="grid gap-8 lg:grid-cols-[1.05fr_0.95fr] lg:items-center">
        {/* Left Hero */}
        <div className="space-y-6">
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center gap-2 rounded-full border border-indigo-400/25 bg-indigo-500/10 px-3 py-1 text-xs font-medium text-indigo-200">
              <Sparkles className="h-3.5 w-3.5" />
              Built for the MEC community · No sign-up required
            </div>
            {stats !== null && (
              <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
                <Users className="h-3.5 w-3.5" />
                <span>
                  {stats.active_users} active now
                  {stats.waiting_users > 0 ? ` · ${stats.waiting_users} waiting` : ""}
                </span>
              </div>
            )}
          </div>

          <div className="space-y-3">
            <h1 className="text-4xl font-bold tracking-tight text-white sm:text-5xl">
              Stay unknown.
              <span className="block bg-gradient-to-r from-indigo-300 via-sky-300 to-emerald-300 bg-clip-text text-transparent">
                Feel connected.
              </span>
            </h1>
            <p className="max-w-lg text-sm leading-relaxed text-slate-400 sm:text-base">
              Talk 1-on-1 in real time with a random stranger. Pick up a
              temporary anonymous identity, share your interests, and start a
              conversation in seconds.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs text-slate-300 sm:max-w-md">
            <div className="rounded-xl border border-white/10 bg-[#0e121c] p-3">
              <Lock className="mb-1.5 h-4 w-4 text-indigo-300" />
              <div className="font-medium text-white">Zero Login</div>
              <div className="mt-0.5 text-slate-400">
                Temporary guest session only.
              </div>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#0e121c] p-3">
              <ShieldCheck className="mb-1.5 h-4 w-4 text-emerald-300" />
              <div className="font-medium text-white">User-Controlled</div>
              <div className="mt-0.5 text-slate-400">
                Next, disconnect, or block anytime.
              </div>
            </div>
          </div>
        </div>

        {/* Right Identity & Matchmaking Card */}
        <div className="rounded-3xl border border-white/10 bg-[#0f131f] p-6 shadow-2xl">
          <div className="flex items-center gap-3.5 border-b border-white/10 pb-5">
            <AnonymousAvatar avatar={profile?.avatar ?? "🦉"} size="md" />
            <div className="min-w-0 flex-1">
              <div className="text-xs uppercase tracking-wider text-slate-400">
                Your temporary identity
              </div>
              <div className="truncate text-base font-semibold text-white">
                {profile ? profile.anonymous_name : "Generating identity..."}
              </div>
            </div>
            {profile?.isLocalPreview && (
              <span className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-slate-400">
                Preview
              </span>
            )}
          </div>

          <div className="mt-5">
            <InterestSelector
              selectedInterests={profile?.interests ?? []}
              department={profile?.department ?? null}
              batch={profile?.batch ?? null}
              onToggleInterest={handleToggleInterest}
              onDepartmentChange={handleDepartmentChange}
              onBatchChange={handleBatchChange}
            />
          </div>

          <button
            type="button"
            disabled={!profile || saving}
            onClick={handleFindStranger}
            className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3.5 text-sm font-semibold text-white shadow-lg shadow-indigo-600/25 transition-all hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <span>{saving ? "Preparing..." : "Find a Stranger"}</span>
            <ArrowRight className="h-4 w-4" />
          </button>

          <p className="mt-4 text-center text-[11px] leading-relaxed text-slate-500">
            By starting a chat, you agree to our{" "}
            <Link href="/safety" className="text-slate-300 underline">
              Safety &amp; Privacy
            </Link>{" "}
            terms. Campus info is self-reported and unverified.
          </p>
        </div>
      </div>

      {/* Random Campus Poll */}
      <div className="mt-8">
        <RandomPollCard />
      </div>
    </div>
  );
}
