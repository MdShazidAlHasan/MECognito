import { GuestProfile, LiveStats, PollData } from "@/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export const WS_CHAT_URL = `${API_BASE_URL.replace(/^http/, "ws")}/ws/chat`;

const LOCAL_PREVIEW_STORAGE_KEY = "mecognito_preview_profile";
const SESSION_TOKEN_STORAGE_KEY = "mecognito_session_token";

const SAMPLE_NAMES = [
  "Spicy Fuchka #4821",
  "Garam Shingara #1937",
  "Mishti Roshogolla #7412",
  "Bhuna Begun #3054",
];

const SAMPLE_AVATARS = ["🍛", "🥟", "🍮", "🍆", "🌶️"];

export function getStoredSessionToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.sessionStorage.getItem(SESSION_TOKEN_STORAGE_KEY);
}

export function setStoredSessionToken(token: string | null | undefined): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.sessionStorage.setItem(SESSION_TOKEN_STORAGE_KEY, token);
  } else {
    window.sessionStorage.removeItem(SESSION_TOKEN_STORAGE_KEY);
  }
}

export function clearStoredSessionToken(): void {
  setStoredSessionToken(null);
}

export function getWebSocketChatUrl(): string {
  const token = getStoredSessionToken();
  if (!token) return WS_CHAT_URL;
  return `${WS_CHAT_URL}?token=${encodeURIComponent(token)}`;
}

function authHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extra ?? {}) };
  const token = getStoredSessionToken();
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }
  return headers;
}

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
      headers: authHeaders(),
    });
    if (!res.ok) {
      throw new Error(`Session error: ${res.status}`);
    }
    const profile = (await res.json()) as GuestProfile;
    if (profile.session_token) {
      setStoredSessionToken(profile.session_token);
    }
    return profile;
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
    let res = await fetch(`${API_BASE_URL}/api/guest/profile`, {
      method: "PATCH",
      credentials: "include",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(patch),
    });

    if (res.status === 401) {
      clearStoredSessionToken();
      await ensureGuestSession();
      res = await fetch(`${API_BASE_URL}/api/guest/profile`, {
        method: "PATCH",
        credentials: "include",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify(patch),
      });
    }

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
      headers: authHeaders({ "Content-Type": "application/json" }),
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
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(payload),
    });
    return res.ok;
  } catch {
    return true;
  }
}

export async function fetchLiveStats(): Promise<LiveStats | null> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/stats`, {
      method: "GET",
      credentials: "include",
      headers: authHeaders(),
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as LiveStats;
  } catch {
    return null;
  }
}

export async function fetchRandomPoll(excludeId?: number): Promise<PollData | null> {
  try {
    const url =
      excludeId !== undefined
        ? `${API_BASE_URL}/api/polls/random?exclude_id=${excludeId}`
        : `${API_BASE_URL}/api/polls/random`;
    const res = await fetch(url, {
      method: "GET",
      credentials: "include",
      headers: authHeaders(),
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as PollData;
  } catch {
    return null;
  }
}

export async function voteOnPoll(
  pollId: number,
  choice: "A" | "B"
): Promise<PollData | null> {
  try {
    if (!getStoredSessionToken()) {
      await ensureGuestSession();
    }
    let res = await fetch(`${API_BASE_URL}/api/polls/${pollId}/vote`, {
      method: "POST",
      credentials: "include",
      headers: authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ choice }),
    });

    if (res.status === 401) {
      clearStoredSessionToken();
      await ensureGuestSession();
      res = await fetch(`${API_BASE_URL}/api/polls/${pollId}/vote`, {
        method: "POST",
        credentials: "include",
        headers: authHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ choice }),
      });
    }

    if (!res.ok) return null;
    return (await res.json()) as PollData;
  } catch {
    return null;
  }
}
