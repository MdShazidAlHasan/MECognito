"use client";

import { Lightbulb, Send } from "lucide-react";
import { FormEvent, useState } from "react";

interface ChatInputProps {
  disabled?: boolean;
  value?: string;
  onChangeValue?: (text: string) => void;
  onSend: (text: string) => void;
  onTyping?: () => void;
  onTogglePrompt?: () => void;
  promptOpen?: boolean;
}

export function ChatInput({
  disabled = false,
  value,
  onChangeValue,
  onSend,
  onTyping,
  onTogglePrompt,
  promptOpen = false,
}: ChatInputProps) {
  const [internalText, setInternalText] = useState("");
  const text = value !== undefined ? value : internalText;

  function setText(next: string) {
    if (onChangeValue) {
      onChangeValue(next);
    } else {
      setInternalText(next);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const trimmed = text.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setText("");
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="flex items-center gap-2 border-t border-white/10 bg-[#0e1017] p-3"
    >
      {onTogglePrompt && (
        <button
          type="button"
          disabled={disabled}
          onClick={onTogglePrompt}
          title="Suggest a random question"
          className={`inline-flex items-center justify-center rounded-xl border px-2.5 py-2.5 text-sm transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${
            promptOpen
              ? "border-[#ff3b4e]/50 bg-[#ff3347]/15 text-rose-200"
              : "border-white/10 bg-[#151823] text-slate-300 hover:border-[#ff3b4e]/40 hover:text-rose-200"
          }`}
        >
          <Lightbulb className="h-4 w-4" />
        </button>
      )}
      <input
        type="text"
        value={text}
        disabled={disabled}
        maxLength={1000}
        onChange={(e) => {
          setText(e.target.value);
          onTyping?.();
        }}
        placeholder={
          disabled ? "Connect with a stranger to chat..." : "Type a message..."
        }
        className="flex-1 rounded-xl border border-white/10 bg-[#151823] px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-[#ff3b4e]/60 focus:outline-none disabled:opacity-50"
      />
      <button
        type="submit"
        disabled={disabled || !text.trim()}
        className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#ff3347] to-[#e11d48] px-4 py-2.5 text-sm font-medium text-white shadow-md shadow-[#ff3347]/20 transition-all hover:from-[#ff4759] hover:to-[#f43f5e] disabled:cursor-not-allowed disabled:opacity-40"
      >
        <Send className="h-4 w-4" />
        <span className="hidden sm:inline">Send</span>
      </button>
    </form>
  );
}
