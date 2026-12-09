# KIRA architecture

## Components

```
Browser (React)                     Local Desktop Agent (Python)
┌──────────────────┐   WebSocket   ┌──────────────────────────────┐
│ Dashboard        │◄─────────────►│ FastAPI + event hub          │
│ Conversation     │   REST /api   │ ├─ AI engine (LLM tools)     │
│ Settings         │               │ ├─ Command registry (33)     │
│ Watermark        │               │ ├─ Executor (validate,       │
└──────────────────┘               │ │   permission, confirm)     │
                                   │ ├─ SQLite history + settings │
                                   │ └─ Voice loop (independent)  │
                                   └──────────────┬───────────────┘
                                                  │
                                     Windows APIs, subprocess,
                                     pyautogui, pycaw, SAPI5
```

The website never runs Windows actions. It sends text and shows results.
The agent keeps working when the tab closes.

## Command flow

1. Input arrives from the website (`command` WebSocket message) or from the
   voice loop (wake word + Whisper transcript).
2. The AI engine chooses tools:
   - With `AI_API_KEY`: OpenAI-compatible chat completions with tool calling.
   - Without a key: local intent parser (`app/ai/fallback.py`).
3. The executor validates the action name, parameters, permission setting, and
   risk level.
4. High risk actions return `needs_confirmation` with a one-time token, and the
   website shows a dialog.
5. The handler runs in a worker thread with a timeout.
6. The real result goes back to the AI, to SQLite, and to the website.
   KIRA never reports success before the handler returns `ok: true`.
7. The reply is spoken: pyttsx3 in the agent, or browser `speechSynthesis` when
   agent TTS is not available.

## Events (WebSocket)

Server to client:

| Type | Meaning |
| --- | --- |
| `hello` | Snapshot: settings, voice status, recent history |
| `state` | idle / listening / processing / executing / speaking / success / error |
| `message` | User or assistant chat message, with execution results |
| `activity` | One registry action with status, message, duration |
| `transcript` | Speech recognition result |
| `speak` | Text to speak, `via: agent` or `via: browser` |
| `speech` | Speech start and end |
| `settings` | Settings changed |
| `log` | Agent warning or error |

Client to server: `command`, `action`, `stop`, `resume`, `stop_speech`, `ping`.

## REST

All `/api` routes except `/api/health` need the `X-Kira-Token` header.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Liveness |
| GET | `/api/status` | State, voice, AI mode, action list |
| GET/PUT | `/api/settings` | Settings and permissions |
| GET/POST | `/api/apps` | Application registry |
| DELETE | `/api/apps/{name}` | Remove an app |
| GET | `/api/history` | Command and conversation history |
| POST | `/api/confirm/{token}` | Run a confirmed action |
| POST | `/api/deny/{token}` | Cancel a pending action |
| POST | `/api/stop`, `/api/resume` | Emergency stop and resume |
| POST | `/api/speak`, `/api/speech/stop` | TTS control |
| POST | `/api/listen` | Start one manual listen cycle |
| GET | `/api/voices`, `/api/microphones` | Device lists |
| POST | `/api/startup` | Windows autostart on/off |
| GET | `/api/commands` | Command registry metadata |

## Security model

- **Localhost only**: uvicorn binds `127.0.0.1`. Change `KIRA_HOST` only if you
  add a real network policy.
- **Origin check**: browser origins must be in `KIRA_ALLOWED_ORIGINS`
  (localhost dev ports are included). Requests without an Origin header need a
  valid token anyway.
- **Token**: random 32-byte token in `data/auth_token.txt` or `KIRA_AUTH_TOKEN`.
  Compared with `hmac.compare_digest`.
- **No shell**: every action is a named handler. `subprocess` is used only with
  fixed binaries (`shutdown`) or a resolved executable path with no shell.
  Characters `& | > < ; ` $(` in targets are rejected.
- **Allowlist**: `application_registry` plus the built-in catalogue. Unknown apps
  are blocked unless the permission is on.
- **Path guard**: `resolve_path` resolves symlinks and checks that the result is
  inside an allowed root.
- **Permissions**: 10 toggles in `permission_settings`. A denied permission
  refuses the action before it runs.
- **Confirmation**: delete, move, rename, shutdown, restart. Tokens expire after
  180 seconds and are single use.
- **Timeout**: each handler runs with a deadline (20 s default, 20 s for file
  search).
- **Emergency stop**: sets a stop flag, clears pending confirmations, stops TTS.
  The next actions are refused until the user resumes.
- **Secrets**: API key and token live in environment variables or local files,
  never in SQLite or the browser database.

## Database (SQLite, `data/kira.db`)

`command_history`, `conversation_history`, `application_registry`,
`user_settings`, `permission_settings`.

## Voice loop

`app/voice/listener.py` is a daemon thread:

1. Wait for audio energy above the sensitivity threshold.
2. Record until 1.1 s of silence (max 12 s).
3. Transcribe with Whisper.
4. If the text contains a wake phrase, strip it and run the rest as a command.
   With only "hello kira", KIRA answers "Ya, saya di sini" and records the next
   utterance.
5. Run the command through the same engine as the website and speak the reply.

Manual listening from the microphone button skips the wake word.
