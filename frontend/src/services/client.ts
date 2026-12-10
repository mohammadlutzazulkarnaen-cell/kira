import type {
  AgentApp,
  AgentStatus,
  ActionResult,
  MicDevice,
  Permissions,
  RawHistory,
  Settings,
  VoiceOption,
} from "../types";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export class AgentApi {
  constructor(
    public readonly url: string,
    public readonly token: string,
  ) {}

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    let response: Response;
    try {
      response = await fetch(`${this.url}${path}`, {
        ...init,
        headers: {
          "Content-Type": "application/json",
          "X-Kira-Token": this.token,
          ...(init.headers || {}),
        },
      });
    } catch {
      throw new ApiError("Tidak bisa menghubungi Desktop Agent.", 0);
    }
    if (response.status === 401) throw new ApiError("Token tidak valid.", 401);
    if (!response.ok) {
      let detail = `HTTP ${response.status}`;
      try {
        const data = (await response.json()) as { detail?: string };
        if (data.detail) detail = data.detail;
      } catch {
        /* ignore */
      }
      throw new ApiError(detail, response.status);
    }
    return (await response.json()) as T;
  }

  health() {
    return this.request<{ status: string; app: string; version: string }>("/api/health");
  }

  status() {
    return this.request<AgentStatus>("/api/status");
  }

  authToken() {
    return this.request<{ token: string; file: string }>("/api/token");
  }

  openTokenFile() {
    return this.request<{ ok: boolean; message: string }>("/api/token/open", { method: "POST" });
  }

  settings() {
    return this.request<{ settings: Settings; permissions: Permissions }>("/api/settings");
  }

  saveSettings(payload: { settings?: Partial<Settings>; permissions?: Permissions }) {
    return this.request<{ ok: boolean; settings: Settings; permissions: Permissions }>("/api/settings", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  apps() {
    return this.request<{ apps: AgentApp[] }>("/api/apps");
  }

  saveApp(app: AgentApp) {
    return this.request<{ ok: boolean; apps: AgentApp[] }>("/api/apps", {
      method: "POST",
      body: JSON.stringify(app),
    });
  }

  deleteApp(name: string) {
    return this.request<{ ok: boolean; apps: AgentApp[] }>(`/api/apps/${encodeURIComponent(name)}`, {
      method: "DELETE",
    });
  }

  history(limit = 50) {
    return this.request<{ commands: RawHistory[]; conversation: { role: string; content: string }[] }>(
      `/api/history?limit=${limit}`,
    );
  }

  voices() {
    return this.request<{ voices: VoiceOption[]; tts_available: boolean }>("/api/voices");
  }

  microphones() {
    return this.request<{ devices: MicDevice[]; available: boolean }>("/api/microphones");
  }

  confirm(token: string) {
    return this.request<ActionResult>(`/api/confirm/${encodeURIComponent(token)}`, { method: "POST" });
  }

  deny(token: string) {
    return this.request<{ ok: boolean; message: string }>(`/api/deny/${encodeURIComponent(token)}`, {
      method: "POST",
    });
  }

  stop() {
    return this.request<{ ok: boolean; message: string }>("/api/stop", { method: "POST" });
  }

  resume() {
    return this.request<{ ok: boolean; message: string }>("/api/resume", { method: "POST" });
  }

  stopSpeech() {
    return this.request<{ ok: boolean }>("/api/speech/stop", { method: "POST" });
  }

  listen() {
    return this.request<{ ok: boolean; message: string }>("/api/listen", { method: "POST" });
  }

  startup(enabled: boolean) {
    return this.request<{ ok: boolean; message: string }>("/api/startup", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    });
  }

  speak(text: string) {
    return this.request<{ ok: boolean; spoken: boolean }>("/api/speak", {
      method: "POST",
      body: JSON.stringify({ text }),
    });
  }
}

export function wsUrl(baseUrl: string, token: string): string {
  const normalized = baseUrl.replace(/\/$/, "");
  const scheme = normalized.replace(/^http/, "ws");
  return `${scheme}/ws?token=${encodeURIComponent(token)}`;
}
