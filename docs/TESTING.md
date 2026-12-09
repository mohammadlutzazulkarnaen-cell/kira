# Test report

Date: 2026-12-09. Machine: Windows, Python 3.13.7, Node 22.20.0.

## Automated checks

`desktop-agent/tests/smoke_test.py` — 12/12 passed:

| Check | Result |
| --- | --- |
| `/api/health` without token | 200 |
| `/api/status` without token | 401 |
| `/api/status` with token | 200, 33 actions registered |
| WebSocket with wrong token | rejected (HTTP 403 upgrade refused) |
| WebSocket handshake | `hello` snapshot received |
| "Berapa persen baterai laptopku?" | `system_status` → "Baterai laptop 80% (terisi listrik)." |
| "Ambil screenshot" | `take_screenshot`, file written to `Pictures\KIRA Screenshots` (1.0 MB PNG) |
| "Buka aplikasi yang tidak terpasang xyzapp" | `open_application` → real "not trusted / not found" error, no false success |
| "Naikkan volume" | `volume_up` → "Volume dinaikkan." |
| "Hapus file ..." | returns `needs_confirmation` with a token, no deletion |
| Deny confirmation | "Tindakan dibatalkan oleh pengguna.", file still exists |

`desktop-agent/tests/stt_test.py` — passed (faster-whisper, `small` model):

| Check | Result |
| --- | --- |
| WAV made with Windows SAPI: "Hello Kira, open notepad please" | 146 KB, 16 kHz path |
| Whisper transcript | "Hello Kira, open notepad please." |
| Wake word detection | true, remainder "open notepad please" |

`desktop-agent/tests/app_control_test.py` — passed:

| Check | Result |
| --- | --- |
| "Buka Paint" | process `mspaint.exe` started, result ok |
| "Tutup Paint" | process ended, result ok |

## Manual checks in the browser (127.0.0.1:8756)

| Check | Result |
| --- | --- |
| Website loads from the agent after `npm run build` | HTML and assets 200 |
| Header shows "Desktop Agent terhubung" with the token | yes |
| Typed command "Berapa persen baterai laptopku?" in the UI | reply "Saya cek status baterai Baterai laptop 80% (terisi listrik)." |
| Activity history updates | yes, with status, duration and source |
| Emergency Stop | `stop_active: true`, button becomes "Lanjutkan" |
| Command while stopped | refused: `status: stopped`, message "Emergency stop aktif..." |
| Resume | command works again |
| Settings page renders all 10 permission toggles, app registry, voice, KB, startup | yes |
| Watermark "Kira by Mohammad Lutza Zulkarnaen" at 0.5 opacity on both pages | yes |
| Origin check | request from `http://127.0.0.1:5173` allowed, `http://evil.example` -> 403 |
| Vite dev server | starts on 127.0.0.1:5173, HTTP 200 |
| Frontend typecheck + build | pass |
| Voice output via `POST /api/speak` | `{"ok": true, "spoken": true}` in 4.4 s (pyttsx3 / SAPI5) |
| Voice status at `/api/status` | `stt_backend: faster-whisper`, `mic_available: true`, `tts_available: true` |

## Application resolution on this machine

Resolved OK: Brave, Google Chrome, Visual Studio Code, Spotify, Notepad,
Task Manager, Calculator, Microsoft Edge.

## Not verified in this run

| Item | Why | How to verify |
| --- | --- | --- |
| Wake word from a live microphone | needs a person to speak into the mic | Say "Hello Kira", then a command |
| Real browser window (Brave/YouTube) | avoided to not disturb the user's open windows | "Buka Brave", then "Buka YouTube" |
| LLM tool calling | no `AI_API_KEY` set | Add the key, restart, ask an open question |
| Windows autostart | writes to the user Startup folder | Toggle "Jalankan saat login" in Settings |
| Shutdown/restart | would end the session | Ask "matikan laptop", check the confirmation dialog |

Speech notes: pyttsx3 owns a dedicated thread (COM needs one thread). A watchdog
cancels a hung utterance, and the browser `speechSynthesis` fallback speaks the
reply when the agent cannot. `POST /api/speak` was verified before this was
written; the first attempt with a cross-thread engine did hang, which is why the
thread model exists.
