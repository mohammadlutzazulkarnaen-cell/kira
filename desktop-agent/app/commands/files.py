"""File and folder actions. Every path is limited to allowed roots."""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path
from typing import Any

from app.core.base import ActionSpec, ok, fail
from app.core.security import PathRejected, resolve_path
from app.windows import system as winsys


def _open_folder(params: dict[str, Any]) -> dict[str, Any]:
    raw = str(params.get("path", "")).strip()
    if not raw:
        return fail("Nama folder kosong.")
    candidate = winsys.folder_path(raw)
    if candidate is None:
        try:
            candidate = resolve_path(raw, kind="dir")
        except PathRejected as exc:
            return fail(str(exc))
    try:
        candidate = resolve_path(str(candidate), kind="dir")
    except PathRejected as exc:
        return fail(str(exc))
    return winsys.open_path(candidate)


def _open_explorer(params: dict[str, Any]) -> dict[str, Any]:
    try:
        os.startfile("explorer.exe")  # noqa: S606
    except OSError as exc:
        return fail(f"Gagal membuka File Explorer: {exc}")
    return ok("File Explorer dibuka.")


def _list_folder(params: dict[str, Any]) -> dict[str, Any]:
    raw = str(params.get("path", "")).strip()
    candidate = winsys.folder_path(raw)
    if candidate is None:
        try:
            candidate = resolve_path(raw, kind="dir")
        except PathRejected as exc:
            return fail(str(exc))
    try:
        candidate = resolve_path(str(candidate), kind="dir")
    except PathRejected as exc:
        return fail(str(exc))
    limit = 60
    entries = []
    try:
        with os.scandir(candidate) as iterator:
            for entry in iterator:
                if len(entries) >= limit:
                    break
                try:
                    is_dir = entry.is_dir()
                except OSError:
                    is_dir = False
                entries.append({"name": entry.name, "type": "folder" if is_dir else "file"})
    except PermissionError:
        return fail(f"Akses ke folder {candidate} ditolak Windows.")
    entries.sort(key=lambda item: (item["type"] != "folder", item["name"].lower()))
    names = ", ".join(item["name"] for item in entries[:20])
    message = f"Isi {candidate.name}: {len(entries)} item" + (f" (contoh: {names})" if names else " (kosong).")
    return ok(message, {"path": str(candidate), "entries": entries})


def _search_files(params: dict[str, Any]) -> dict[str, Any]:
    query = str(params.get("query", "")).strip().lower()
    if not query:
        return fail("Kata kunci pencarian file kosong.")
    root_raw = str(params.get("path", "")).strip()
    if root_raw:
        root = winsys.folder_path(root_raw)
        if root is None:
            try:
                root = resolve_path(root_raw, kind="dir")
            except PathRejected as exc:
                return fail(str(exc))
    else:
        root = Path.home() / "Downloads"
    try:
        root = resolve_path(str(root), kind="dir")
    except PathRejected as exc:
        return fail(str(exc))

    matches: list[dict[str, Any]] = []
    deadline = time.time() + 12
    for current, dirs, files in os.walk(root):
        if time.time() > deadline or len(matches) >= 30:
            break
        dirs[:] = [d for d in dirs if not d.startswith(".")][:20]
        depth = Path(current).relative_to(root).parts
        if len(depth) > 4:
            dirs[:] = []
            continue
        for name in files + dirs:
            if query in name.lower():
                matches.append({"name": name, "path": str(Path(current) / name)})
                if len(matches) >= 30:
                    break
    if not matches:
        return ok(f"Tidak ada file bernama '{query}' di {root}.", {"results": []})
    preview = ", ".join(item["name"] for item in matches[:5])
    return ok(
        f"Ditemukan {len(matches)} hasil untuk '{query}': {preview}",
        {"results": matches, "root": str(root)},
    )


def _delete_file(params: dict[str, Any]) -> dict[str, Any]:
    try:
        path = resolve_path(str(params.get("path", "")), must_exist=True)
    except PathRejected as exc:
        return fail(str(exc))
    if path.is_dir():
        return fail("Folder tidak boleh dihapus lewat perintah ini.")
    try:
        from send2trash import send2trash  # type: ignore

        send2trash(str(path))
        return ok(f"{path.name} dipindahkan ke Recycle Bin.", {"path": str(path), "method": "recycle-bin"})
    except ImportError:
        pass
    except Exception as exc:  # noqa: BLE001
        return fail(f"Gagal memindahkan ke Recycle Bin: {exc}")
    try:
        path.unlink()
    except OSError as exc:
        return fail(f"Gagal menghapus file: {exc}")
    return ok(f"{path.name} dihapus permanen.", {"path": str(path), "method": "permanent"})


def _move_file(params: dict[str, Any]) -> dict[str, Any]:
    try:
        source = resolve_path(str(params.get("source", "")), must_exist=True)
        target_dir = resolve_path(str(params.get("destination", "")), kind="dir")
    except PathRejected as exc:
        return fail(str(exc))
    destination = target_dir / source.name
    if destination.exists():
        return fail(f"File tujuan sudah ada: {destination}")
    try:
        shutil.move(str(source), str(destination))
    except OSError as exc:
        return fail(f"Gagal memindahkan file: {exc}")
    return ok(f"{source.name} dipindahkan ke {target_dir}.", {"path": str(destination)})


def _rename_file(params: dict[str, Any]) -> dict[str, Any]:
    new_name = str(params.get("new_name", "")).strip()
    if not new_name or any(ch in new_name for ch in '\\/:*?"<>|'):
        return fail("Nama file baru tidak valid.")
    try:
        source = resolve_path(str(params.get("path", "")), must_exist=True)
    except PathRejected as exc:
        return fail(str(exc))
    target = source.parent / new_name
    if target.exists():
        return fail(f"Nama tujuan sudah dipakai: {new_name}")
    try:
        source.rename(target)
    except OSError as exc:
        return fail(f"Gagal mengganti nama: {exc}")
    return ok(f"File diganti nama menjadi {new_name}.", {"path": str(target)})


ACTIONS = [
    ActionSpec(
        name="open_folder",
        description="Buka folder Windows. Contoh: Downloads, Documents, Pictures, Desktop.",
        handler=_open_folder,
        parameters={"path": {"type": "string", "description": "Nama folder atau path folder."}},
        required=["path"],
        permission="files_read",
    ),
    ActionSpec(
        name="open_file_explorer",
        description="Buka aplikasi File Explorer Windows.",
        handler=_open_explorer,
        parameters={},
        permission="files_read",
    ),
    ActionSpec(
        name="list_folder",
        description="Tampilkan isi sebuah folder.",
        handler=_list_folder,
        parameters={"path": {"type": "string", "description": "Nama folder atau path folder."}},
        required=["path"],
        permission="files_read",
    ),
    ActionSpec(
        name="search_files",
        description="Cari file berdasarkan nama di folder yang diizinkan.",
        handler=_search_files,
        parameters={
            "query": {"type": "string", "description": "Bagian nama file."},
            "path": {"type": "string", "description": "Folder awal pencarian. Opsional."},
        },
        required=["query"],
        permission="files_read",
        timeout=20,
    ),
    ActionSpec(
        name="delete_file",
        description="Hapus satu file. Membutuhkan konfirmasi pengguna.",
        handler=_delete_file,
        parameters={"path": {"type": "string", "description": "Path file yang dihapus."}},
        required=["path"],
        permission="destructive",
        risk="high",
        confirm_prompt="Hapus file ini? Tindakan ini memindahkan file ke Recycle Bin.",
    ),
    ActionSpec(
        name="move_file",
        description="Pindahkan satu file ke folder lain. Membutuhkan konfirmasi pengguna.",
        handler=_move_file,
        parameters={
            "source": {"type": "string", "description": "Path file sumber."},
            "destination": {"type": "string", "description": "Folder tujuan."},
        },
        required=["source", "destination"],
        permission="destructive",
        risk="high",
        confirm_prompt="Pindahkan file ini ke folder tujuan?",
    ),
    ActionSpec(
        name="rename_file",
        description="Ganti nama satu file. Membutuhkan konfirmasi pengguna.",
        handler=_rename_file,
        parameters={
            "path": {"type": "string", "description": "Path file."},
            "new_name": {"type": "string", "description": "Nama baru."},
        },
        required=["path", "new_name"],
        permission="destructive",
        risk="high",
        confirm_prompt="Ganti nama file ini?",
    ),
]
