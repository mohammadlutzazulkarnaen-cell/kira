import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { CornerDownLeft, MessageSquare, Sparkles, User } from "lucide-react";
import type { AgentController } from "../hooks/useAgent";
import { formatTime } from "../lib/state";

const EXAMPLES = ["Buka Brave", "Naikkan volume", "Ambil screenshot", "Berapa persen baterai laptopku?"];

export function Conversation({ agent }: { agent: AgentController }) {
  const [text, setText] = useState("");
  const listRef = useRef<HTMLDivElement | null>(null);
  const online = agent.connection === "online";

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [agent.messages.length, agent.transcript]);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!text.trim() || !online) return;
    agent.sendCommand(text);
    setText("");
  };

  return (
    <section className="glass flex min-h-[520px] flex-col rounded-2xl">
      <div className="flex items-center justify-between border-b border-kira-line/80 px-5 py-3">
        <div className="flex items-center gap-2 text-sm text-zinc-200">
          <MessageSquare size={16} className="text-kira-orange" /> Percakapan
        </div>
        <span className="text-[11px] uppercase tracking-widest text-zinc-500">
          {agent.messages.length} pesan
        </span>
      </div>

      <div ref={listRef} className="flex-1 space-y-4 overflow-y-auto px-5 py-5" style={{ maxHeight: 420 }}>
        {agent.messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center gap-3 py-12 text-center">
            <div className="rounded-2xl border border-kira-line bg-kira-soft p-4 text-kira-orange">
              <Sparkles size={26} />
            </div>
            <p className="max-w-sm text-sm text-zinc-400">
              Belum ada percakapan. Ucapkan <span className="text-zinc-100">“Hello Kira”</span> atau tulis perintah di
              bawah. Contoh: “Buka Brave”.
            </p>
          </div>
        ) : (
          agent.messages.map((message) => (
            <motion.div
              key={message.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.22 }}
              className={`flex gap-3 ${message.role === "user" ? "flex-row-reverse" : ""}`}
            >
              <div
                className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full border ${
                  message.role === "user"
                    ? "border-kira-line bg-kira-soft text-zinc-300"
                    : message.role === "system"
                      ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
                      : "border-kira-orange/40 bg-kira-orange/10 text-kira-orange"
                }`}
              >
                {message.role === "user" ? <User size={15} /> : <Sparkles size={15} />}
              </div>
              <div className={`max-w-[82%] ${message.role === "user" ? "text-right" : ""}`}>
                <div
                  className={`rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
                    message.role === "user"
                      ? "bg-kira-orange/15 text-zinc-100"
                      : message.role === "system"
                        ? "border border-kira-line bg-kira-soft/60 text-zinc-300"
                        : "border border-kira-line bg-kira-panel text-zinc-200"
                  }`}
                >
                  {message.text}
                </div>
                <div className="mt-1 flex items-center gap-2 text-[10px] uppercase tracking-widest text-zinc-600">
                  <span>{message.role === "user" ? "Kamu" : message.role === "system" ? "Agent" : "KIRA"}</span>
                  <span>{formatTime(message.at)}</span>
                  {message.source === "voice" ? <span className="text-sky-500">suara</span> : null}
                </div>
              </div>
            </motion.div>
          ))
        )}
        {agent.transcript ? (
          <div className="pl-11 text-xs italic text-zinc-500">Mendengar: “{agent.transcript}”</div>
        ) : null}
      </div>

      <div className="border-t border-kira-line/80 px-5 py-4">
        <div className="mb-3 flex flex-wrap gap-2">
          {EXAMPLES.map((example) => (
            <button
              key={example}
              type="button"
              disabled={!online}
              onClick={() => agent.sendCommand(example)}
              className="rounded-full border border-kira-line bg-kira-soft px-3 py-1 text-[11px] text-zinc-400 transition hover:border-kira-orange/40 hover:text-kira-orange disabled:opacity-40"
            >
              {example}
            </button>
          ))}
        </div>
        <form onSubmit={submit} className="flex items-center gap-2">
          <input
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder={online ? "Tulis perintah untuk KIRA..." : "Hubungkan Desktop Agent dulu"}
            disabled={!online}
            className="flex-1 rounded-xl border border-kira-line bg-kira-black px-4 py-2.5 text-sm text-zinc-100 outline-none placeholder:text-zinc-600 focus:border-kira-orange/60 disabled:opacity-50"
            aria-label="Perintah teks"
          />
          <button
            type="submit"
            disabled={!online || !text.trim()}
            className="flex items-center gap-2 rounded-xl bg-kira-orange px-4 py-2.5 text-sm font-medium text-black transition hover:bg-kira-orangeSoft disabled:opacity-40"
          >
            Kirim <CornerDownLeft size={14} />
          </button>
        </form>
      </div>
    </section>
  );
}
