import type { AssistantState } from "../types";

export interface StateMeta {
  label: string;
  hint: string;
  dot: string;
  text: string;
}

export const STATE_META: Record<AssistantState, StateMeta> = {
  idle: {
    label: "Idle",
    hint: "Menunggu wake word “Hello Kira”.",
    dot: "bg-zinc-500",
    text: "text-zinc-400",
  },
  listening: {
    label: "Listening",
    hint: "KIRA sedang mendengarkan perintah.",
    dot: "bg-sky-400",
    text: "text-sky-300",
  },
  processing: {
    label: "Processing",
    hint: "KIRA memahami perintah.",
    dot: "bg-amber-400",
    text: "text-amber-300",
  },
  executing: {
    label: "Executing",
    hint: "KIRA menjalankan instruksi di laptop.",
    dot: "bg-orange-400",
    text: "text-orange-300",
  },
  speaking: {
    label: "Speaking",
    hint: "KIRA memberi respons suara.",
    dot: "bg-emerald-400",
    text: "text-emerald-300",
  },
  success: {
    label: "Success",
    hint: "Tindakan berhasil.",
    dot: "bg-emerald-500",
    text: "text-emerald-300",
  },
  error: {
    label: "Error",
    hint: "Terjadi kesalahan.",
    dot: "bg-red-500",
    text: "text-red-300",
  },
};

export const ACTION_LABELS: Record<string, string> = {
  open_application: "Buka aplikasi",
  close_application: "Tutup aplikasi",
  list_applications: "Daftar aplikasi",
  check_application: "Periksa aplikasi",
  open_url: "Buka website",
  web_search: "Pencarian web",
  open_new_tab: "Tab baru",
  open_folder: "Buka folder",
  open_file_explorer: "File Explorer",
  list_folder: "Isi folder",
  search_files: "Cari file",
  delete_file: "Hapus file",
  move_file: "Pindah file",
  rename_file: "Ganti nama file",
  set_volume: "Atur volume",
  volume_up: "Volume naik",
  volume_down: "Volume turun",
  mute_audio: "Mute suara",
  unmute_audio: "Unmute suara",
  lock_screen: "Kunci layar",
  take_screenshot: "Screenshot",
  system_status: "Status laptop",
  open_windows_settings: "Pengaturan Windows",
  shutdown_computer: "Shutdown",
  restart_computer: "Restart",
  cancel_shutdown: "Batalkan shutdown",
  copy_to_clipboard: "Salin clipboard",
  press_keys: "Tekan tombol",
  type_text: "Ketik teks",
  move_mouse: "Pindah kursor",
  click_mouse: "Klik mouse",
  scroll_screen: "Scroll",
  screen_size: "Resolusi layar",
  web: "Perintah web",
  voice: "Perintah suara",
};

export function actionLabel(action: string): string {
  return ACTION_LABELS[action] || action.replaceAll("_", " ");
}

export function statusColor(status: string): string {
  if (status === "success") return "text-emerald-400";
  if (status === "error" || status === "denied" || status === "rejected") return "text-red-400";
  if (status === "pending_confirmation") return "text-amber-400";
  return "text-zinc-400";
}

export function formatTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value.slice(11, 19) || value;
  return date.toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });
}
