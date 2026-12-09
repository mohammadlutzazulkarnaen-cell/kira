import { Link } from "react-router-dom";
import { PlugZap, TerminalSquare } from "lucide-react";
import type { AgentController } from "../hooks/useAgent";

export function ConnectionBanner({ agent }: { agent: AgentController }) {
  if (agent.connection === "online") return null;
  return (
    <div className="rounded-2xl border border-amber-500/30 bg-amber-500/5 p-5">
      <div className="flex items-start gap-3">
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-2 text-amber-300">
          <PlugZap size={18} />
        </div>
        <div className="flex-1">
          <h2 className="text-sm font-semibold text-amber-200">Desktop Agent belum terhubung</h2>
          <p className="mt-1 text-sm text-zinc-400">
            {agent.connectionError || "Jalankan agent lokal, lalu masukkan token."}
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <Link
              to="/settings"
              className="rounded-xl bg-kira-orange px-4 py-2 text-sm font-medium text-black hover:bg-kira-orangeSoft"
            >
              Buka pengaturan koneksi
            </Link>
            <code className="flex items-center gap-2 rounded-lg border border-kira-line bg-kira-black px-3 py-2 text-[11px] text-zinc-400">
              <TerminalSquare size={13} /> cd desktop-agent &amp;&amp; .venv\Scripts\python run.py
            </code>
          </div>
        </div>
      </div>
    </div>
  );
}
