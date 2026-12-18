export interface GuestProfile {
  session_id: string;
  anonymous_name: string;
  avatar: string;
  department: string | null;
  batch: string | null;
  interests: string[];
  created_at: string;
  expires_at: string;
  session_token?: string | null;
  isLocalPreview?: boolean;
}

export interface PartnerInfo {
  session_id: string;
  anonymous_name: string;
  avatar: string;
  department: string | null;
  batch: string | null;
  shared_interests: string[];
}

export type MatchStatus =
  | "idle"
  | "searching"
  | "connected"
  | "partner_left"
  | "disconnected";

export interface ChatMessage {
  id: string;
  sender: "me" | "stranger" | "system";
  content: string;
  timestamp: string;
}

export type ChatServerEvent =
  | {
      event: "connection_status";
      status: "connected";
      session_id: string;
      anonymous_name: string;
    }
  | { event: "pong" }
  | { event: "queue_joined"; waiting_count: number }
  | { event: "queue_left" }
  | {
      event: "matched";
      conversation_id: string;
      partner: PartnerInfo;
    }
  | {
      event: "message";
      id: string;
      conversation_id: string;
      sender_session_id: string;
      content: string;
      timestamp: string;
    }
  | { event: "typing"; is_typing: boolean }
  | { event: "poll"; id: string; conversation_id: string; poll: PollData }
  | {
      event: "poll_update";
      conversation_id: string;
      poll_id: number;
      votes_a: number;
      votes_b: number;
      total_votes: number;
    }
  | { event: "partner_left"; conversation_id: string; reason: string }
  | { event: "chat_ended"; conversation_id: string; reason: string }
  | { event: "error"; message: string };

export const AVAILABLE_INTERESTS = [
  "Technology",
  "Music",
  "Gaming",
  "Movies",
  "Coding",
  "Campus Life",
  "Books",
  "Late Night Talks",
] as const;

export const MEC_DEPARTMENTS = [
  "CSE",
  "EEE",
  "Civil (CE)",
  "Mechanical (ME)",
  "Other / Prefer not to say",
] as const;

export interface LiveStats {
  active_users: number;
  in_chat_users: number;
  waiting_users: number;
}

export interface PollData {
  id: number;
  category: string;
  question: string;
  option_a: string;
  option_b: string;
  votes_a: number;
  votes_b: number;
  total_votes: number;
  user_choice: "A" | "B" | null;
}

export interface StarterQuestion {
  id: number;
  category: string;
  question: string;
}

export type ChatFeedItem =
  | { kind: "message"; id: string; message: ChatMessage }
  | { kind: "poll"; id: string; poll: PollData };
