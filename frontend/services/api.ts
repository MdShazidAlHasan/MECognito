import { GuestProfile } from "@/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export const WS_CHAT_URL = `${API_BASE_URL.replace(/^http/, "ws")}/ws/chat`;

const LOCAL_PREVIEW_STORAGE_KEY = "mecognito_preview_profile";

const SAMPLE_NAMES = [
  "Spicy Fuchka #4821",
  "Garam Shingara #1937",
  "Mishti Roshogolla #7412",
  "Bhuna Begun #3054",
];

const SAMPLE_AVATARS = ["🍛", "🥟", "🍮", "🍆", "🌶️"];

function createLocalPreviewProfile(): GuestProfile {
  if (typeof window !== "undefined") {
    const cached = window.sessionStorage.getItem(LOCAL_PREVIEW_STORAGE_KEY);
    if (cached) {
      try {
        return JSON.parse(cached) as GuestProfile;
      } catch {
        // Ignore malformed cache
      }
    }
  }

  const index = Math.floor(Math.random() * SAMPLE_NAMES.length);
  const now = new Date();
  const expires = new Date(now.getTime() + 24 * 60 * 60 * 1000);

  const profile: GuestProfile = {
    session_id: `preview_${Math.random().toString(36).slice(2, 10)}`,
    anonymous_name: SAMPLE_NAMES[index],
    avatar: SAMPLE_AVATARS[index % SAMPLE_AVATARS.length],
    department: null,
    batch: null,
    interests: ["Technology", "Campus Life"],
    created_at: now.toISOString(),
    expires_at: expires.toISOString(),
    isLocalPreview: true,
  };

  if (typeof window !== "undefined") {
    window.sessionStorage.setItem(
      LOCAL_PREVIEW_STORAGE_KEY,
      JSON.stringify(profile)
    );
  }
  return profile;
}

export async function ensureGuestSession(): Promise<GuestProfile> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/guest/session`, {
      method: "POST",
      credentials: "include",
    });
    if (!res.ok) {
      throw new Error(`Session error: ${res.status}`);
    }
    return (await res.json()) as GuestProfile;
  } catch {
    return createLocalPreviewProfile();
  }
}

export async function updateGuestProfile(patch: {
  department?: string | null;
  batch?: string | null;
  interests?: string[];
}): Promise<GuestProfile> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/guest/profile`, {
      method: "PATCH",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patch),
    });
    if (!res.ok) {
      throw new Error(`Profile update error: ${res.status}`);
    }
    return (await res.json()) as GuestProfile;
  } catch {
    const current = createLocalPreviewProfile();
    const updated: GuestProfile = {
      ...current,
      department:
        patch.department !== undefined ? patch.department : current.department,
      batch: patch.batch !== undefined ? patch.batch : current.batch,
      interests:
        patch.interests !== undefined ? patch.interests : current.interests,
      isLocalPreview: true,
    };
    if (typeof window !== "undefined") {
      window.sessionStorage.setItem(
        LOCAL_PREVIEW_STORAGE_KEY,
        JSON.stringify(updated)
      );
    }
    return updated;
  }
}

export async function submitBlock(blockedSessionId: string): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/block`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ blocked_session_id: blockedSessionId }),
    });
    return res.ok;
  } catch {
    return true;
  }
}

export async function submitReport(payload: {
  reported_session_id: string;
  conversation_id?: string | null;
  reason: string;
  description?: string;
}): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/reports`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    return res.ok;
  } catch {
    return true;
  }
}
