import { useEffect, useState } from "react";
import { Bot, Cable, ClipboardPaste, FolderCog, FolderOpen, Plug, Power, ShieldCheck, Volume2, Waves } from "lucide-react";
import type { AgentController } from "../hooks/useAgent";
import { Badge, Button, Card, SectionTitle, SelectRow, SliderRow, Toggle } from "../components/ui";
import type { MicDevice, VoiceOption } from "../types";

const PERMISSION_LABELS: Record<string, { label: string; description: string }> = {
  apps: { label: "Buka dan tutup aplikasi", description: "Izinkan KIRA menjalankan aplikasi terdaftar." },
  browser: { label: "Kontrol browser", description: "Buka website dan pencarian web." },
  files_read: { label: "Baca file dan folder", description: "Buka, tampilkan isi, dan cari file." },
  files_write: { label: "Ubah file", description: "Pindahkan atau ganti nama file." },
  destructive: { label: "Tindakan berisiko", description: "Hapus file dan tindakan merusak lain." },
  system_control: { label: "Kontrol sistem", description: "Volume, screenshot, kunci layar, pengaturan." },
  input_control: { label: "Keyboard dan mouse", description: "Tekan tombol, ketik teks, gerakkan kursor." },
  power: { label: "Shutdown dan restart", description: "Matikan atau mulai ulang laptop." },
  send_data: { label: "Kirim data keluar", description: "Izinkan data dikirim ke layanan luar." },
  untrusted_apps: { label: "Aplikasi belum terpercaya", description: "Jalankan aplikasi di luar daftar terpercaya." },
};

export function SettingsPage({ agent }: { agent: AgentController }) {
  const [url, setUrl] = useState(agent.agentUrl);
  const [tokenInput, setTokenInput] = useState(agent.token);
  const [voices, setVoices] = useState<VoiceOption[]>([]);
  const [mics, setMics] = useState<MicDevice[]>([]);
  const [micAvailable, setMicAvailable] = useState<boolean | null>(null);
  const [appForm, setAppForm] = useState({ name: "", target: "", args: "", trusted: true });
  const [appError, setAppError] = useState("");
  const [notice, setNotice] = useState("");
  const [startupBusy, setStartupBusy] = useState(false);
  const [testing, setTesting] = useState(false);
  const online = agent.connection === "online";

  useEffect(() => {
    if (!online) return;
    let active = true;
    void agent.api
      .voices()
      .then((data) => {
        if (active) setVoices(data.voices);
      })
      .catch(() => undefined);
    void agent.api
      .microphones()
      .then((data) => {
        if (!active) return;
        setMics(data.devices);
        setMicAvailable(data.available);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [agent.api, online]);

  const saveConnection = async () => {
    setNotice("");
    agent.saveConnection(url, tokenInput);
    setNotice("Konfigurasi koneksi disimpan. Status akan diperbarui otomatis.");
  };

  const fillToken = async () => {
    setNotice("");
    try {
      const data = await agent.api.authToken();
      setTokenInput(data.token);
      setNotice(`Token dari ${data.file} sudah diisi. Klik "Simpan dan hubungkan".`);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Gagal membaca token.");
    }
  };

  const openTokenFile = async () => {
    setNotice("");
    try {
      const result = await agent.api.openTokenFile();
      setNotice(result.message);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Gagal membuka file token.");
    }
  };

  const testVoice = async () => {
    setTesting(true);
    try {
      const result = await agent.api.speak("Halo, saya KIRA. Suara saya sudah siap membantu.");
      setNotice(result.spoken ? "Suara diputar oleh Desktop Agent." : "Desktop Agent tidak bisa memutar suara. Periksa log.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Tes suara gagal.");
    } finally {
      setTesting(false);
    }
  };

  const addApplication = async (event: React.FormEvent) => {
    event.preventDefault();
    setAppError("");
    if (!appForm.name.trim()) {
      setAppError("Nama aplikasi wajib diisi.");
      return;
    }
    try {
      await agent.addApp(appForm);
      setAppForm({ name: "", target: "", args: "", trusted: true });
      setNotice("Aplikasi ditambahkan ke registry.");
    } catch (error) {
      setAppError(error instanceof Error ? error.message : "Gagal menambah aplikasi.");
    }
  };

  const toggleStartup = async (value: boolean) => {
    setStartupBusy(true);
    try {
      await agent.setStartup(value);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Gagal mengubah startup.");
    } finally {
      setStartupBusy(false);
    }
  };

  const microphoneOptions = [
    { value: "default", label: "Default Windows" },
    ...mics.map((device) => ({ value: String(device.id), label: `${device.name}${device.default ? " (default)" : ""}` })),
  ];
  const voiceOptions = [
    { value: "", label: "Otomatis (utamakan bahasa Indonesia)" },
    ...voices.map((voice) => ({ value: voice.id, label: `${voice.name}${voice.indonesian ? " · Indonesia" : ""}` })),
  ];

  return (
    <div className="mx-auto w-full max-w-5xl space-y-5 px-4 pb-16 pt-5 sm:px-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-white">Pengaturan</h1>
          <p className="mt-1 text-sm text-zinc-500">
            Semua pengaturan disimpan di SQLite milik Desktop Agent, bukan di browser.
          </p>
        </div>
        <Badge tone={online ? "good" : "bad"}>{online ? "Agent terhubung" : "Agent offline"}</Badge>
      </div>

      {notice ? (
        <div className="rounded-xl border border-kira-orange/30 bg-kira-orange/10 px-4 py-3 text-xs text-kira-orange">
          {notice}
        </div>
      ) : null}

      <Card className="p-5">
        <SectionTitle
          title="Koneksi Desktop Agent"
          subtitle="Token ada di desktop-agent/data/auth_token.txt. Pakai tombol di bawah agar tidak perlu mencari folder."
          right={<Cable size={16} className="text-kira-orange" />}
        />
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <label className="block">
            <span className="text-sm text-zinc-300">Alamat agent</span>
            <input
              value={url}
              onChange={(event) => setUrl(event.target.value)}
              placeholder="http://127.0.0.1:8756"
              className="mt-2 w-full rounded-xl border border-kira-line bg-kira-black px-3 py-2 font-mono text-xs text-zinc-100 outline-none focus:border-kira-orange/60"
            />
          </label>
          <label className="block">
            <span className="text-sm text-zinc-300">Token autentikasi</span>
            <input
              value={tokenInput}
              onChange={(event) => setTokenInput(event.target.value)}
              placeholder="Tempel token dari auth_token.txt"
              className="mt-2 w-full rounded-xl border border-kira-line bg-kira-black px-3 py-2 font-mono text-xs text-zinc-100 outline-none focus:border-kira-orange/60"
            />
          </label>
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Button onClick={() => void saveConnection()}>
            <span className="inline-flex items-center gap-2">
              <Plug size={14} /> Simpan dan hubungkan
            </span>
          </Button>
          <Button variant="ghost" onClick={() => void fillToken()}>
            <span className="inline-flex items-center gap-2">
              <ClipboardPaste size={14} /> Isi token otomatis
            </span>
          </Button>
          <Button variant="ghost" onClick={() => void openTokenFile()}>
            <span className="inline-flex items-center gap-2">
              <FolderOpen size={14} /> Buka file token
            </span>
          </Button>
          <Button variant="ghost" onClick={() => void agent.refreshStatus()} disabled={!online}>
            Perbarui status
          </Button>
          <span className="text-xs text-zinc-500">Status: {agent.connection}</span>
        </div>
        {agent.connectionError ? <p className="mt-2 text-xs text-red-400">{agent.connectionError}</p> : null}
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="p-5">
          <SectionTitle title="Wake word" subtitle="Deteksi berjalan di Desktop Agent, bukan di browser." right={<Waves size={16} className="text-kira-orange" />} />
          <div className="mt-4 space-y-4">
            <Toggle
              label="Aktifkan wake word"
              description={`Ucapkan “${agent.voice.wake_word || "hello kira"}” untuk mulai mendengarkan.`}
              checked={Boolean(agent.settings.wake_word_enabled)}
              onChange={(value) => void agent.updateSettings({ wake_word_enabled: value })}
            />
            <Toggle
              label="Always listening"
              description="Mikrofon memantau wake word selama agent berjalan."
              checked={Boolean(agent.settings.always_listening)}
              onChange={(value) => void agent.updateSettings({ always_listening: value })}
            />
            <SliderRow
              label="Sensitivitas mikrofon"
              value={Number(agent.settings.wake_sensitivity ?? 0.5)}
              min={0}
              max={1}
              step={0.05}
              onChange={(value) => void agent.updateSettings({ wake_sensitivity: value })}
            />
            <p className="text-xs text-zinc-500">
              Wake word terdeteksi {agent.voice.wake_hits ?? 0} kali pada sesi ini.
              {agent.voice.last_error ? ` Terakhir: ${agent.voice.last_error}` : ""}
            </p>
          </div>
        </Card>

        <Card className="p-5">
          <SectionTitle title="Mikrofon dan bahasa" subtitle="STT memakai Whisper bila terpasang." />
          <div className="mt-4 space-y-4">
            <SelectRow
              label="Perangkat mikrofon"
              value={String(agent.settings.microphone_device ?? "default")}
              options={microphoneOptions}
              onChange={(value) => void agent.updateSettings({ microphone_device: value })}
              hint={micAvailable === false ? "sounddevice tidak terpasang. Jalankan: pip install sounddevice numpy" : `${mics.length} perangkat input terdeteksi.`}
            />
            <SelectRow
              label="Bahasa"
              value={String(agent.settings.language ?? "id-ID")}
              options={[
                { value: "id-ID", label: "Bahasa Indonesia" },
                { value: "en-US", label: "English" },
                { value: "auto", label: "Deteksi otomatis" },
              ]}
              onChange={(value) => void agent.updateSettings({ language: value })}
            />
            <div className="flex items-center justify-between text-xs text-zinc-500">
              <span>Backend STT: {agent.voice.stt_backend || "tidak tersedia"}</span>
              <Button variant="ghost" onClick={() => void agent.startListening()} disabled={!online}>
                Tes mikrofon
              </Button>
            </div>
          </div>
        </Card>

        <Card className="p-5">
          <SectionTitle title="Suara KIRA" subtitle="Text-to-speech memakai suara Windows." right={<Volume2 size={16} className="text-kira-orange" />} />
          <div className="mt-4 space-y-4">
            <Toggle
              label="Aktifkan respons suara"
              description="Matikan untuk mode senyap."
              checked={Boolean(agent.settings.tts_enabled)}
              onChange={(value) => void agent.updateSettings({ tts_enabled: value })}
            />
            <Toggle
              label="Fallback suara browser"
              description="Pakai SpeechSynthesis di browser bila TTS agent gagal."
              checked={Boolean(agent.settings.speak_browser_fallback)}
              onChange={(value) => void agent.updateSettings({ speak_browser_fallback: value })}
            />
            <SelectRow
              label="Suara"
              value={String(agent.settings.tts_voice ?? "")}
              options={voiceOptions}
              onChange={(value) => void agent.updateSettings({ tts_voice: value })}
              hint={voices.length === 0 ? "Daftar suara tersedia setelah agent terhubung." : undefined}
            />
            <SliderRow
              label="Kecepatan bicara"
              value={Number(agent.settings.tts_rate ?? 175)}
              min={100}
              max={260}
              onChange={(value) => void agent.updateSettings({ tts_rate: value })}
            />
            <SliderRow
              label="Volume respons"
              value={Math.round(Number(agent.settings.tts_volume ?? 1) * 100)}
              min={0}
              max={100}
              suffix="%"
              onChange={(value) => void agent.updateSettings({ tts_volume: value / 100 })}
            />
            <Button variant="ghost" onClick={() => void testVoice()} disabled={!online || testing}>
              {testing ? "Memutar..." : "Tes suara KIRA"}
            </Button>
          </div>
        </Card>

        <Card className="p-5">
          <SectionTitle title="AI API" subtitle="API key hanya dibaca dari environment agent." right={<Bot size={16} className="text-kira-orange" />} />
          <div className="mt-4 space-y-4">
            <div className="flex items-center justify-between rounded-xl border border-kira-line bg-kira-soft/60 px-3 py-2 text-xs">
              <span className="text-zinc-400">Status engine</span>
              <Badge tone={agent.aiEnabled ? "good" : "warn"}>
                {agent.aiEnabled ? "LLM aktif" : "Intent parser lokal"}
              </Badge>
            </div>
            <label className="block">
              <span className="text-sm text-zinc-300">Model</span>
              <input
                value={String(agent.settings.ai_model ?? "")}
                onChange={(event) => void agent.updateSettings({ ai_model: event.target.value })}
                placeholder={agent.aiModel || "gpt-4o-mini"}
                className="mt-2 w-full rounded-xl border border-kira-line bg-kira-black px-3 py-2 font-mono text-xs text-zinc-100 outline-none focus:border-kira-orange/60"
              />
            </label>
            <label className="block">
              <span className="text-sm text-zinc-300">Base URL</span>
              <input
                value={String(agent.settings.ai_base_url ?? "")}
                onChange={(event) => void agent.updateSettings({ ai_base_url: event.target.value })}
                placeholder="https://api.openai.com/v1"
                className="mt-2 w-full rounded-xl border border-kira-line bg-kira-black px-3 py-2 font-mono text-xs text-zinc-100 outline-none focus:border-kira-orange/60"
              />
            </label>
            <p className="text-xs text-zinc-500">
              Isi <code className="text-zinc-300">AI_API_KEY</code> di <code className="text-zinc-300">desktop-agent/.env</code>.
              Key tidak pernah disimpan di database atau dikirim ke website.
            </p>
          </div>
        </Card>
      </div>

      <Card className="p-5">
        <SectionTitle
          title="Daftar aplikasi"
          subtitle="Sesuaikan nama dan executable path. Aplikasi tak terdaftar tidak dijalankan."
          right={<FolderCog size={16} className="text-kira-orange" />}
        />
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="text-[10px] uppercase tracking-widest text-zinc-500">
              <tr>
                <th className="pb-2">Nama</th>
                <th className="pb-2">Target</th>
                <th className="pb-2">Trusted</th>
                <th className="pb-2" />
              </tr>
            </thead>
            <tbody className="divide-y divide-kira-line/60">
              {agent.apps.map((app) => (
                <tr key={app.name}>
                  <td className="py-2 pr-3 text-zinc-200">{app.name}</td>
                  <td className="py-2 pr-3 font-mono text-[11px] text-zinc-500">{app.target || "—"}</td>
                  <td className="py-2 pr-3">
                    <Badge tone={app.trusted ? "good" : "warn"}>{app.trusted ? "ya" : "tidak"}</Badge>
                  </td>
                  <td className="py-2 text-right">
                    <button
                      type="button"
                      onClick={() => void agent.removeApp(app.name)}
                      className="rounded-lg border border-kira-line px-2 py-1 text-[11px] text-zinc-400 hover:border-red-500/40 hover:text-red-300"
                    >
                      Hapus
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <form onSubmit={addApplication} className="mt-5 grid gap-3 sm:grid-cols-[1fr_1.4fr_1fr_auto]">
          <input
            value={appForm.name}
            onChange={(event) => setAppForm({ ...appForm, name: event.target.value })}
            placeholder="Nama, contoh: Discord"
            className="rounded-xl border border-kira-line bg-kira-black px-3 py-2 text-xs text-zinc-100 outline-none focus:border-kira-orange/60"
          />
          <input
            value={appForm.target}
            onChange={(event) => setAppForm({ ...appForm, target: event.target.value })}
            placeholder="Path exe atau alias"
            className="rounded-xl border border-kira-line bg-kira-black px-3 py-2 font-mono text-[11px] text-zinc-100 outline-none focus:border-kira-orange/60"
          />
          <input
            value={appForm.args}
            onChange={(event) => setAppForm({ ...appForm, args: event.target.value })}
            placeholder="Argumen (opsional)"
            className="rounded-xl border border-kira-line bg-kira-black px-3 py-2 font-mono text-[11px] text-zinc-100 outline-none focus:border-kira-orange/60"
          />
          <Button type="submit">Tambah</Button>
        </form>
        {appError ? <p className="mt-2 text-xs text-red-400">{appError}</p> : null}
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="p-5">
          <SectionTitle
            title="Izin tindakan"
            subtitle="Izin dimatikan berarti aksi ditolak sebelum dijalankan."
            right={<ShieldCheck size={16} className="text-kira-orange" />}
          />
          <div className="mt-4 space-y-3">
            {Object.entries(PERMISSION_LABELS).map(([key, meta]) => (
              <Toggle
                key={key}
                label={meta.label}
                description={meta.description}
                checked={Boolean(agent.permissions[key])}
                onChange={(value) => void agent.updatePermissions({ [key]: value })}
              />
            ))}
          </div>
        </Card>

        <div className="space-y-5">
          <Card className="p-5">
            <SectionTitle title="Startup otomatis" subtitle="Agent dijalankan otomatis saat login Windows." right={<Power size={16} className="text-kira-orange" />} />
            <div className="mt-4 space-y-3">
              <Toggle
                label="Jalankan saat login"
                description="Membuat shortcut KIRA-Agent.vbs di folder Startup Windows."
                checked={Boolean(agent.settings.startup_enabled)}
                disabled={!online || startupBusy}
                onChange={(value) => void toggleStartup(value)}
              />
              <p className="text-xs text-zinc-500">
                Bila dimatikan, agent tetap berjalan manual dengan perintah <code className="text-zinc-300">run.py</code>.
              </p>
            </div>
          </Card>

          <Card className="p-5">
            <SectionTitle title="Keamanan" subtitle="Batas akses yang selalu aktif." />
            <ul className="mt-3 space-y-2 text-xs text-zinc-500">
              <li>• Agent hanya menerima koneksi dari localhost dengan token.</li>
              <li>• Aksi memakai command registry, bukan shell bebas.</li>
              <li>• Path file dibatasi ke folder pengguna yang diizinkan.</li>
              <li>• Hapus file, shutdown, dan restart selalu minta konfirmasi.</li>
              <li>• Emergency stop menghentikan semua otomatisasi.</li>
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}
