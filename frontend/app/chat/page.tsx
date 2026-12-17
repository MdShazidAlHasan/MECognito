"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { ChatWindow } from "@/components/ChatWindow";
import { ensureGuestSession } from "@/services/api";
import { GuestProfile } from "@/types";

function ChatPageInner() {
  const searchParams = useSearchParams();
  const autoStart = searchParams.get("auto") === "1";
  const [profile, setProfile] = useState<GuestProfile | null>(null);

  useEffect(() => {
    let active = true;
    ensureGuestSession().then((data) => {
      if (active) setProfile(data);
    });
    return () => {
      active = false;
    };
  }, []);

  if (!profile) {
    return (
      <div className="flex flex-1 items-center justify-center p-4 text-sm text-slate-400">
        Loading your anonymous session...
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col px-3 py-3 sm:px-4 sm:py-4">
      <ChatWindow profile={profile} autoStart={autoStart} />
    </div>
  );
}

export default function ChatPage() {
  return (
    <Suspense
      fallback={
        <div className="flex flex-1 items-center justify-center p-4 text-sm text-slate-400">
          Preparing chat...
        </div>
      }
    >
      <ChatPageInner />
    </Suspense>
  );
}
