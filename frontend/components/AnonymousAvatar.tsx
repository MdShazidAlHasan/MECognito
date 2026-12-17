interface AnonymousAvatarProps {
  avatar: string;
  size?: "sm" | "md" | "lg";
}

export function AnonymousAvatar({ avatar, size = "md" }: AnonymousAvatarProps) {
  const sizeClass =
    size === "sm"
      ? "h-9 w-9 text-lg"
      : size === "lg"
      ? "h-16 w-16 text-3xl"
      : "h-12 w-12 text-2xl";

  return (
    <div
      className={`${sizeClass} shrink-0 flex items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500/25 via-slate-800 to-emerald-500/20 border border-white/15 shadow-inner select-none`}
      aria-hidden="true"
    >
      {avatar}
    </div>
  );
}
