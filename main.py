#!/usr/bin/env python3
"""
フォルダオープナー
エクスプローラーで選択したフォルダのファイルをホットキーで一括オープン
"""

import os
import sys
import threading
import ctypes

import pythoncom
import win32com.client
import win32gui
import keyboard
import pystray
from PIL import Image, ImageDraw

HOTKEY = "ctrl+alt+f"
APP_NAME = "フォルダオープナー"

# Win32 MessageBox 定数
MB_OK            = 0x00
MB_YESNO         = 0x04
MB_ICONINFO      = 0x40
MB_ICONWARNING   = 0x30
MB_ICONQUESTION  = 0x20
IDYES            = 6


def _msgbox(text: str, flags: int) -> int:
    return ctypes.windll.user32.MessageBoxW(0, text, APP_NAME, flags)


def get_selected_folders() -> list[str]:
    """アクティブな Explorer ウィンドウで選択中のフォルダパスを返す"""
    pythoncom.CoInitialize()
    try:
        hwnd = win32gui.GetForegroundWindow()
        shell = win32com.client.Dispatch("Shell.Application")
        for window in shell.Windows():
            try:
                if window.HWND != hwnd:
                    continue
                selected = window.Document.SelectedItems()
                folders = []
                for i in range(selected.Count):
                    path = selected.Item(i).Path
                    if os.path.isdir(path):
                        folders.append(path)
                return folders
            except Exception:
                continue
        return []
    finally:
        pythoncom.CoUninitialize()


def collect_files(folder: str) -> list[str]:
    files = []
    try:
        for root, _dirs, names in os.walk(folder):
            for name in names:
                files.append(os.path.join(root, name))
    except PermissionError:
        pass
    return files


def _open(path: str) -> None:
    try:
        os.startfile(path)
    except Exception:
        pass


def on_hotkey() -> None:
    folders = get_selected_folders()

    if not folders:
        _msgbox(
            "エクスプローラーでフォルダを選択してから\nホットキーを押してください。",
            MB_OK | MB_ICONWARNING,
        )
        return

    all_files: list[str] = []
    for folder in folders:
        all_files.extend(collect_files(folder))

    if not all_files:
        _msgbox("選択フォルダにファイルが見つかりませんでした。", MB_OK | MB_ICONWARNING)
        return

    folder_lines = "\n".join(f"  • {os.path.basename(f) or f}" for f in folders)
    msg = (
        f"選択フォルダ（{len(folders)} 件）:\n"
        f"{folder_lines}\n\n"
        f"合計  {len(all_files):,} 個のファイルを開きますが、よいですか？"
    )

    if _msgbox(msg, MB_YESNO | MB_ICONQUESTION) == IDYES:
        for path in all_files:
            threading.Thread(target=_open, args=(path,), daemon=True).start()


def _make_icon_image() -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([6, 26, 58, 54], fill="#FFD700")
    d.polygon([(6, 26), (6, 20), (24, 20), (30, 26)], fill="#FFC200")
    return img


def main() -> None:
    keyboard.add_hotkey(
        HOTKEY,
        lambda: threading.Thread(target=on_hotkey, daemon=True).start(),
    )

    menu = pystray.Menu(
        pystray.MenuItem(f"ホットキー: {HOTKEY.upper()}", None, enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("終了", lambda icon, _: (icon.stop(), sys.exit(0))),
    )
    icon = pystray.Icon("folder-opener", _make_icon_image(), APP_NAME, menu)
    icon.run()


if __name__ == "__main__":
    main()
