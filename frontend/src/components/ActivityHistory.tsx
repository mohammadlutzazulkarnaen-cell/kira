import { History } from "lucide-react";
import type { ActivityItem } from "../types";
import { actionLabel, formatTime, statusColor } from "../lib/state";

export function ActivityHistory({ items }: { items: ActivityItem[] }) {
  return (
    <section className="glass flex flex-col rounded-2xl">
      <div className="flex items-center justify-between border-b border-kira-line/80 px-5 py-3">
        <div className="flex items-center gap-2 text-sm text-zinc-200">
          <History size={16} className="text-kira-orange" /> Riwayat aktivitas
        </div>
        <span className="text-[11px] uppercase tracking-widest text-zinc-500">{items.length}</span>
      </div>
      <div className="max-h-[380px] overflow-y-auto px-3 py-3">
        {items.length === 0 ? (
          <p className="px-2 py-8 text-center text-xs text-zinc-500">
            Belum ada aksi. Setiap perintah yang dijalankan Desktop Agent tampil di sini.
          </p>
        ) : (
          <ul className="space-y-2">
            {items.map((item) => (
              <li
                key={`${item.id}-${item.ts}-${item.action}`}
                className="rounded-xl border border-kira-line/70 bg-kira-soft/50 px-3 py-2"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-zinc-200">{actionLabel(item.action)}</span>
                  <span className={`text-[10px] uppercase tracking-widest ${statusColor(item.status)}`}>
                    {item.status}
                  </span>
                </div>
                <p className="mt-0.5 line-clamp-2 text-[11px] text-zinc-500">{item.detail}</p>
                <div className="mt-1 flex items-center gap-2 text-[10px] text-zinc-600">
                  <span>{formatTime(item.ts)}</span>
                  {item.source ? <span>· {item.source}</span> : null}
                  {typeof item.duration_ms === "number" ? <span>· {item.duration_ms} ms</span> : null}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
      {items.length > 0 ? (
        <div className="border-t border-kira-line/80 px-4 py-2 text-[10px] uppercase tracking-widest text-zinc-600">
          Log tersimpan di desktop-agent/data/kira.db
        </div>
      ) : null}
    </section>
  );
}
