import { ChatMessage } from "@/types";

interface MessageBubbleProps {
  message: ChatMessage;
}

export function MessageBubble({ message }: MessageBubbleProps) {
  if (message.sender === "system") {
    return (
      <div className="my-2 flex justify-center">
        <span className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-400 text-center">
          {message.content}
        </span>
      </div>
    );
  }

  const isMe = message.sender === "me";

  return (
    <div className={`flex flex-col ${isMe ? "items-end" : "items-start"}`}>
      <span className="mb-1 px-1 text-[11px] font-medium text-slate-500">
        {isMe ? "You" : "Stranger"}
      </span>
      <div
        className={`max-w-[82%] sm:max-w-[70%] rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed break-words ${
          isMe
            ? "bg-gradient-to-br from-[#ff3347] to-[#e11d48] text-white rounded-br-sm shadow-sm shadow-[#ff3347]/20"
            : "bg-[#161924] border border-white/10 text-slate-100 rounded-bl-sm"
        }`}
      >
        {message.content}
      </div>
      <span className="mt-1 px-1 text-[10px] text-slate-600">
        {message.timestamp}
      </span>
    </div>
  );
}
