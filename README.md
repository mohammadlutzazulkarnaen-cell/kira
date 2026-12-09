# KIRA — Your Personal AI Desktop Assistant

KIRA is a voice and text AI assistant for Windows. A website gives the interface.
A local Python agent does the real work on the laptop: it opens applications,
opens folders, controls volume, takes screenshots, and more.

Watermark: **Kira by Mohammad Lutza Zulkarnaen** (opacity 0.5).

> Note: the brief writes the owner name in two ways ("Mohammad" in section 1,
> "Muhammad" in section 9). The project owner is Mohammad Lutza Zulkarnaen, so
> the watermark uses "Mohammad". Change the string in
> `frontend/src/components/Watermark.tsx` if you want the other spelling.

## What it can do

| Area | Examples |
| --- | --- |
| Applications | "Buka Brave", "Buka Visual Studio Code", "Tutup Notepad" |
| Browser | "Buka YouTube", "Cari Google tentang kecerdasan buatan", "Buka tab baru" |
| Files | "Buka folder Downloads", "Tampilkan isi folder Pictures", "Cari file laporan" |
| System | "Naikkan volume", "Mute suara", "Kunci laptop", "Ambil screenshot", "Berapa persen baterai laptopku?" |
| Input | "Tekan Ctrl Shift Escape", "Pindahkan kursor ke tengah layar", "Ketikkan Halo Dunia" |
| Risky (confirm first) | "Hapus file ...", "Matikan laptop", "Restart laptop" |

KIRA answers in Indonesian or English, by text and by voice.

## Structure

```
kira/
├── frontend/          React + Vite + TypeScript + Tailwind + Framer Motion
├── desktop-agent/     Python 3 + FastAPI + WebSocket + SQLite
│   ├── app/core/      db, security, executor, event hub
│   ├── app/voice/     wake word, Whisper STT, TTS, microphone loop
│   ├── app/ai/        LLM tool calling + local intent parser
│   ├── app/commands/  command registry (33 actions)
│   ├── app/windows/   Windows helpers (apps, volume, screen, system)
│   └── tests/         smoke tests
├── docs/              setup, architecture, testing
└── README.md
```

## Quick start (Windows 10/11)

1. Start the Desktop Agent:

   ```bat
   cd kira\desktop-agent
   python -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   copy .env.example .env
   .venv\Scripts\python run.py
   ```

   The agent prints its token. The token is also saved in
   `desktop-agent\data\auth_token.txt`.

2. Start the website:

   ```bat
   cd kira\frontend
   npm install
   npm run dev
   ```

3. Open http://127.0.0.1:5173, go to **Pengaturan**, paste the token, and click
   **Simpan dan hubungkan**.

4. Say "Hello Kira" or type a command.

The agent can also serve the built website itself:
`npm run build`, then open http://127.0.0.1:8756.

Screenshots: [dashboard](docs/dashboard.png), [settings](docs/settings.png).

Full setup, including the voice packages and AI key, is in
[docs/SETUP.md](docs/SETUP.md). Security model and protocol are in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Voice and AI need extra setup

- Speech recognition needs `faster-whisper` (or `openai-whisper`) plus
  `sounddevice` and `numpy`. Without them, text commands still work.
- The AI brain needs `AI_API_KEY` in `desktop-agent/.env`. Without it, KIRA uses
  the built-in Indonesian/English intent parser. That parser covers common
  commands, but it is not a general language model.
- Wake word detection needs only a microphone and Whisper. It matches the
  transcript of an utterance against "hello kira" and its variants. A custom
  openWakeWord model can be added with `KIRA_WAKE_MODEL`.

## Safety rules

- The agent listens on 127.0.0.1 only, and every request needs the token.
- AI never gets a shell. It can call only the actions in the command registry.
- File actions stay inside Desktop, Documents, Downloads, Pictures, Music,
  Videos, OneDrive and extra folders set with `KIRA_ALLOWED_DIRS`.
- Delete, move, rename, shutdown and restart ask for confirmation in the UI.
- **Emergency Stop** in the header stops all automation and pending confirmations.
- API keys are read from environment variables, never stored in SQLite.
