import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AgentApi, ApiError, wsUrl } from "../services/client";
import type {
  ActivityItem,
  AgentApp,
  AssistantState,
  ChatMessage,
  ConnectionState,
  PendingConfirm,
  Permissions,
  Settings,
  VoiceStatus,
} from "../types";

const URL_KEY = "kira.agentUrl";
const TOKEN_KEY = "kira.agentToken";
const DEFAULT_URL = "http://127.0.0.1:8756";

export const DEFAULT_SETTINGS: Settings = {
  wake_word_enabled: true,
  always_listening: true,
  wake_sensitivity: 0.5,
  microphone_device: "default",
  language: "id-ID",
  tts_enabled: true,
  tts_voice: "",
  tts_rate: 175,
  tts_volume: 1,
  ai_model: "",
  ai_base_url: "",
  startup_enabled: false,
  speak_browser_fallback: true,
};

function makeId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `id-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function toActivity(raw: {
  id?: number;
  ts: string;
  action: string;
  status: string;
  message?: string;
  detail?: string;
  duration_ms?: number;
  source?: string;
}): ActivityItem {
  return {
    id: raw.id ?? makeId(),
    ts: raw.ts,
    action: raw.action,
    status: raw.status,
    detail: raw.message ?? raw.detail ?? "",
    duration_ms: raw.duration_ms,
    source: raw.source,
  };
}

export function useAgent() {
  const [agentUrl, setAgentUrl] = useState<string>(() => localStorage.getItem(URL_KEY) || DEFAULT_URL);
  const [token, setToken] = useState<string>(() => localStorage.getItem(TOKEN_KEY) || "");
  const [connection, setConnection] = useState<ConnectionState>("idle");
  const [connectionError, setConnectionError] = useState<string>("");
  const [state, setState] = useState<AssistantState>("idle");
  const [detail, setDetail] = useState<string>("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activity, setActivity] = useState<ActivityItem[]>([]);
  const [settings, setSettings] = useState<Settings>(DEFAULT_SETTINGS);
  const [permissions, setPermissions] = useState<Permissions>({});
  const [voice, setVoice] = useState<VoiceStatus>({});
  const [apps, setApps] = useState<AgentApp[]>([]);
  const [aiEnabled, setAiEnabled] = useState(false);
  const [aiModel, setAiModel] = useState("");
  const [transcript, setTranscript] = useState("");
  const [pendingConfirm, setPendingConfirm] = useState<PendingConfirm | null>(null);
  const [stopActive, setStopActive] = useState(false);
  const [logs, setLogs] = useState<string[]>([]);

  const socketRef = useRef<WebSocket | null>(null);
  const reconnectRef = useRef<number | null>(null);
  const settingsRef = useRef<Settings>(settings);
  const closedRef = useRef(false);
  const attemptRef = useRef(0);

  useEffect(() => {
    settingsRef.current = settings;
  }, [settings]);

  const api = useMemo(() => new AgentApi(agentUrl, token), [agentUrl, token]);

  const addLog = useCallback((message: string) => {
    setLogs((previous) => [message, ...previous].slice(0, 12));
  }, []);

  const speakWithBrowser = useCallback(
    (text: string) => {
      if (!text || typeof window === "undefined" || !("speechSynthesis" in window)) return;
      if (!settingsRef.current.tts_enabled || !settingsRef.current.speak_browser_fallback) return;
      try {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(text);
        const lang = settingsRef.current.language === "en-US" ? "en-US" : "id-ID";
        utterance.lang = lang;
        utterance.rate = Math.min(1.6, Math.max(0.7, (settingsRef.current.tts_rate || 175) / 175));
        utterance.volume = Math.min(1, Math.max(0, settingsRef.current.tts_volume ?? 1));
        const voices = window.speechSynthesis.getVoices();
        const match =
          voices.find((item) => item.lang.toLowerCase() === lang.toLowerCase()) ||
          voices.find((item) => item.lang.toLowerCase().startsWith(lang.slice(0, 2)));
        if (match) utterance.voice = match;
        window.speechSynthesis.speak(utterance);
      } catch {
        /* ignore */
      }
    },
    [],
  );

  const refreshApps = useCallback(async () => {
    try {
      const data = await api.apps();
      setApps(data.apps);
    } catch {
      /* handled by connection state */
    }
  }, [api]);

  const connect = useCallback(() => {
    closedRef.current = false;
    if (socketRef.current) {
      socketRef.current.close();
      socketRef.current = null;
    }
    if (!token) {
      setConnection("idle");
      setConnectionError("Masukkan token dari data/auth_token.txt.");
      return;
    }
    setConnection("connecting");
    setConnectionError("");
    let socket: WebSocket;
    try {
      socket = new WebSocket(wsUrl(agentUrl, token));
    } catch {
      setConnection("offline");
      setConnectionError("URL agent tidak valid.");
      return;
    }
    socketRef.current = socket;

    socket.onopen = () => {
      attemptRef.current = 0;
      setConnection("online");
      setConnectionError("");
    };
    socket.onmessage = (event) => {
      let payload: unknown;
      try {
        payload = JSON.parse(event.data as string);
      } catch {
        return;
      }
      const data = payload as Record<string, unknown>;
      const type = data.type as string;
      if (type === "hello") {
        setConnection("online");
        setState((data.state as AssistantState) || "idle");
        setSettings({ ...DEFAULT_SETTINGS, ...(data.settings as Settings) });
        setPermissions((data.permissions as Permissions) || {});
        setVoice((data.voice as VoiceStatus) || {});
        setAiEnabled(Boolean(data.ai_enabled));
        setStopActive(Boolean(data.stop_active));
        const conversation = (data.conversation as { role: string; content: string }[]) || [];
        setMessages(
          conversation
            .filter((item) => item.role === "user" || item.role === "assistant")
            .map((item) => ({
              id: makeId(),
              role: item.role as "user" | "assistant",
              text: item.content,
              at: new Date().toISOString(),
            })),
        );
        const history = (data.history as { id: number; ts: string; source: string; action: string; status: string; message: string; duration_ms: number }[]) || [];
        setActivity(history.map(toActivity));
      } else if (type === "state") {
        setState((data.state as AssistantState) || "idle");
        setDetail((data.detail as string) || "");
      } else if (type === "message") {
        const message = data.message as {
          role: "user" | "assistant";
          text: string;
          at: string;
          ok?: boolean;
          source?: string;
          results?: { needs_confirmation?: boolean; token?: string; prompt?: string; params?: Record<string, unknown>; action?: string }[];
        };
        setMessages((previous) => [
          ...previous,
          {
            id: makeId(),
            role: message.role,
            text: message.text,
            at: message.at || new Date().toISOString(),
            ok: message.ok,
            source: message.source,
          },
        ]);
        if (message.role === "user") setTranscript("");
        const confirmResult = message.results?.find((item) => item.needs_confirmation && item.token);
        if (confirmResult) {
          setPendingConfirm({
            token: String(confirmResult.token),
            action: String(confirmResult.action || ""),
            prompt: String(confirmResult.prompt || "Setujui tindakan ini?"),
            params: confirmResult.params || {},
          });
        }
      } else if (type === "activity") {
        setActivity((previous) => [toActivity(data.item as never), ...previous].slice(0, 80));
      } else if (type === "transcript") {
        setTranscript(String(data.text || ""));
      } else if (type === "speak") {
        const via = data.via as string;
        if (via === "browser") speakWithBrowser(String(data.text || ""));
      } else if (type === "speech") {
        if (data.status === "start") setState("speaking");
      } else if (type === "control") {
        setStopActive(Boolean(data.stop_active));
      } else if (type === "settings") {
        setSettings({ ...DEFAULT_SETTINGS, ...(data.settings as Settings) });
        setPermissions((data.permissions as Permissions) || {});
      } else if (type === "log") {
        const message = String(data.message || "");
        if (message) addLog(message);
      } else if (type === "action_result") {
        const result = data.result as { ok: boolean; message: string };
        setMessages((previous) => [
          ...previous,
          {
            id: makeId(),
            role: "system",
            text: result.message,
            at: new Date().toISOString(),
            ok: result.ok,
          },
        ]);
      }
    };
    socket.onclose = (event) => {
      socketRef.current = null;
      if (closedRef.current) return;
      if (event.code === 4401) {
        closedRef.current = true;
        setConnection("unauthorized");
        setConnectionError("Token ditolak Desktop Agent. Periksa token di Pengaturan.");
        return;
      }
      setConnection((current) => (current === "unauthorized" ? current : "offline"));
      attemptRef.current += 1;
      if (attemptRef.current === 1) {
        setConnectionError("Koneksi ke Desktop Agent terputus. Mencoba lagi...");
      }
      const delay = Math.min(5000, 800 * attemptRef.current);
      reconnectRef.current = window.setTimeout(() => connect(), delay);
    };
    socket.onerror = () => {
      setConnection((current) => (current === "online" ? current : "offline"));
    };
  }, [addLog, agentUrl, speakWithBrowser, token]);

  useEffect(() => {
    if (!token) {
      setConnection("idle");
      setConnectionError("Belum ada token. Salin token dari data/auth_token.txt pada Desktop Agent.");
      return;
    }
    closedRef.current = false;
    connect();
    return () => {
      closedRef.current = true;
      if (reconnectRef.current) window.clearTimeout(reconnectRef.current);
      if (socketRef.current) socketRef.current.close();
      socketRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agentUrl, token]);

  useEffect(() => {
    if (connection !== "online") return;
    void refreshApps();
  }, [connection, refreshApps]);

  const saveConnection = useCallback((url: string, nextToken: string) => {
    const cleanUrl = url.trim().replace(/\/$/, "") || DEFAULT_URL;
    localStorage.setItem(URL_KEY, cleanUrl);
    localStorage.setItem(TOKEN_KEY, nextToken.trim());
    setAgentUrl(cleanUrl);
    setToken(nextToken.trim());
  }, []);

  const sendCommand = useCallback(
    (text: string) => {
      const cleaned = text.trim();
      if (!cleaned) return;
      const socket = socketRef.current;
      if (!socket || socket.readyState !== WebSocket.OPEN) {
        addLog("Desktop Agent belum terhubung. Perintah tidak terkirim.");
        setMessages((previous) => [
          ...previous,
          {
            id: makeId(),
            role: "system",
            text: "Desktop Agent belum terhubung. Perintah tidak terkirim.",
            at: new Date().toISOString(),
            ok: false,
          },
        ]);
        return;
      }
      socket.send(JSON.stringify({ type: "command", text: cleaned }));
    },
    [addLog],
  );

  const confirm = useCallback(async () => {
    if (!pendingConfirm) return;
    const target = pendingConfirm;
    setPendingConfirm(null);
    try {
      const result = await api.confirm(target.token);
      setMessages((previous) => [
        ...previous,
        {
          id: makeId(),
          role: "system",
          text: result.message || "Tindakan dijalankan.",
          at: new Date().toISOString(),
          ok: result.ok,
        },
      ]);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Konfirmasi gagal.";
      addLog(message);
    }
  }, [addLog, api, pendingConfirm]);

  const deny = useCallback(async () => {
    if (!pendingConfirm) return;
    const target = pendingConfirm;
    setPendingConfirm(null);
    try {
      const result = await api.deny(target.token);
      setMessages((previous) => [
        ...previous,
        {
          id: makeId(),
          role: "system",
          text: result.message || "Tindakan dibatalkan.",
          at: new Date().toISOString(),
          ok: true,
        },
      ]);
    } catch (error) {
      addLog(error instanceof Error ? error.message : "Gagal membatalkan.");
    }
  }, [addLog, api, pendingConfirm]);

  const stop = useCallback(async () => {
    try {
      const result = await api.stop();
      setStopActive(true);
      setPendingConfirm(null);
      addLog(result.message);
    } catch (error) {
      addLog(error instanceof Error ? error.message : "Gagal menghentikan agent.");
    }
  }, [addLog, api]);

  const resume = useCallback(async () => {
    try {
      await api.resume();
      setStopActive(false);
      addLog("Agent aktif kembali.");
    } catch (error) {
      addLog(error instanceof Error ? error.message : "Gagal melanjutkan agent.");
    }
  }, [addLog, api]);

  const stopSpeech = useCallback(async () => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) window.speechSynthesis.cancel();
    try {
      await api.stopSpeech();
    } catch {
      /* agent may be offline */
    }
  }, [api]);

  const startListening = useCallback(async () => {
    try {
      const result = await api.listen();
      if (!result.ok) addLog(result.message);
    } catch (error) {
      addLog(error instanceof Error ? error.message : "Mikrofon tidak tersedia.");
    }
  }, [addLog, api]);

  const updateSettings = useCallback(
    async (patch: Partial<Settings>) => {
      const next = { ...settingsRef.current, ...patch };
      setSettings(next);
      try {
        const result = await api.saveSettings({ settings: patch });
        setSettings({ ...DEFAULT_SETTINGS, ...result.settings });
      } catch (error) {
        addLog(error instanceof Error ? error.message : "Gagal menyimpan pengaturan.");
      }
    },
    [addLog, api],
  );

  const updatePermissions = useCallback(
    async (patch: Permissions) => {
      setPermissions((previous) => ({ ...previous, ...patch }));
      try {
        const result = await api.saveSettings({ permissions: patch });
        setPermissions(result.permissions);
      } catch (error) {
        addLog(error instanceof Error ? error.message : "Gagal menyimpan izin.");
      }
    },
    [addLog, api],
  );

  const addApp = useCallback(
    async (app: AgentApp) => {
      const result = await api.saveApp(app);
      setApps(result.apps);
    },
    [api],
  );

  const removeApp = useCallback(
    async (name: string) => {
      const result = await api.deleteApp(name);
      setApps(result.apps);
    },
    [api],
  );

  const setStartup = useCallback(
    async (enabled: boolean) => {
      const result = await api.startup(enabled);
      if (!result.ok) throw new ApiError(result.message, 400);
      setSettings((previous) => ({ ...previous, startup_enabled: enabled }));
      addLog(result.message);
    },
    [addLog, api],
  );

  const refreshStatus = useCallback(async () => {
    try {
      const status = await api.status();
      setState(status.state as AssistantState);
      setDetail(status.detail);
      setVoice(status.voice);
      setAiEnabled(status.ai_enabled);
      setAiModel(status.ai_model);
      setStopActive(status.stop_active);
    } catch {
      /* ignore */
    }
  }, [api]);

  return {
    agentUrl,
    token,
    connection,
    connectionError,
    totalAttempts: attemptRef.current,
    state,
    detail,
    messages,
    activity,
    settings,
    permissions,
    voice,
    apps,
    aiEnabled,
    aiModel,
    transcript,
    pendingConfirm,
    stopActive,
    logs,
    api,
    saveConnection,
    sendCommand,
    confirm,
    deny,
    stop,
    resume,
    stopSpeech,
    startListening,
    updateSettings,
    updatePermissions,
    addApp,
    removeApp,
    setStartup,
    refreshStatus,
    refreshApps,
  };
}

export type AgentController = ReturnType<typeof useAgent>;
