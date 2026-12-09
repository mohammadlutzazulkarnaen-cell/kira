import { motion } from "framer-motion";
import { Mic, MicOff, Square, Volume2 } from "lucide-react";
import type { AssistantState } from "../types";

const RING: Record<AssistantState, string> = {
  idle: "border-zinc-700",
  listening: "border-sky-400/70",
  processing: "border-amber-400/70",
  executing: "border-kira-orange/80",
  speaking: "border-emerald-400/70",
  success: "border-emerald-500/60",
  error: "border-red-500/70",
};

export function AssistantOrb({
  state,
  connected,
  onPrimary,
}: {
  state: AssistantState;
  connected: boolean;
  onPrimary: () => void;
}) {
  const busy = state === "listening" || state === "processing" || state === "executing" || state === "speaking";
  const Icon = state === "speaking" ? Volume2 : state === "idle" ? (connected ? Mic : MicOff) : Square;

  return (
    <div className="relative flex h-40 w-40 items-center justify-center">
      <motion.span
        className={`absolute inset-0 rounded-full border ${RING[state]}`}
        animate={busy ? { scale: [1, 1.12, 1], opacity: [0.55, 0.15, 0.55] } : { scale: 1, opacity: 0.5 }}
        transition={busy ? { duration: 2.2, repeat: Infinity, ease: "easeInOut" } : { duration: 0.3 }}
      />
      <motion.span
        className={`absolute inset-4 rounded-full border ${RING[state]}`}
        animate={busy ? { scale: [1, 1.07, 1], opacity: [0.7, 0.3, 0.7] } : { scale: 1, opacity: 0.35 }}
        transition={busy ? { duration: 1.7, repeat: Infinity, ease: "easeInOut", delay: 0.2 } : { duration: 0.3 }}
      />
      <motion.button
        type="button"
        onClick={onPrimary}
        whileTap={{ scale: 0.95 }}
        className={`relative flex h-24 w-24 items-center justify-center rounded-full border transition ${
          connected
            ? "border-kira-orange/50 bg-gradient-to-b from-kira-soft to-kira-black text-kira-orange shadow-glow"
            : "border-kira-line bg-kira-soft text-zinc-600"
        }`}
        aria-label={state === "idle" ? "Mulai mendengarkan" : "Hentikan suara KIRA"}
        title={state === "idle" ? "Klik untuk bicara (Desktop Agent mendengarkan)" : "Hentikan suara"}
      >
        <Icon size={30} strokeWidth={1.8} />
      </motion.button>
    </div>
  );
}
