"use client";

import { BarChart3, CheckCircle2, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { fetchRandomPoll, voteOnPoll } from "@/services/api";
import { PollData } from "@/types";

interface RandomPollCardProps {
  compact?: boolean;
  pollData?: PollData;
  onVoteUpdated?: (updated: PollData) => void;
}

export function RandomPollCard({
  compact = false,
  pollData,
  onVoteUpdated,
}: RandomPollCardProps) {
  const [internalPoll, setInternalPoll] = useState<PollData | null>(null);
  const [loading, setLoading] = useState(!pollData);
  const [voting, setVoting] = useState(false);

  const isControlled = pollData !== undefined;
  const poll = isControlled ? pollData : internalPoll;

  const loadPoll = useCallback(async (skipId?: number) => {
    setLoading(true);
    const data = await fetchRandomPoll(skipId);
    setInternalPoll(data);
    setLoading(false);
  }, []);

  useEffect(() => {
    if (isControlled) return;
    let active = true;
    fetchRandomPoll().then((data) => {
      if (!active) return;
      setInternalPoll(data);
      setLoading(false);
    });
    return () => {
      active = false;
    };
  }, [isControlled]);

  async function handleVote(choice: "A" | "B") {
    if (!poll || voting) return;
    setVoting(true);
    const updated = await voteOnPoll(poll.id, choice);
    if (updated) {
      if (isControlled && onVoteUpdated) {
        onVoteUpdated(updated);
      } else {
        setInternalPoll(updated);
      }
    }
    setVoting(false);
  }

  if (loading && !poll) {
    return (
      <div
        className={`rounded-2xl border border-white/10 bg-[#11131b]/95 ${
          compact ? "p-4" : "p-5"
        } text-xs text-slate-400`}
      >
        Loading a random campus poll...
      </div>
    );
  }

  if (!poll) return null;

  const hasVoted = poll.user_choice !== null;
  const pctA =
    poll.total_votes > 0
      ? Math.round((poll.votes_a / poll.total_votes) * 100)
      : 50;
  const pctB = poll.total_votes > 0 ? 100 - pctA : 50;

  return (
    <div
      className={`rounded-2xl border border-white/10 bg-[#11131b]/95 ${
        compact ? "p-4" : "p-5 sm:p-6"
      } shadow-xl text-left`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-full border border-[#ff3b4e]/35 bg-[#ff3347]/12 px-2.5 py-0.5 text-[11px] font-medium text-rose-200">
            <BarChart3 className="h-3 w-3 text-[#ff4d5e]" />
            Random Poll
          </span>
          <span className="text-[11px] text-slate-400">{poll.category}</span>
        </div>

        {!isControlled && (
          <button
            type="button"
            onClick={() => loadPoll(poll.id)}
            disabled={loading}
            className="inline-flex items-center gap-1 rounded-lg border border-white/10 bg-white/5 px-2.5 py-1 text-[11px] font-medium text-slate-300 hover:bg-white/10 hover:text-white disabled:opacity-50 transition-colors"
          >
            <RefreshCw className={`h-3 w-3 ${loading ? "animate-spin" : ""}`} />
            Next Poll
          </button>
        )}
      </div>

      <h3
        className={`mt-3 font-semibold text-white ${
          compact ? "text-sm" : "text-base sm:text-lg"
        }`}
      >
        {poll.question}
      </h3>

      <div className="mt-3.5 grid gap-2.5 sm:grid-cols-2">
        {(["A", "B"] as const).map((side) => {
          const label = side === "A" ? poll.option_a : poll.option_b;
          const votes = side === "A" ? poll.votes_a : poll.votes_b;
          const pct = side === "A" ? pctA : pctB;
          const isChosen = poll.user_choice === side;

          return (
            <button
              key={side}
              type="button"
              disabled={voting}
              onClick={() => handleVote(side)}
              className={`relative overflow-hidden rounded-xl border px-3.5 py-2.5 text-left transition-all ${
                isChosen
                  ? "border-[#ff3b4e]/60 bg-[#ff3347]/15 text-white"
                  : "border-white/10 bg-[#161924] text-slate-200 hover:border-[#ff3b4e]/40 hover:bg-[#1c1f2c]"
              } disabled:opacity-70`}
            >
              {hasVoted && (
                <div
                  className={`absolute inset-y-0 left-0 transition-all duration-500 ${
                    isChosen ? "bg-[#ff3347]/25" : "bg-white/5"
                  }`}
                  style={{ width: `${pct}%` }}
                />
              )}
              <div className="relative flex items-center justify-between gap-2 text-xs sm:text-sm">
                <span className="flex items-center gap-1.5 font-medium">
                  {isChosen && (
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[#ff4d5e]" />
                  )}
                  {label}
                </span>
                {hasVoted && (
                  <span className="shrink-0 text-xs font-semibold text-slate-300">
                    {pct}%{" "}
                    <span className="font-normal text-slate-400">
                      ({votes})
                    </span>
                  </span>
                )}
              </div>
            </button>
          );
        })}
      </div>

      <div className="mt-2.5 flex items-center justify-between text-[11px] text-slate-500">
        <span>
          {hasVoted
            ? "You can switch your vote or try another poll."
            : "Tap an option to vote and see live results."}
        </span>
        <span>
          {poll.total_votes} {poll.total_votes === 1 ? "vote" : "votes"}
        </span>
      </div>
    </div>
  );
}
