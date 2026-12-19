"use client";

import {
  AlertTriangle,
  Ban,
  Dices,
  Lightbulb,
  Loader2,
  LogOut,
  RefreshCw,
  Search,
  Send,
  ShieldAlert,
  Sparkles,
  WifiOff,
  X,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { censorMessage } from "@/data/profanity";
import { getRandomStarterQuestion } from "@/data/prompts";
import {
  clearStoredSessionToken,
  ensureGuestSession,
  getStoredSessionToken,
  getWebSocketChatUrl,
  submitBlock,
  submitReport,
} from "@/services/api";
import {
  ChatFeedItem,
  ChatMessage,
  ChatServerEvent,
  GuestProfile,
  MatchStatus,
  PartnerInfo,
  PollData,
  StarterQuestion,
} from "@/types";
import { AnonymousAvatar } from "./AnonymousAvatar";
import { ChatInput } from "./ChatInput";
import { MessageBubble } from "./MessageBubble";
import { RandomPollCard } from "./RandomPollCard";

interface ChatWindowProps {
  profile: GuestProfile;
  autoStart?: boolean;
}

type WsState = "connecting" | "open" | "closed";

function formatTimestamp(iso?: string): string {
  const date = iso ? new Date(iso) : new Date();
  if (Number.isNaN(date.getTime())) {
    return new Date().toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });
  }
  return date.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function ChatWindow({ profile, autoStart = false }: ChatWindowProps) {
  const router = useRouter();
  const [status, setStatus] = useState<MatchStatus>(
    autoStart ? "searching" : "idle"
  );
  const [wsState, setWsState] = useState<WsState>("connecting");
  const [wsEpoch, setWsEpoch] = useState(0);
  const [waitingCount, setWaitingCount] = useState<number | null>(null);
  const [partner, setPartner] = useState<PartnerInfo | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [feedItems, setFeedItems] = useState<ChatFeedItem[]>([]);
  const [strangerTyping, setStrangerTyping] = useState(false);
  const [partnerBlocked, setPartnerBlocked] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [reportReason, setReportReason] = useState("Spam or advertising");
  const [reportNote, setReportNote] = useState("");
  const [feedbackBanner, setFeedbackBanner] = useState<string | null>(null);
  const [draftText, setDraftText] = useState("");
  const [suggestedPrompt, setSuggestedPrompt] = useState<StarterQuestion>(() =>
    getRandomStarterQuestion()
  );
  const [promptOpen, setPromptOpen] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const pendingAutoJoinRef = useRef(autoStart);
  const statusRef = useRef<MatchStatus>(status);
  const strangerTypingTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const outboundTypingIdleRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastTypingSentRef = useRef<number>(0);
  const feedEndRef = useRef<HTMLDivElement | null>(null);

  const appendChatMessage = useCallback((message: ChatMessage) => {
    setFeedItems((prev) => [
      ...prev,
      { kind: "message", id: message.id, message },
    ]);
  }, []);

  const handlePollVoteUpdated = useCallback((updated: PollData) => {
    setFeedItems((prev) =>
      prev.map((item) =>
        item.kind === "poll" && item.poll.id === updated.id
          ? { ...item, poll: updated }
          : item
      )
    );
  }, []);

  const appendSystemMessage = useCallback((id: string, content: string) => {
    const message: ChatMessage = {
      id,
      sender: "system",
      content,
      timestamp: formatTimestamp(),
    };
    setFeedItems((prev) => [...prev, { kind: "message", id, message }]);
  }, []);

  useEffect(() => {
    statusRef.current = status;
  }, [status]);

  const clearTypingTimers = useCallback(() => {
    if (strangerTypingTimerRef.current) {
      clearTimeout(strangerTypingTimerRef.current);
      strangerTypingTimerRef.current = null;
    }
    if (outboundTypingIdleRef.current) {
      clearTimeout(outboundTypingIdleRef.current);
      outboundTypingIdleRef.current = null;
    }
  }, []);

  const sendEvent = useCallback((payload: Record<string, unknown>): boolean => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      return false;
    }
    ws.send(JSON.stringify(payload));
    return true;
  }, []);

  useEffect(() => {
    let cancelled = false;
    let pingTimer: ReturnType<typeof setInterval> | null = null;
    let socket: WebSocket | null = null;

    async function connect() {
      // Establish or refresh token session (needed for cross-domain WebSocket auth)
      if (profile.isLocalPreview || !getStoredSessionToken()) {
        await ensureGuestSession();
      }
      if (cancelled) return;

      socket = new WebSocket(getWebSocketChatUrl());
      wsRef.current = socket;

      socket.onopen = () => {
        if (cancelled) return;
        setWsState("open");
        setFeedbackBanner(null);
        pingTimer = setInterval(() => {
          if (socket?.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ event: "ping" }));
          }
        }, 25000);
      };

      socket.onmessage = (raw) => {
        if (cancelled) return;
        let data: ChatServerEvent;
        try {
          data = JSON.parse(raw.data) as ChatServerEvent;
        } catch {
          return;
        }

        switch (data.event) {
          case "connection_status": {
            if (pendingAutoJoinRef.current) {
              pendingAutoJoinRef.current = false;
              socket?.send(JSON.stringify({ event: "join_queue" }));
              setStatus("searching");
            }
            break;
          }
          case "queue_joined": {
            setStatus("searching");
            setWaitingCount(data.waiting_count);
            break;
          }
          case "queue_left": {
            setWaitingCount(null);
            if (statusRef.current === "searching") {
              setStatus("idle");
            }
            break;
          }
          case "matched": {
            clearTypingTimers();
            setWaitingCount(null);
            setPartner(data.partner);
            setConversationId(data.conversation_id);
            setPartnerBlocked(false);
            setStrangerTyping(false);
            setFeedbackBanner(null);
            setDraftText("");
            setSuggestedPrompt((prev) => getRandomStarterQuestion(prev.id));
            setPromptOpen(false);
            setStatus("connected");

            const sysMatchMsg: ChatMessage = {
              id: `sys_${Date.now()}`,
              sender: "system",
              content: `Connected with ${data.partner.anonymous_name}. Say hello!`,
              timestamp: formatTimestamp(),
            };
            const initialItems: ChatFeedItem[] = [
              { kind: "message", id: sysMatchMsg.id, message: sysMatchMsg },
            ];
            if (data.partner.shared_interests.length > 0) {
              const sysInterestMsg: ChatMessage = {
                id: `sys_int_${Date.now()}`,
                sender: "system",
                content: `Shared interests: ${data.partner.shared_interests.join(", ")}`,
                timestamp: formatTimestamp(),
              };
              initialItems.push({
                kind: "message",
                id: sysInterestMsg.id,
                message: sysInterestMsg,
              });
            }
            setFeedItems(initialItems);
            break;
          }
          case "message": {
            setStrangerTyping(false);
            if (strangerTypingTimerRef.current) {
              clearTimeout(strangerTypingTimerRef.current);
              strangerTypingTimerRef.current = null;
            }
            appendChatMessage({
              id: data.id,
              sender: "stranger",
              content: data.content,
              timestamp: formatTimestamp(data.timestamp),
            });
            break;
          }
          case "typing": {
            setStrangerTyping(data.is_typing);
            if (strangerTypingTimerRef.current) {
              clearTimeout(strangerTypingTimerRef.current);
              strangerTypingTimerRef.current = null;
            }
            if (data.is_typing) {
              strangerTypingTimerRef.current = setTimeout(() => {
                setStrangerTyping(false);
              }, 4000);
            }
            break;
          }
          case "poll": {
            setFeedItems((prev) => [
              ...prev,
              { kind: "poll", id: data.id, poll: data.poll },
            ]);
            break;
          }
          case "poll_update": {
            setFeedItems((prev) =>
              prev.map((item) =>
                item.kind === "poll" && item.poll.id === data.poll_id
                  ? {
                      ...item,
                      poll: {
                        ...item.poll,
                        votes_a: data.votes_a,
                        votes_b: data.votes_b,
                        total_votes: data.total_votes,
                      },
                    }
                  : item
              )
            );
            break;
          }
          case "partner_left": {
            clearTypingTimers();
            setStrangerTyping(false);
            setStatus("partner_left");
            const leaveText =
              data.reason === "next"
                ? "Stranger moved on to another chat."
                : data.reason === "blocked"
                  ? "This conversation has ended."
                  : "Stranger has disconnected.";
            appendSystemMessage(`sys_left_${Date.now()}`, leaveText);
            break;
          }
          case "chat_ended": {
            clearTypingTimers();
            setStrangerTyping(false);
            if (statusRef.current === "connected") {
              setStatus("disconnected");
            }
            break;
          }
          case "error": {
            setFeedbackBanner(data.message);
            break;
          }
          case "pong":
          default:
            break;
        }
      };

      socket.onerror = () => {
        if (cancelled) return;
        setFeedbackBanner(
          "Unable to reach the live chat server. Make sure the backend is running."
        );
      };

      socket.onclose = (event) => {
        if (cancelled) return;
        if (pingTimer) clearInterval(pingTimer);
        clearTypingTimers();
        setWsState("closed");
        setStrangerTyping(false);
        setWaitingCount(null);
        if (event.code === 1008) {
          clearStoredSessionToken();
        }
        if (statusRef.current === "searching") {
          setStatus("idle");
          setFeedbackBanner("Disconnected from chat server. Click Find a Stranger to reconnect.");
        } else if (statusRef.current === "connected") {
          setStatus("disconnected");
          appendSystemMessage(
            `sys_ws_close_${Date.now()}`,
            "Connection to chat server was lost."
          );
        }
      };
    }

    connect();

    return () => {
      cancelled = true;
      if (pingTimer) clearInterval(pingTimer);
      clearTypingTimers();
      if (socket && socket.readyState <= WebSocket.OPEN) {
        socket.close();
      }
      if (wsRef.current === socket) {
        wsRef.current = null;
      }
    };
  }, [wsEpoch, profile.isLocalPreview, clearTypingTimers, appendChatMessage, appendSystemMessage]);

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [feedItems, strangerTyping]);

  function startSearch() {
    setFeedbackBanner(null);
    setStrangerTyping(false);
    setPartner(null);
    setConversationId(null);
    setFeedItems([]);
    setStatus("searching");

    if (!sendEvent({ event: "join_queue" })) {
      pendingAutoJoinRef.current = true;
      setWsState("connecting");
      setWsEpoch((prev) => prev + 1);
    }
  }

  function handleTyping() {
    if (status !== "connected") return;
    const now = Date.now();
    if (now - lastTypingSentRef.current >= 1500) {
      lastTypingSentRef.current = now;
      sendEvent({ event: "typing", is_typing: true });
    }
    if (outboundTypingIdleRef.current) {
      clearTimeout(outboundTypingIdleRef.current);
    }
    outboundTypingIdleRef.current = setTimeout(() => {
      sendEvent({ event: "typing", is_typing: false });
      lastTypingSentRef.current = 0;
    }, 2500);
  }

  function handleSendMessage(content: string) {
    if (status !== "connected") return;
    if (outboundTypingIdleRef.current) {
      clearTimeout(outboundTypingIdleRef.current);
      outboundTypingIdleRef.current = null;
    }
    if (lastTypingSentRef.current > 0) {
      sendEvent({ event: "typing", is_typing: false });
      lastTypingSentRef.current = 0;
    }

    if (!sendEvent({ event: "send_message", content })) {
      setFeedbackBanner("Not connected to the chat server.");
      return;
    }

    appendChatMessage({
      id: `me_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      sender: "me",
      content: censorMessage(content),
      timestamp: formatTimestamp(),
    });
  }

  function handleCancelSearch() {
    pendingAutoJoinRef.current = false;
    sendEvent({ event: "leave_queue" });
    setWaitingCount(null);
    setStatus("idle");
  }

  function handleNextStranger() {
    clearTypingTimers();
    setFeedbackBanner(null);
    setStrangerTyping(false);
    setPartner(null);
    setConversationId(null);
    setFeedItems([]);
    setStatus("searching");

    if (!sendEvent({ event: "next_stranger" })) {
      pendingAutoJoinRef.current = true;
      setWsState("connecting");
      setWsEpoch((prev) => prev + 1);
    }
  }

  function handleDisconnect() {
    clearTypingTimers();
    setStrangerTyping(false);
    sendEvent({ event: "disconnect_chat" });
    setStatus("disconnected");
    appendSystemMessage(
      `sys_end_${Date.now()}`,
      "You disconnected from this conversation."
    );
  }

  async function handleBlock() {
    if (!partner || partnerBlocked) return;
    const ok = await submitBlock(partner.session_id);
    if (!ok) {
      setFeedbackBanner("Could not block this visitor. Please try again.");
      return;
    }
    clearTypingTimers();
    setStrangerTyping(false);
    setPartnerBlocked(true);
    setStatus("disconnected");
    setFeedbackBanner(
      `${partner.anonymous_name} has been blocked and will not match with you again.`
    );
  }

  async function handleReportSubmit() {
    if (!partner) return;
    const ok = await submitReport({
      reported_session_id: partner.session_id,
      conversation_id: conversationId,
      reason: reportReason,
      description: reportNote,
    });
    setReportOpen(false);
    setReportNote("");
    setFeedbackBanner(
      ok
        ? "Report submitted. Thank you for keeping MECognito safe."
        : "Could not submit report. Please try again."
    );
  }

  function handleShufflePrompt() {
    setSuggestedPrompt((prev) => getRandomStarterQuestion(prev.id));
    setPromptOpen(true);
  }

  function handleSendSuggestedPrompt() {
    if (status !== "connected") return;
    handleSendMessage(suggestedPrompt.question);
    setSuggestedPrompt((prev) => getRandomStarterQuestion(prev.id));
  }

  function handleUseSuggestedPrompt() {
    setDraftText(suggestedPrompt.question);
  }

  function handleTogglePrompt() {
    if (!promptOpen) {
      setSuggestedPrompt((prev) => getRandomStarterQuestion(prev.id));
      setPromptOpen(true);
    } else {
      setPromptOpen(false);
    }
  }

  if (status === "idle") {
    return (
      <div className="mx-auto my-auto w-full max-w-md rounded-3xl border border-white/10 bg-[#11131b]/95 p-8 text-center shadow-2xl">
        <div className="mx-auto mb-4 flex justify-center">
          <AnonymousAvatar avatar={profile.avatar} size="lg" />
        </div>
        <h2 className="text-lg font-semibold text-white">
          Ready as {profile.anonymous_name}
        </h2>
        <p className="mt-2 text-sm text-slate-400">
          Click below to enter the matchmaking queue and connect with an
          available stranger.
        </p>

        {feedbackBanner && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-[#ff3b4e]/30 bg-[#ff3347]/10 px-3 py-2 text-left text-xs text-rose-200">
            <WifiOff className="h-4 w-4 shrink-0 text-[#ff4d5e]" />
            <span>{feedbackBanner}</span>
          </div>
        )}

        <div className="mt-6 flex flex-col gap-2.5">
          <button
            type="button"
            onClick={startSearch}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#ff3347] to-[#e11d48] px-5 py-3 text-sm font-semibold text-white shadow-lg shadow-[#ff3347]/25 hover:from-[#ff4759] hover:to-[#f43f5e] transition-all"
          >
            <Search className="h-4 w-4" />
            Find a Stranger
          </button>
          <button
            type="button"
            onClick={() => router.push("/")}
            className="rounded-xl border border-white/10 bg-white/5 px-5 py-2.5 text-sm text-slate-300 hover:bg-white/10 transition-colors"
          >
            Back to Home
          </button>
        </div>
      </div>
    );
  }

  if (status === "searching") {
    return (
      <div className="mx-auto my-auto w-full max-w-md rounded-3xl border border-white/10 bg-[#11131b]/95 p-8 text-center shadow-2xl">
        <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-full border border-[#ff3b4e]/35 bg-[#ff3347]/15 text-[#ff4d5e]">
          <Loader2 className="h-7 w-7 animate-spin" />
        </div>
        <h2 className="text-xl font-semibold text-white">
          Finding someone to talk to...
        </h2>
        <p className="mt-2 text-sm text-slate-400">
          {wsState === "connecting"
            ? "Connecting to the live matchmaking server..."
            : waitingCount && waitingCount > 1
              ? `Matching you with someone (${waitingCount} waiting in queue)...`
              : "Waiting for another visitor to join the queue..."}
        </p>
        {profile.interests.length > 0 && (
          <div className="mt-4 flex flex-wrap justify-center gap-1.5">
            {profile.interests.map((tag) => (
              <span
                key={tag}
                className="rounded-full border border-[#ff3b4e]/30 bg-[#ff3347]/12 px-2.5 py-0.5 text-[11px] text-rose-200"
              >
                {tag}
              </span>
            ))}
          </div>
        )}
        <button
          type="button"
          onClick={handleCancelSearch}
          className="mt-7 w-full rounded-xl border border-white/15 bg-white/5 px-4 py-2.5 text-sm font-medium text-slate-200 hover:bg-white/10 transition-colors"
        >
          Cancel
        </button>
      </div>
    );
  }

  const isConnected = status === "connected";
  const partnerMeta = [partner?.department, partner?.batch]
    .filter(Boolean)
    .join(" · ");

  return (
    <div className="mx-auto flex h-[calc(100dvh-5rem)] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-white/10 bg-[#0e1017]/95 shadow-2xl backdrop-blur-md">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#131620] px-4 py-3">
        <div className="flex items-center gap-3">
          <AnonymousAvatar avatar={partner?.avatar ?? "🦉"} size="sm" />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold text-white">
                {partner?.anonymous_name ?? "Stranger"}
              </h2>
              {partnerMeta && (
                <span className="rounded-full border border-[#ff3b4e]/35 bg-[#ff3347]/12 px-2 py-0.5 text-[10px] text-rose-200">
                  {partnerMeta}
                </span>
              )}
            </div>
            <div className="flex items-center gap-1.5 text-xs">
              <span
                className={`h-2 w-2 rounded-full ${
                  isConnected
                    ? "bg-emerald-400"
                    : status === "partner_left"
                      ? "bg-amber-400"
                      : "bg-slate-500"
                }`}
              />
              <span
                className={
                  isConnected
                    ? "text-emerald-300"
                    : status === "partner_left"
                      ? "text-amber-300"
                      : "text-slate-400"
                }
              >
                {isConnected
                  ? strangerTyping
                    ? "Typing..."
                    : "Connected"
                  : status === "partner_left"
                    ? "Stranger left"
                    : "Disconnected"}
              </span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setReportOpen(true)}
            disabled={!partner}
            title="Report visitor"
            className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1.5 text-xs text-slate-300 hover:border-amber-400/40 hover:text-amber-200 disabled:opacity-40 transition-colors"
          >
            <ShieldAlert className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Report</span>
          </button>
          <button
            type="button"
            onClick={handleBlock}
            disabled={!partner || partnerBlocked}
            title="Block visitor"
            className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1.5 text-xs text-slate-300 hover:border-rose-400/40 hover:text-rose-200 disabled:opacity-40 transition-colors"
          >
            <Ban className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">
              {partnerBlocked ? "Blocked" : "Block"}
            </span>
          </button>
        </div>
      </div>

      {feedbackBanner && (
        <div className="flex items-center justify-between border-b border-amber-400/20 bg-amber-500/10 px-4 py-2 text-xs text-amber-200">
          <span className="flex items-center gap-1.5">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
            {feedbackBanner}
          </span>
          <button
            type="button"
            onClick={() => setFeedbackBanner(null)}
            className="underline hover:text-white"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Message Feed */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
        {feedItems.map((item) =>
          item.kind === "poll" ? (
            <div key={item.id} className="my-2">
              <RandomPollCard
                compact
                pollData={item.poll}
                onVoteUpdated={handlePollVoteUpdated}
              />
            </div>
          ) : (
            <MessageBubble key={item.id} message={item.message} />
          )
        )}
        {strangerTyping && (
          <div className="text-xs italic text-slate-400 px-1">
            Stranger is typing...
          </div>
        )}
        <div ref={feedEndRef} />
      </div>

      {/* Suggested Starter / Conversation Question */}
      {isConnected && promptOpen && (
        <div className="border-t border-white/10 bg-[#131620] px-3.5 py-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-[11px]">
              <span className="inline-flex items-center gap-1 font-semibold text-[#ff4d5e]">
                <Lightbulb className="h-3.5 w-3.5" />
                Question Idea
              </span>
              <span className="rounded-full border border-white/10 bg-white/5 px-2 py-0.5 text-[10px] text-slate-300">
                {suggestedPrompt.category}
              </span>
            </div>
            <button
              type="button"
              onClick={() => setPromptOpen(false)}
              aria-label="Hide question suggestion"
              className="rounded p-0.5 text-slate-400 hover:bg-white/10 hover:text-white"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="mt-1.5 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs sm:text-sm font-medium text-slate-100">
              {suggestedPrompt.question}
            </p>
            <div className="flex shrink-0 items-center gap-1.5">
              <button
                type="button"
                onClick={handleShufflePrompt}
                className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-[11px] font-medium text-slate-300 hover:bg-white/10 hover:text-white transition-colors"
              >
                <Dices className="h-3 w-3" />
                Another
              </button>
              <button
                type="button"
                onClick={handleUseSuggestedPrompt}
                className="rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:bg-white/10 transition-colors"
              >
                Edit
              </button>
              <button
                type="button"
                onClick={handleSendSuggestedPrompt}
                className="inline-flex items-center gap-1 rounded-lg bg-gradient-to-r from-[#ff3347] to-[#e11d48] px-2.5 py-1 text-[11px] font-semibold text-white hover:from-[#ff4759] hover:to-[#f43f5e] transition-all"
              >
                <Send className="h-3 w-3" />
                Ask
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Input */}
      <ChatInput
        disabled={!isConnected}
        value={draftText}
        onChangeValue={setDraftText}
        onSend={handleSendMessage}
        onTyping={handleTyping}
        onTogglePrompt={handleTogglePrompt}
        promptOpen={promptOpen}
      />

      {/* Action Footer */}
      <div className="flex items-center justify-between gap-2 border-t border-white/10 bg-[#0b0c10] px-4 py-2.5">
        <button
          type="button"
          onClick={handleNextStranger}
          className="inline-flex flex-1 sm:flex-initial items-center justify-center gap-1.5 rounded-xl bg-[#ff3347]/15 border border-[#ff3b4e]/40 px-4 py-2 text-xs font-semibold text-rose-100 hover:bg-[#ff3347]/25 transition-colors"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Next Stranger
        </button>

        {isConnected ? (
          <button
            type="button"
            onClick={handleDisconnect}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-medium text-slate-300 hover:border-rose-400/40 hover:text-rose-200 transition-colors"
          >
            <LogOut className="h-3.5 w-3.5" />
            Disconnect
          </button>
        ) : (
          <button
            type="button"
            onClick={() => router.push("/")}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-xs font-medium text-slate-300 hover:bg-white/10 transition-colors"
          >
            <Sparkles className="h-3.5 w-3.5" />
            Return Home
          </button>
        )}
      </div>

      {/* Report Modal */}
      {reportOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-white/15 bg-[#12141c] p-5 shadow-2xl">
            <h3 className="text-base font-semibold text-white">
              Report Stranger
            </h3>
            <p className="mt-1 text-xs text-slate-400">
              Help keep the MECognito community safe. Reports are reviewed for
              abuse prevention.
            </p>
            <div className="mt-4 space-y-3">
              <div>
                <label
                  htmlFor="report-reason"
                  className="block text-xs font-medium text-slate-300 mb-1"
                >
                  Reason
                </label>
                <select
                  id="report-reason"
                  value={reportReason}
                  onChange={(e) => setReportReason(e.target.value)}
                  className="w-full rounded-xl border border-white/10 bg-[#0b0c10] px-3 py-2 text-sm text-slate-100"
                >
                  <option>Spam or advertising</option>
                  <option>Harassment or hate speech</option>
                  <option>Inappropriate content</option>
                  <option>Impersonation / scam</option>
                </select>
              </div>
              <div>
                <label
                  htmlFor="report-note"
                  className="block text-xs font-medium text-slate-300 mb-1"
                >
                  Additional details (optional)
                </label>
                <textarea
                  id="report-note"
                  rows={3}
                  value={reportNote}
                  onChange={(e) => setReportNote(e.target.value)}
                  placeholder="Briefly describe what happened..."
                  className="w-full rounded-xl border border-white/10 bg-[#0b0c10] px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500"
                />
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setReportOpen(false)}
                className="rounded-xl border border-white/10 px-4 py-2 text-xs font-medium text-slate-300 hover:bg-white/5"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleReportSubmit}
                className="rounded-xl bg-gradient-to-r from-[#ff3347] to-[#e11d48] px-4 py-2 text-xs font-semibold text-white hover:from-[#ff4759] hover:to-[#f43f5e]"
              >
                Submit Report
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
