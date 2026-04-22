#!/usr/bin/env python3
"""フォルダオープナー - 選択フォルダのファイルをまとめて開くWindows常駐アプリ"""

import os
import sys
import json
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False
    print("警告: pystray/Pillow が未インストールのため、トレイアイコン機能は無効です。")

try:
    import keyboard
    HAS_KEYBOARD = True
except ImportError:
    HAS_KEYBOARD = False
    print("警告: keyboard が未インストールのため、ホットキー機能は無効です。")

CONFIG_FILE = Path(os.environ.get("APPDATA", ".")) / "FolderOpener" / "config.json"
HOTKEY = "ctrl+alt+f"


def collect_files(folder_path: str) -> list[str]:
    """フォルダ内の全ファイルを再帰的に収集する"""
    files = []
    try:
        for root, dirs, filenames in os.walk(folder_path):
            for filename in filenames:
                files.append(os.path.join(root, filename))
    except PermissionError:
        pass
    return files


def open_file(filepath: str) -> None:
    try:
        os.startfile(filepath)
    except Exception as e:
        print(f"開けませんでした: {filepath} ({e})")


def _make_tray_image() -> "Image.Image":
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # フォルダ形アイコン
    d.rectangle([6, 26, 58, 54], fill="#FFD700")
    d.polygon([(6, 26), (6, 20), (24, 20), (30, 26)], fill="#FFC200")
    return img


class FolderRow(tk.Frame):
    """フォルダリスト内の1行ウィジェット"""

    def __init__(self, parent: tk.Widget, folder_path: str, on_remove, **kwargs) -> None:
        super().__init__(parent, bg="white", **kwargs)
        self.folder_path = folder_path
        self.on_remove = on_remove
        self.var = tk.BooleanVar(value=True)
        self._separator: ttk.Separator | None = None
        self._build()

    def _build(self) -> None:
        cb = tk.Checkbutton(self, variable=self.var, bg="white", activebackground="white")
        cb.pack(side=tk.LEFT, padx=(4, 0))

        icon = tk.Label(self, text="📁", bg="white", font=("", 13))
        icon.pack(side=tk.LEFT, padx=(2, 4))

        path_label = tk.Label(self, text=self.folder_path, bg="white", anchor="w",
                              font=("Meiryo UI", 10))
        path_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        remove_btn = tk.Button(self, text="✕", command=lambda: self.on_remove(self),
                               bg="white", fg="#aaa", relief=tk.FLAT,
                               font=("", 10), cursor="hand2", padx=6)
        remove_btn.pack(side=tk.RIGHT, padx=4)

    def is_selected(self) -> bool:
        return self.var.get()


class FolderOpenerApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("フォルダオープナー")
        self.root.geometry("700x540")
        self.root.minsize(480, 360)

        self.folder_rows: list[FolderRow] = []
        self.tray_icon: "pystray.Icon | None" = None

        self._build_ui()
        self._load_config()
        self._setup_tray()
        self._register_hotkey()

        self.root.protocol("WM_DELETE_WINDOW", self._hide_window)
        self.root.withdraw()  # 起動時はトレイに格納

    # ──────────────────────────── UI構築 ────────────────────────────

    def _build_ui(self) -> None:
        # ── ツールバー ──
        toolbar = tk.Frame(self.root, bg="#f0f0f0", pady=5)
        toolbar.pack(fill=tk.X, side=tk.TOP)

        _btn = lambda parent, text, cmd, **kw: tk.Button(
            parent, text=text, command=cmd, relief=tk.FLAT, pady=4, padx=8, **kw
        )

        _btn(toolbar, "＋ フォルダ追加", self._add_folder,
             bg="#4A90D9", fg="white", font=("Meiryo UI", 9, "bold")).pack(side=tk.LEFT, padx=6)
        _btn(toolbar, "全選択", self._select_all, bg="#e4e4e4").pack(side=tk.LEFT, padx=2)
        _btn(toolbar, "全解除", self._deselect_all, bg="#e4e4e4").pack(side=tk.LEFT, padx=2)

        hotkey_text = (f"ホットキー: {HOTKEY.upper()}" if HAS_KEYBOARD
                       else "（keyboard 未インストール）")
        tk.Label(toolbar, text=hotkey_text, bg="#f0f0f0",
                 fg="#777", font=("Meiryo UI", 9)).pack(side=tk.RIGHT, padx=12)

        # ── フォルダリスト（スクロール可能） ──
        list_outer = tk.Frame(self.root, bg="white", bd=1, relief=tk.SOLID)
        list_outer.pack(fill=tk.BOTH, expand=True, padx=10, pady=(4, 0))

        self.canvas = tk.Canvas(list_outer, bg="white", highlightthickness=0)
        vsb = ttk.Scrollbar(list_outer, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=vsb.set)

        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.list_frame = tk.Frame(self.canvas, bg="white")
        self._canvas_win = self.canvas.create_window((0, 0), window=self.list_frame, anchor="nw")

        self.list_frame.bind("<Configure>",
                             lambda e: self.canvas.configure(
                                 scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",
                         lambda e: self.canvas.itemconfig(self._canvas_win, width=e.width))
        self.canvas.bind_all("<MouseWheel>",
                             lambda e: self.canvas.yview_scroll(
                                 int(-1 * (e.delta / 120)), "units"))

        self.empty_label = tk.Label(
            self.list_frame,
            text="フォルダを追加してください\n（「＋ フォルダ追加」ボタンから）",
            fg="#bbb", bg="white", font=("Meiryo UI", 11), justify=tk.CENTER,
        )
        self.empty_label.pack(pady=60)

        # ── 実行ボタン ──
        bottom = tk.Frame(self.root, pady=8)
        bottom.pack(fill=tk.X, padx=10, side=tk.BOTTOM)

        self.open_btn = tk.Button(
            bottom,
            text="選択フォルダのファイルをすべて開く",
            command=self._open_files,
            bg="#4A90D9", fg="white",
            font=("Meiryo UI", 11, "bold"),
            pady=10, relief=tk.FLAT, cursor="hand2",
        )
        self.open_btn.pack(fill=tk.X)

    # ──────────────────────────── フォルダ管理 ────────────────────────────

    def _add_folder(self) -> None:
        path = filedialog.askdirectory(title="フォルダを選択")
        if not path:
            return
        path = os.path.normpath(path)
        if path in [r.folder_path for r in self.folder_rows]:
            messagebox.showinfo("情報", "このフォルダは既に追加されています。")
            return
        self._append_row(path)
        self._save_config()

    def _append_row(self, path: str) -> None:
        row = FolderRow(self.list_frame, path, on_remove=self._remove_row)
        row.pack(fill=tk.X, padx=2, pady=1)
        sep = ttk.Separator(self.list_frame, orient="horizontal")
        sep.pack(fill=tk.X, padx=4)
        row._separator = sep
        self.folder_rows.append(row)
        self._refresh_empty()

    def _remove_row(self, row: FolderRow) -> None:
        if row._separator:
            row._separator.destroy()
        row.destroy()
        self.folder_rows.remove(row)
        self._refresh_empty()
        self._save_config()

    def _refresh_empty(self) -> None:
        if self.folder_rows:
            self.empty_label.pack_forget()
        else:
            self.empty_label.pack(pady=60)

    def _select_all(self) -> None:
        for r in self.folder_rows:
            r.var.set(True)

    def _deselect_all(self) -> None:
        for r in self.folder_rows:
            r.var.set(False)

    # ──────────────────────────── ファイルオープン ────────────────────────────

    def _open_files(self) -> None:
        selected_folders = [r.folder_path for r in self.folder_rows if r.is_selected()]
        if not selected_folders:
            messagebox.showwarning("警告", "フォルダが1つも選択されていません。")
            return

        all_files: list[str] = []
        for folder in selected_folders:
            all_files.extend(collect_files(folder))

        if not all_files:
            messagebox.showinfo("情報", "選択フォルダにファイルが見つかりませんでした。")
            return

        if not messagebox.askyesno(
            "確認",
            f"{len(all_files):,} 個のファイルを開きますが、よいですか？",
            icon="question",
        ):
            return

        for filepath in all_files:
            threading.Thread(target=open_file, args=(filepath,), daemon=True).start()

    # ──────────────────────────── ウィンドウ表示/非表示 ────────────────────────────

    def _show_window(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def _hide_window(self) -> None:
        self.root.withdraw()

    def _show_window_from_thread(self) -> None:
        self.root.after(0, self._show_window)

    # ──────────────────────────── トレイアイコン ────────────────────────────

    def _setup_tray(self) -> None:
        if not HAS_TRAY:
            # トレイなしの場合は最初から表示する
            self.root.deiconify()
            return

        img = _make_tray_image()
        menu = pystray.Menu(
            pystray.MenuItem(
                "フォルダオープナーを表示",
                lambda icon, item: self._show_window_from_thread(),
                default=True,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("終了", self._quit),
        )
        self.tray_icon = pystray.Icon("folder-opener", img, "フォルダオープナー", menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    # ──────────────────────────── ホットキー ────────────────────────────

    def _register_hotkey(self) -> None:
        if not HAS_KEYBOARD:
            return
        try:
            keyboard.add_hotkey(HOTKEY, self._show_window_from_thread)
        except Exception as e:
            print(f"ホットキー登録失敗: {e}")

    # ──────────────────────────── 設定の保存/読み込み ────────────────────────────

    def _save_config(self) -> None:
        try:
            CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
            data = {"folders": [r.folder_path for r in self.folder_rows]}
            CONFIG_FILE.write_text(
                json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception as e:
            print(f"設定保存失敗: {e}")

    def _load_config(self) -> None:
        try:
            if CONFIG_FILE.exists():
                data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
                for path in data.get("folders", []):
                    if os.path.isdir(path):
                        self._append_row(path)
        except Exception as e:
            print(f"設定読み込み失敗: {e}")

    # ──────────────────────────── 終了 ────────────────────────────

    def _quit(self, icon=None, item=None) -> None:
        self._save_config()
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.after(0, self.root.destroy)

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    app = FolderOpenerApp()
    app.run()


if __name__ == "__main__":
    main()
