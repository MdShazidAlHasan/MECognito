"use client";

import { Send } from "lucide-react";
import { FormEvent, useState } from "react";

interface ChatInputProps {
  disabled?: boolean;
  onSend: (text: string) => void;
  onTyping?: () => void;
}

export function ChatInput({ disabled = false, onSend, onTyping }: ChatInputProps) {
  const [text, setText] = useState("");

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
      className="flex items-center gap-2 border-t border-white/10 bg-[#0d1018] p-3"
    >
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
        className="flex-1 rounded-xl border border-white/10 bg-[#131826] px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:border-indigo-400/60 focus:outline-none disabled:opacity-50"
      />
      <button
        type="submit"
        disabled={disabled || !text.trim()}
        className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-40"
      >
        <Send className="h-4 w-4" />
        <span className="hidden sm:inline">Send</span>
      </button>
    </form>
  );
}
