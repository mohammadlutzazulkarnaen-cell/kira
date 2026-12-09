import { motion } from "framer-motion";
import type { AssistantState } from "../types";

const BAR_COUNT = 32;
const PATTERN = Array.from({ length: BAR_COUNT }, (_, index) =>
  0.35 + Math.abs(Math.sin(index * 1.7)) * 0.65,
);

export function Waveform({ state }: { state: AssistantState }) {
  const active = state === "listening" || state === "processing" || state === "executing" || state === "speaking";
  const color =
    state === "error"
      ? "bg-red-500/80"
      : state === "success"
        ? "bg-emerald-500/80"
        : active
          ? "bg-kira-orange"
          : "bg-zinc-600";

  return (
    <div className="flex h-16 items-center justify-center gap-[3px]" aria-hidden="true">
      {PATTERN.map((weight, index) => {
        const base = active ? 10 + weight * 46 : 6 + weight * 8;
        return (
          <motion.span
            key={index}
            className={`w-[3px] rounded-full ${color}`}
            animate={{
              height: active ? [base * 0.35, base, base * 0.5] : base,
              opacity: active ? [0.7, 1, 0.7] : 0.55,
            }}
            transition={
              active
                ? {
                    duration: 0.75 + (index % 5) * 0.12,
                    repeat: Infinity,
                    repeatType: "mirror",
                    ease: "easeInOut",
                    delay: index * 0.012,
                  }
                : { duration: 0.3 }
            }
          />
        );
      })}
    </div>
  );
}
