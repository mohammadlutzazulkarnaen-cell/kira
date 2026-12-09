import { Cpu, Ear, Mic, Radio, Volume2 } from "lucide-react";
import type { AgentController } from "../hooks/useAgent";
import { STATE_META } from "../lib/state";
import { AssistantOrb } from "../components/AssistantOrb";
import { Waveform } from "../components/Waveform";
import { Conversation } from "../components/Conversation";
import { ActivityHistory } from "../components/ActivityHistory";
import { ConnectionBanner } from "../components/ConnectionBanner";
import { Card } from "../components/ui";

function StatusChip({ icon, label, value, ok }: { icon: React.ReactNode; label: string; value: string; ok: boolean }) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-kira-line bg-kira-soft/60 px-3 py-2">
      <span className={ok ? "text-kira-orange" : "text-zinc-600"}>{icon}</span>
      <div className="leading-tight">
        <div className="text-[10px] uppercase tracking-widest text-zinc-500">{label}</div>
        <div className={`text-xs ${ok ? "text-zinc-200" : "text-zinc-500"}`}>{value}</div>
      </div>
    </div>
  );
}

export function Dashboard({ agent }: { agent: AgentController }) {
  const online = agent.connection === "online";
  const meta = STATE_META[agent.state];
  const busy = agent.state === "listening" || agent.state === "processing" || agent.state === "executing" || agent.state === "speaking";
  const micOk = Boolean(agent.voice.mic_available && agent.voice.stt_available);
  const ttsOk = Boolean(agent.voice.tts_available);

  const onOrbClick = () => {
    if (!online) return;
    if (agent.state === "speaking") void agent.stopSpeech();
    else void agent.startListening();
  };

  return (
    <div className="mx-auto w-full max-w-7xl space-y-5 px-4 pb-16 pt-5 sm:px-6">
      <ConnectionBanner agent={agent} />

      <Card className="grid-bg overflow-hidden">
        <div className="grid gap-6 p-6 lg:grid-cols-[220px_1fr_300px] lg:items-center">
          <div className="flex justify-center">
            <AssistantOrb state={agent.state} connected={online} onPrimary={onOrbClick} />
          </div>

          <div className="text-center lg:text-left">
            <div className="flex items-center justify-center gap-2 lg:justify-start">
              <span className={`h-2 w-2 rounded-full ${meta.dot} ${busy ? "animate-pulse" : ""}`} />
              <span className={`text-xs font-medium uppercase tracking-[0.24em] ${meta.text}`}>{meta.label}</span>
            </div>
            <h1 className="mt-3 text-2xl font-semibold tracking-tight text-white sm:text-3xl">
              Your Personal AI Assistant
            </h1>
            <p className="mt-2 max-w-lg text-sm text-zinc-400">
              {agent.detail || meta.hint} Ucapkan <span className="text-zinc-200">“Hello Kira”</span> atau tekan tombol
              mikrofon. Perintah dijalankan langsung oleh Desktop Agent di laptop ini.
            </p>
            <div className="mt-4">
              <Waveform state={agent.state} />
            </div>
            <div className="mt-1 flex flex-wrap justify-center gap-2 lg:justify-start">
              <button
                type="button"
                onClick={() => void agent.startListening()}
                disabled={!online || !micOk}
                className="rounded-xl border border-kira-line bg-kira-soft px-3 py-1.5 text-xs text-zinc-300 transition hover:border-kira-orange/40 hover:text-kira-orange disabled:opacity-40"
              >
                Dengarkan sekarang
              </button>
              <button
                type="button"
                onClick={() => void agent.stopSpeech()}
                disabled={!online}
                className="rounded-xl border border-kira-line bg-kira-soft px-3 py-1.5 text-xs text-zinc-300 transition hover:border-kira-orange/40 hover:text-kira-orange disabled:opacity-40"
              >
                Hentikan suara
              </button>
            </div>
          </div>

          <div className="grid gap-2">
            <StatusChip
              icon={<Radio size={16} />}
              label="Desktop Agent"
              value={online ? "Terhubung" : "Tidak terhubung"}
              ok={online}
            />
            <StatusChip
              icon={<Ear size={16} />}
              label="Wake word"
              value={
                agent.voice.wake_enabled === false
                  ? "Nonaktif"
                  : !online
                    ? "Menunggu agent"
                    : micOk
                      ? `Aktif · ${agent.voice.wake_word || "hello kira"}`
                      : "Butuh Whisper dan mikrofon"
              }
              ok={online && micOk && agent.voice.wake_enabled !== false}
            />
            <StatusChip
              icon={<Mic size={16} />}
              label="Speech recognition"
              value={micOk ? `${agent.voice.stt_backend || "whisper"} siap` : "Tidak tersedia"}
              ok={micOk}
            />
            <StatusChip
              icon={<Volume2 size={16} />}
              label="Suara KIRA"
              value={ttsOk ? "pyttsx3 siap" : "Fallback suara browser"}
              ok={online}
            />
            <StatusChip
              icon={<Cpu size={16} />}
              label="AI engine"
              value={agent.aiEnabled ? agent.aiModel || "LLM aktif" : "Intent parser lokal"}
              ok={online}
            />
          </div>
        </div>
      </Card>

      <div className="grid gap-5 lg:grid-cols-[1.7fr_1fr]">
        <Conversation agent={agent} />
        <div className="space-y-5">
          <ActivityHistory items={agent.activity} />
          <Card className="p-5">
            <h2 className="text-sm font-semibold uppercase tracking-widest text-zinc-200">Log agent</h2>
            <div className="mt-3 space-y-2">
              {agent.logs.length === 0 ? (
                <p className="text-xs text-zinc-500">Tidak ada peringatan. Agent berjalan normal.</p>
              ) : (
                agent.logs.map((log, index) => (
                  <p key={`${index}-${log}`} className="text-[11px] leading-relaxed text-zinc-500">
                    <span className="mr-2 text-kira-orange">•</span>
                    {log}
                  </p>
                ))
              )}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
