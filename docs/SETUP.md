# KIRA setup guide (Windows 10/11)

## 1. Requirements

- Windows 10 or Windows 11
- Python 3.10 – 3.13
- Node.js 18 or newer
- A microphone for voice commands

## 2. Desktop Agent

```bat
cd kira\desktop-agent
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python run.py
```

`run.py` prints:

```
 Website   : http://127.0.0.1:8756
 Token file: ...\desktop-agent\data\auth_token.txt
 Token     : <random token>
```

Keep the token private. Every API call and WebSocket connection needs it.

### Voice packages

`requirements.txt` includes `sounddevice`, `numpy` and `faster-whisper`.
If you install a minimal set, install them later:

```bat
.venv\Scripts\pip install sounddevice numpy faster-whisper
```

The first transcription downloads the Whisper model (`small` by default,
about 500 MB). Change the model with `KIRA_WHISPER_MODEL` in `.env`
(`tiny`, `base`, `small`, `medium`).

Check voice status in the dashboard or at `/api/status`. `stt_available` must be
`true` for voice commands.

### AI engine

Add your key to `.env`:

```
AI_API_KEY=sk-...
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
```

Any OpenAI-compatible endpoint works. Restart the agent after a change.
Without a key, KIRA answers with the local intent parser, which understands
common Indonesian and English commands but does not handle open questions.

### Wake word

Default phrases: "hello kira", "hai kira", "halo kira", "hey kira", "kira".
Tune them with `KIRA_WAKE_VARIANTS`.

The listener runs in the agent process, so it keeps working when the browser tab
is closed or minimized. The website only shows status and results.

Optional dedicated openWakeWord model:

1. Train or download a `hello_kira.onnx` model.
2. Set `KIRA_WAKE_MODEL=C:\path\to\hello_kira.onnx` in `.env`.
3. Install `pip install openwakeword`.

The project does not ship a trained model, because a wake word model is made
from recorded samples. Phrase mode works without one.

### Autostart

The **Startup otomatis** toggle in Settings writes
`KIRA-Agent.vbs` into the Windows Startup folder. That file starts the agent
hidden at login. Turning the toggle off deletes the file.

## 3. Website

Development server:

```bat
cd kira\frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173.

Production build served by the agent:

```bat
cd kira\frontend
npm run build
```

Then restart the agent and open http://127.0.0.1:8756.

### Connect

1. Open **Pengaturan**.
2. Set **Alamat agent** (default `http://127.0.0.1:8756`).
3. Paste the token from `desktop-agent\data\auth_token.txt`.
4. Click **Simpan dan hubungkan**. The header shows "Desktop Agent terhubung".

The token is stored in `localStorage` of the browser, not in the database.

## 4. Application list

The agent seeds Brave, Chrome, Edge, VS Code, Notepad, Calculator, Task Manager,
Spotify, File Explorer and Windows Settings. Names are resolved in this order:

1. Entry in `application_registry` (Settings > Daftar aplikasi)
2. Built-in catalogue with common install paths
3. `PATH` lookup
4. Windows `App Paths` registry
5. Start Menu shortcut
6. Microsoft Store execution alias (`%LOCALAPPDATA%\Microsoft\WindowsApps`)

If an app is installed in a custom place, add it in Settings with the full
`.exe` path. Unknown apps are refused unless the "Aplikasi belum terpercaya"
permission is on.

## 5. Files

Allowed roots: Desktop, Documents, Downloads, Pictures, Music, Videos, OneDrive,
and the screenshot folder. Add more folders in `.env`:

```
KIRA_ALLOWED_DIRS=D:\Project,D:\Kerja
```

Screenshots go to `%USERPROFILE%\Pictures\KIRA Screenshots`.

## 6. Troubleshooting

| Problem | Fix |
| --- | --- |
| Header says "Token salah" | Copy the token again. It changes only when `auth_token.txt` is deleted. |
| "Desktop Agent offline" | Start `run.py`. Check the port with `netstat -ano | findstr 8756`. |
| Microphone not available | Install `sounddevice` and check Windows privacy settings for microphone access. |
| Speech not recognized | Use a quieter room, raise sensitivity, use the `small` or `medium` Whisper model. |
| Voice replies missing | The agent falls back to browser speech. Check the Windows sound device. |
| App not found | Add the executable path in Settings > Daftar aplikasi. |
| Volume command has no effect | Install `pycaw` (`pip install pycaw`). Up/down/mute also use Windows media keys. |
| Port already in use | Set `KIRA_PORT` in `.env` and set the same URL in the website settings. |
