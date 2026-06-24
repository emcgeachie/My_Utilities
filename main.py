import customtkinter as ctk
import json
import os
import subprocess
import sys
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox

# When frozen by PyInstaller, __file__ is inside a temp dir — use the exe's folder instead
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).parent
else:
    APP_DIR = Path(__file__).parent

CONFIG_FILE = APP_DIR / "config.json"

ICON_MAP   = {".html": "🌐", ".py": "🐍", ".bat": "⚙️"}
TYPE_COLOR = {
    ".html": ("#2563EB", "#1D4ED8"),
    ".py":   ("#16A34A", "#15803D"),
    ".bat":  ("#D97706", "#B45309"),
}
DEFAULT_COLOR = ("#6B7280", "#4B5563")


# ── Config ─────────────────────────────────────────────────────────────────

def load_config():
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            cfg = json.load(f)
        cfg.setdefault("folders", [])
        cfg.setdefault("files", [])
        cfg.setdefault("hidden", [])
        cfg.setdefault("descriptions", {})
        return cfg
    default = {
        "folders": [str(Path(__file__).parent.parent / "Utilities")],
        "files": [],
        "hidden": [],
        "descriptions": {},
    }
    save_config(default)
    return default


def save_config(cfg):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)


def discover_tools(cfg):
    hidden = set(cfg.get("hidden", []))
    tools  = []

    for folder in cfg.get("folders", []):
        p = Path(folder)
        if not p.exists():
            continue
        for ext in (".html", ".py", ".bat"):
            for f in sorted(p.glob(f"*{ext}")):
                if f.name == Path(__file__).name:
                    continue
                ps = str(f)
                if ps not in hidden:
                    tools.append({"name": f.stem, "path": ps, "ext": ext, "folder": folder})

    for ps in cfg.get("files", []):
        if ps in hidden:
            continue
        f = Path(ps)
        if not f.exists():
            continue
        ext = f.suffix.lower()
        if ext not in (".html", ".py", ".bat"):
            continue
        if any(t["path"] == ps for t in tools):
            continue
        tools.append({"name": f.stem, "path": ps, "ext": ext, "folder": str(f.parent)})

    return tools


def launch_tool(tool):
    path = tool["path"]
    ext  = tool["ext"]
    if ext == ".html":
        webbrowser.open(f"file:///{path.replace(os.sep, '/')}")
    elif ext == ".bat":
        subprocess.Popen(f'start cmd /k "{path}"', shell=True,
                         cwd=str(Path(path).parent))
    else:
        subprocess.Popen(f'start cmd /k python "{path}"', shell=True,
                         cwd=str(Path(path).parent))


# ── Description dialog ─────────────────────────────────────────────────────

class DescriptionDialog(ctk.CTkToplevel):
    def __init__(self, parent, tool_name, current_desc):
        super().__init__(parent)
        self.title(f"Edit description — {tool_name}")
        self.geometry("420x200")
        self.resizable(False, False)
        self.grab_set()
        self.result = None

        ctk.CTkLabel(self, text=f"Description for  \"{tool_name}\"",
                     font=ctk.CTkFont(size=13, weight="bold")).pack(padx=16, pady=(16, 6))

        self.entry = ctk.CTkTextbox(self, height=80, font=ctk.CTkFont(size=12))
        self.entry.pack(fill="x", padx=16)
        if current_desc:
            self.entry.insert("0.0", current_desc)

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(pady=12)
        ctk.CTkButton(btn_row, text="Save", width=100, command=self._save).pack(side="left", padx=6)
        ctk.CTkButton(btn_row, text="Cancel", width=100,
                      fg_color=("#374151","#374151"), hover_color=("#4B5563","#4B5563"),
                      command=self.destroy).pack(side="left", padx=6)

    def _save(self):
        self.result = self.entry.get("0.0", "end").strip()
        self.destroy()


# ── Main app ───────────────────────────────────────────────────────────────

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("My Utilities")
        self.geometry("980x660")
        self.minsize(640, 400)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        self.cfg = load_config()
        self._build_ui()
        self.refresh()
        self.bind("<Configure>", self._on_resize)
        self._last_width = 0

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, height=54, corner_radius=0, fg_color=("#1E3A5F","#0F172A"))
        header.pack(fill="x")
        header.pack_propagate(False)

        ctk.CTkLabel(header, text="⚡  My Utilities",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color="white").pack(side="left", padx=18, pady=8)

        btn_frame = ctk.CTkFrame(header, fg_color="transparent")
        btn_frame.pack(side="right", padx=14)

        ctk.CTkButton(btn_frame, text="+ Add Folder", width=115, height=30,
                      command=self.add_folder).pack(side="left", padx=3)
        ctk.CTkButton(btn_frame, text="+ Add File", width=105, height=30,
                      fg_color=("#0F766E","#0F766E"), hover_color=("#115E59","#115E59"),
                      command=self.add_file).pack(side="left", padx=3)
        ctk.CTkButton(btn_frame, text="↻", width=38, height=30,
                      fg_color=("#374151","#374151"), hover_color=("#4B5563","#4B5563"),
                      command=self.refresh).pack(side="left", padx=3)

        # Search
        sf = ctk.CTkFrame(self, fg_color="transparent")
        sf.pack(fill="x", padx=18, pady=(10, 4))
        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        ctk.CTkEntry(sf, textvariable=self.search_var,
                     placeholder_text="Search tools...",
                     height=32, font=ctk.CTkFont(size=13)).pack(fill="x")

        self.scroll_frame = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True, padx=14, pady=6)

        self.status = ctk.CTkLabel(self, text="", font=ctk.CTkFont(size=11), text_color="gray")
        self.status.pack(pady=(0, 5))

    def _on_resize(self, event):
        if event.widget is self and abs(event.width - self._last_width) > 10:
            self._last_width = event.width
            self.after(100, self.refresh)

    def refresh(self):
        for w in self.scroll_frame.winfo_children():
            w.destroy()

        query = self.search_var.get().lower()
        tools = discover_tools(self.cfg)
        if query:
            tools = [t for t in tools if query in t["name"].lower()]

        if not tools:
            ctk.CTkLabel(self.scroll_frame,
                         text="No tools found.\nUse '+ Add Folder' or '+ Add File' to get started.",
                         font=ctk.CTkFont(size=13), text_color="gray",
                         justify="center").pack(expand=True, pady=50)
            self.status.configure(text="0 tools")
            return

        GROUP_ORDER = [".html", ".py", ".bat"]
        GROUP_LABEL = {
            ".html": ("🌐", "HTML",  "#2563EB"),
            ".py":   ("🐍", "Python","#16A34A"),
            ".bat":  ("⚙️", "Batch", "#D97706"),
        }

        by_type: dict[str, list] = {}
        for t in tools:
            by_type.setdefault(t["ext"], []).append(t)

        avail_w = max(self.winfo_width() - 40, self.CARD_W + 10)
        cols    = max(1, avail_w // (self.CARD_W + 10))

        for ext in GROUP_ORDER:
            items = by_type.get(ext, [])
            if not items:
                continue
            icon, label, color = GROUP_LABEL.get(ext, ("📄", ext.lstrip(".").upper(), "#6B7280"))

            header = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
            header.pack(fill="x", padx=6, pady=(14, 3))
            ctk.CTkLabel(header, text=f"{icon}  {label}",
                         font=ctk.CTkFont(size=13, weight="bold"),
                         text_color=color).pack(side="left")
            ctk.CTkFrame(header, height=1, fg_color=color).pack(
                side="left", fill="x", expand=True, padx=(8, 0), pady=(0, 2))

            grid = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
            grid.pack(anchor="w", padx=2)

            for i, tool in enumerate(items):
                self._make_card(grid, tool).grid(
                    row=i // cols, column=i % cols,
                    padx=5, pady=5, sticky="nw")

        self.status.configure(text=f"{len(tools)} tool{'s' if len(tools) != 1 else ''}")

    CARD_W = 150
    CARD_H = 160

    def _make_card(self, parent, tool):
        ext    = tool["ext"]
        colors = TYPE_COLOR.get(ext, DEFAULT_COLOR)
        icon   = ICON_MAP.get(ext, "📄")
        desc   = self.cfg["descriptions"].get(tool["path"], "")
        W, H   = self.CARD_W, self.CARD_H

        card = ctk.CTkFrame(parent, corner_radius=8, fg_color=("#1F2937","#1F2937"),
                            width=W, height=H)
        card.grid_propagate(False)
        card.pack_propagate(False)

        # Use place for all children — nothing can resize the card
        ctk.CTkLabel(card, text=ext.lstrip(".").upper(),
                     font=ctk.CTkFont(size=9, weight="bold"),
                     text_color=colors[0]).place(x=6, y=5)

        ctk.CTkButton(card, text="×", width=18, height=18,
                      font=ctk.CTkFont(size=11, weight="bold"),
                      fg_color="transparent", hover_color=("#7F1D1D","#7F1D1D"),
                      text_color=("#6B7280","#6B7280"),
                      command=lambda t=tool: self.remove_tool(t)).place(x=W-24, y=3)

        ctk.CTkLabel(card, text=icon,
                     font=ctk.CTkFont(size=20)).place(x=W//2, y=28, anchor="n")

        ctk.CTkLabel(card, text=tool["name"],
                     font=ctk.CTkFont(size=11, weight="bold"),
                     wraplength=W-16, justify="center").place(x=W//2, y=56, anchor="n")

        desc_text  = desc if desc else "Add description..."
        desc_color = "#9CA3AF" if desc else "#4B5563"
        desc_lbl   = ctk.CTkLabel(card, text=desc_text,
                                  font=ctk.CTkFont(size=9),
                                  text_color=desc_color,
                                  wraplength=W-16, justify="center", cursor="hand2")
        desc_lbl.place(x=W//2, y=90, anchor="n")
        desc_lbl.bind("<Button-1>", lambda e, t=tool: self.edit_description(t))

        ctk.CTkButton(card, text="Open", height=24, width=85,
                      font=ctk.CTkFont(size=11),
                      fg_color=colors[0], hover_color=colors[1],
                      command=lambda t=tool: launch_tool(t)).place(x=W//2, y=H-10, anchor="s")

        return card

    # ── Actions ─────────────────────────────────────────────────────────────

    def add_folder(self):
        folder = filedialog.askdirectory(title="Select a folder containing your tools")
        if not folder:
            return
        folder = str(Path(folder))
        if folder not in self.cfg["folders"]:
            self.cfg["folders"].append(folder)
            save_config(self.cfg)
        self.refresh()

    def add_file(self):
        paths = filedialog.askopenfilenames(
            title="Select file(s) to add",
            filetypes=[("Supported files", "*.html *.py *.bat"),
                       ("HTML files", "*.html"), ("Python files", "*.py"),
                       ("Batch files", "*.bat")],
        )
        if not paths:
            return
        changed = False
        for path in paths:
            path = str(Path(path))
            if path not in self.cfg["files"]:
                self.cfg["files"].append(path)
                if path in self.cfg["hidden"]:
                    self.cfg["hidden"].remove(path)
                changed = True
        if changed:
            save_config(self.cfg)
        self.refresh()

    def remove_tool(self, tool):
        if not messagebox.askyesno("Remove tool",
                f"Hide \"{tool['name']}\" from My Utilities?\n\nThe file will not be deleted."):
            return
        path = tool["path"]
        if path not in self.cfg["hidden"]:
            self.cfg["hidden"].append(path)
        save_config(self.cfg)
        self.refresh()

    def edit_description(self, tool):
        current = self.cfg["descriptions"].get(tool["path"], "")
        dlg = DescriptionDialog(self, tool["name"], current)
        self.wait_window(dlg)
        if dlg.result is not None:
            self.cfg["descriptions"][tool["path"]] = dlg.result
            save_config(self.cfg)
            self.refresh()


if __name__ == "__main__":
    app = App()
    app.mainloop()
