import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, Check, X } from "lucide-react";
import type { PendingConfirm } from "../types";
import { actionLabel } from "../lib/state";

export function ConfirmDialog({
  pending,
  onConfirm,
  onDeny,
}: {
  pending: PendingConfirm | null;
  onConfirm: () => void;
  onDeny: () => void;
}) {
  return (
    <AnimatePresence>
      {pending ? (
        <motion.div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          <motion.div
            className="glass w-full max-w-md rounded-2xl p-6"
            initial={{ scale: 0.96, y: 12 }}
            animate={{ scale: 1, y: 0 }}
            exit={{ scale: 0.97, opacity: 0 }}
          >
            <div className="flex items-start gap-3">
              <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-2 text-amber-300">
                <AlertTriangle size={20} />
              </div>
              <div className="flex-1">
                <h3 className="text-base font-semibold text-white">Konfirmasi diperlukan</h3>
                <p className="mt-1 text-sm text-zinc-400">{pending.prompt}</p>
                <p className="mt-3 text-[11px] uppercase tracking-widest text-zinc-500">
                  {actionLabel(pending.action)}
                </p>
                <pre className="mt-2 max-h-32 overflow-auto rounded-xl border border-kira-line bg-kira-black p-3 text-[11px] text-zinc-400">
                  {JSON.stringify(pending.params, null, 2)}
                </pre>
              </div>
            </div>
            <div className="mt-6 flex justify-end gap-2">
              <button
                type="button"
                onClick={onDeny}
                className="flex items-center gap-2 rounded-xl border border-kira-line bg-kira-soft px-4 py-2 text-sm text-zinc-300 hover:border-red-500/40 hover:text-red-300"
              >
                <X size={15} /> Batal
              </button>
              <button
                type="button"
                onClick={onConfirm}
                className="flex items-center gap-2 rounded-xl bg-kira-orange px-4 py-2 text-sm font-medium text-black hover:bg-kira-orangeSoft"
              >
                <Check size={15} /> Setujui
              </button>
            </div>
          </motion.div>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}
