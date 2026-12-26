import React from "react";

type Tone = "neutral" | "primary" | "ok" | "warn" | "danger";

const TONE_MAP: Record<Tone, { bg: string; fg: string; bd: string }> = {
  neutral: { bg: "var(--surface-muted)", fg: "var(--ink-secondary)", bd: "var(--border)" },
  primary: { bg: "var(--primary-soft)", fg: "var(--primary)", bd: "var(--primary-border)" },
  ok: { bg: "var(--ok-soft)", fg: "var(--ok)", bd: "var(--ok-border)" },
  warn: { bg: "var(--warn-soft)", fg: "var(--warn)", bd: "var(--warn-border)" },
  danger: { bg: "var(--danger-soft)", fg: "var(--danger)", bd: "var(--danger-border)" },
};

export const Badge: React.FC<{ tone?: Tone; children: React.ReactNode; className?: string }> = ({
  tone = "neutral",
  children,
  className = "",
}) => {
  const c = TONE_MAP[tone];
  return (
    <span
      style={{ background: c.bg, color: c.fg, borderColor: c.bd }}
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11.5px] font-medium whitespace-nowrap ${className}`}
    >
      {children}
    </span>
  );
};
