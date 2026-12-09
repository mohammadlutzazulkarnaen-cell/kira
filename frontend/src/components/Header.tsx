import { NavLink } from "react-router-dom";
import { Activity, LayoutDashboard, LifeBuoy, Settings2, ShieldAlert } from "lucide-react";
import { Logo } from "./Logo";
import type { AgentController } from "../hooks/useAgent";

export function Header({ agent }: { agent: AgentController }) {
  const online = agent.connection === "online";
  const label =
    agent.connection === "online"
      ? "Desktop Agent terhubung"
      : agent.connection === "connecting"
        ? "Menghubungkan..."
        : agent.connection === "unauthorized"
          ? "Token salah"
          : "Desktop Agent offline";

  const navClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-2 rounded-xl px-3 py-2 text-sm transition ${
      isActive
        ? "bg-kira-orange/15 text-kira-orange"
        : "text-zinc-400 hover:bg-kira-soft hover:text-zinc-100"
    }`;

  return (
    <header className="sticky top-0 z-30 border-b border-kira-line/80 bg-kira-black/85 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-6">
          <Logo />
          <nav className="hidden items-center gap-1 sm:flex">
            <NavLink to="/" className={navClass} end>
              <LayoutDashboard size={16} /> Dashboard
            </NavLink>
            <NavLink to="/settings" className={navClass}>
              <Settings2 size={16} /> Pengaturan
            </NavLink>
          </nav>
        </div>

        <div className="flex items-center gap-3">
          <span
            className={`flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs ${
              online
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                : agent.connection === "connecting"
                  ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
                  : "border-red-500/30 bg-red-500/10 text-red-300"
            }`}
            title={agent.connectionError || label}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${online ? "bg-emerald-400" : "bg-red-400"} ${online ? "animate-pulse" : ""}`} />
            <span className="hidden sm:inline">{label}</span>
            <Activity size={12} className="sm:hidden" />
          </span>

          {agent.stopActive ? (
            <button
              type="button"
              onClick={() => void agent.resume()}
              className="flex items-center gap-2 rounded-xl border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-300 hover:bg-amber-500/20"
            >
              <LifeBuoy size={14} /> Lanjutkan
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void agent.stop()}
              className="flex items-center gap-2 rounded-xl border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-300 hover:bg-red-500/20"
              title="Hentikan semua otomatisasi sekarang"
            >
              <ShieldAlert size={14} /> Emergency Stop
            </button>
          )}

          <NavLink
            to="/settings"
            className="rounded-xl border border-kira-line p-2 text-zinc-400 hover:text-kira-orange sm:hidden"
            aria-label="Pengaturan"
          >
            <Settings2 size={16} />
          </NavLink>
        </div>
      </div>
    </header>
  );
}
