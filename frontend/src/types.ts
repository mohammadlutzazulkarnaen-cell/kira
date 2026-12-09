export type AssistantState =
  | "idle"
  | "listening"
  | "processing"
  | "executing"
  | "speaking"
  | "success"
  | "error";

export type ConnectionState = "idle" | "connecting" | "online" | "offline" | "unauthorized";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  text: string;
  at: string;
  ok?: boolean;
  source?: string;
}

export interface ActivityItem {
  id: number | string;
  ts: string;
  action: string;
  status: string;
  detail: string;
  duration_ms?: number;
  source?: string;
}

export interface PendingConfirm {
  token: string;
  action: string;
  prompt: string;
  params: Record<string, unknown>;
}

export interface VoiceStatus {
  running?: boolean;
  mic_available?: boolean;
  mic_error?: string | null;
  stt_available?: boolean;
  stt_backend?: string;
  tts_available?: boolean;
  wake_word?: string;
  wake_enabled?: boolean;
  wake_hits?: number;
  always_listening?: boolean;
  last_text?: string;
  last_error?: string | null;
}

export interface Settings {
  wake_word_enabled: boolean;
  always_listening: boolean;
  wake_sensitivity: number;
  microphone_device: string;
  language: string;
  tts_enabled: boolean;
  tts_voice: string;
  tts_rate: number;
  tts_volume: number;
  ai_model: string;
  ai_base_url: string;
  startup_enabled: boolean;
  speak_browser_fallback: boolean;
  confirm_risky?: boolean;
  [key: string]: string | number | boolean | undefined;
}

export type Permissions = Record<string, boolean>;

export interface AgentApp {
  name: string;
  target: string;
  args: string;
  trusted: boolean;
}

export interface AgentStatus {
  app: string;
  version: string;
  state: string;
  detail: string;
  uptime_seconds: number;
  ai_enabled: boolean;
  ai_model: string;
  voice: VoiceStatus;
  clients: number;
  stop_active: boolean;
  pending_confirmations: number;
}

export interface VoiceOption {
  id: string;
  name: string;
  languages: string[];
  indonesian: boolean;
}

export interface MicDevice {
  id: number;
  name: string;
  channels: number;
  default: boolean;
}

export type AgentEvent =
  | { type: "hello"; app: string; version: string; state: AssistantState; settings: Settings; permissions: Permissions; voice: VoiceStatus; ai_enabled: boolean; stop_active?: boolean; history: RawHistory[]; conversation: { role: string; content: string }[] }
  | { type: "state"; state: AssistantState; detail: string }
  | { type: "message"; message: { role: "user" | "assistant"; text: string; at: string; ok?: boolean; source?: string; results?: ActionResult[] } }
  | { type: "activity"; item: { action: string; status: string; detail: string; duration_ms?: number; ts: string } }
  | { type: "transcript"; text: string; final: boolean; source: string }
  | { type: "speak"; text: string; via: "agent" | "browser" | "agent-pending" | "none" }
  | { type: "speech"; status: "start" | "end" }
  | { type: "settings"; settings: Settings; permissions: Permissions }
  | { type: "log"; level: "info" | "warn" | "error"; message: string }
  | { type: "control"; stop_active: boolean }
  | { type: "action_result"; result: ActionResult }
  | { type: "pong"; t: number };

export interface ActionResult {
  ok: boolean;
  message: string;
  action?: string;
  data?: Record<string, unknown>;
  needs_confirmation?: boolean;
  token?: string;
  prompt?: string;
  params?: Record<string, unknown>;
  duration_ms?: number;
}

export interface RawHistory {
  id: number;
  ts: string;
  source: string;
  action: string;
  status: string;
  message: string;
  duration_ms: number;
}
