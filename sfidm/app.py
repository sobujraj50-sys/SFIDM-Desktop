"""SFIDM Desktop window (Tkinter — built into Python, light on old PCs)."""

import os
import subprocess
import sys
import time
import tkinter as tk
from datetime import datetime, timedelta
from tkinter import filedialog, messagebox

from . import __version__, engine
from .i18n import Lang
from .media import QUALITIES, find_ffmpeg, ytdlp_version
from .store import CATEGORY_ORDER, Store
from .themes import CATEGORY_COLORS, CATEGORY_ICONS, STATUS_COLORS, THEMES, mix, on_accent

if sys.platform == "win32":
    FONT = "Nirmala UI"          # Windows font with good Bangla + English
elif sys.platform == "darwin":
    FONT = "Bangla Sangam MN"
else:
    FONT = "Noto Sans Bengali"

SPEED_OPTIONS = [0, 256, 512, 1024, 2048, 5120, 10240]   # KB/s


def human_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def human_time(sec):
    if sec is None:
        return ""
    sec = int(sec)
    if sec < 60:
        return f"{sec}s"
    if sec < 3600:
        return f"{sec // 60}m {sec % 60}s"
    return f"{sec // 3600}h {sec % 3600 // 60}m"


def open_path(path):
    if not path or not os.path.exists(path):
        return
    if sys.platform == "win32":
        os.startfile(path)  # noqa: S606
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def show_in_folder(path):
    if sys.platform == "win32" and path and os.path.exists(path):
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    else:
        open_path(os.path.dirname(path) if path else "")


class Button(tk.Label):
    """Flat, colour-able button (tk.Button ignores colours on some systems)."""

    def __init__(self, parent, text, command, bg, fg, hover=None, font=None, padx=12, pady=6, **kw):
        super().__init__(parent, text=text, bg=bg, fg=fg, cursor="hand2", padx=padx, pady=pady,
                         font=font or (FONT, 10), **kw)
        self._bg, self._hover, self.command = bg, hover or bg, command
        self.bind("<Enter>", lambda e: self.config(bg=self._hover))
        self.bind("<Leave>", lambda e: self.config(bg=self._bg))
        self.bind("<Button-1>", lambda e: self.command and self.command())

    def set_colors(self, bg, hover=None):
        self._bg, self._hover = bg, hover or bg
        self.config(bg=bg)


class Card:
    """One download row."""

    def __init__(self, app, parent, task):
        self.app, self.task = app, task
        th = app.th
        self.frame = tk.Frame(parent, bg=th["card"], padx=14, pady=10)
        cat = task.category
        self.icon = tk.Label(self.frame, text=CATEGORY_ICONS.get(cat, "•"), width=3, height=1,
                             bg=CATEGORY_COLORS.get(cat, "#64748B"), fg="#FFFFFF", font=(FONT, 13, "bold"))
        self.icon.grid(row=0, column=0, rowspan=3, sticky="ns", padx=(0, 12))
        self.name = tk.Label(self.frame, text="", bg=th["card"], fg=th["text"], font=(FONT, 11, "bold"),
                             anchor="w")
        self.name.grid(row=0, column=1, sticky="ew")
        btns = tk.Frame(self.frame, bg=th["card"])
        btns.grid(row=0, column=2, rowspan=3, sticky="e", padx=(10, 0))
        hov = mix(th["card"], th["text"], 0.12)
        self.toggle = Button(btns, "⏸", self.on_toggle, th["card"], th["text"], hov, font=(FONT, 13), padx=8)
        self.toggle.pack(side="left")
        self.folder = Button(btns, "📂", lambda: show_in_folder(self.task.path), th["card"], th["text"], hov,
                             font=(FONT, 12), padx=8)
        self.folder.pack(side="left")
        self.close = Button(btns, "✕", self.on_remove, th["card"], STATUS_COLORS["failed"], hov,
                            font=(FONT, 12), padx=8)
        self.close.pack(side="left")
        self.trough = tk.Frame(self.frame, bg=mix(th["card"], th["text"], 0.10), height=6)
        self.trough.grid(row=1, column=1, sticky="ew", pady=6)
        self.fill = tk.Frame(self.trough, bg=th["accent"], height=6)
        self.fill.place(x=0, y=0, relheight=1, relwidth=0)
        info = tk.Frame(self.frame, bg=th["card"])
        info.grid(row=2, column=1, sticky="ew")
        self.left = tk.Label(info, text="", bg=th["card"], fg=th["muted"], font=(FONT, 9), anchor="w")
        self.left.pack(side="left")
        self.right = tk.Label(info, text="", bg=th["card"], fg=th["muted"], font=(FONT, 9), anchor="e")
        self.right.pack(side="right")
        self.frame.columnconfigure(1, weight=1)
        for w in (self.frame, self.name, self.left, self.right, self.icon, info, self.trough):
            w.bind("<Button-3>", self.menu)
            w.bind("<Double-Button-1>", lambda e: self.on_double())
        self.update()

    def on_double(self):
        if self.task.status == engine.COMPLETED:
            open_path(self.task.path)

    def on_toggle(self):
        t = self.task
        if t.status in (engine.DOWNLOADING, engine.QUEUED, engine.SCHEDULED):
            self.app.mgr.pause(t.id)
        elif t.status in (engine.PAUSED, engine.FAILED):
            self.app.mgr.resume(t.id)
        elif t.status == engine.COMPLETED:
            open_path(t.path)
        self.app.refresh(force=True)

    def on_remove(self):
        self.app.mgr.remove(self.task.id)
        self.app.refresh(force=True)

    def menu(self, event):
        L, t = self.app.L, self.task
        m = tk.Menu(self.frame, tearoff=0, font=(FONT, 10))
        if t.status == engine.COMPLETED:
            m.add_command(label=L("open"), command=lambda: open_path(t.path))
        m.add_command(label=L("open_folder"), command=lambda: show_in_folder(t.path))
        m.add_command(label=L("copy_link"), command=lambda: self.app.copy(getattr(t, "url_page", None) or t.url))
        if t.status in (engine.FAILED, engine.PAUSED):
            m.add_command(label=L("retry"), command=lambda: (self.app.mgr.resume(t.id), self.app.refresh(True)))
        if t.error:
            m.add_command(label=L("show_error"), command=lambda: self.app.show_error(t))
        m.add_separator()
        m.add_command(label=L("remove"), command=self.on_remove)
        m.add_command(label=L("delete_file"), command=self.on_delete_file)
        m.tk_popup(event.x_root, event.y_root)

    def on_delete_file(self):
        if messagebox.askyesno("SFIDM", self.app.L("confirm_delete"), parent=self.app.root):
            self.app.mgr.remove(self.task.id, delete_file=True)
            self.app.refresh(force=True)

    def update(self):
        t, L, th = self.task, self.app.L, self.app.th
        name = t.filename or t.url
        self.name.config(text=name if len(name) < 90 else name[:87] + "…")
        cat = t.category
        self.icon.config(text=CATEGORY_ICONS.get(cat, "•"), bg=CATEGORY_COLORS.get(cat, "#64748B"))
        color = STATUS_COLORS.get(t.status, th["accent"])
        self.fill.config(bg=color)
        prog = t.progress if t.status != engine.COMPLETED else 1.0
        self.fill.place_configure(relwidth=prog)
        size = f"{human_size(t.downloaded)} / {human_size(t.total)}" if t.total else human_size(t.downloaded)
        pct = f" • {L.num(int(prog * 100))}%" if t.total else ""
        self.left.config(text=size + pct)
        if t.status == engine.DOWNLOADING:
            parts = [f"⚡ {human_size(t.speed)}/s"]
            if t.eta is not None:
                parts.append(f"~{human_time(t.eta)} {L('left')}")
            if t.active_threads > 1:
                parts.append(f"{t.active_threads}x {L('threads')}")
            self.right.config(text="  •  ".join(parts), fg=th["accent"])
        elif t.status == engine.SCHEDULED and t.start_at:
            when = datetime.fromtimestamp(t.start_at).strftime("%d %b %H:%M")
            self.right.config(text=f"🕒 {L('at')} {when}", fg=th["muted"])
        elif t.status == engine.FAILED:
            err = (t.error or "").splitlines()[-1] if t.error else ""
            self.right.config(text=f"{L('st_failed')}: {err[:70]}", fg=color)
        else:
            self.right.config(text=L("st_" + t.status), fg=color if t.status in STATUS_COLORS else th["muted"])
        icon = {"downloading": "⏸", "queued": "⏸", "scheduled": "⏸", "paused": "▶", "failed": "↻",
                "completed": "↗"}.get(t.status, "▶")
        self.toggle.config(text=icon)


class App:
    def __init__(self, root, store=None, selftest=False):
        self.root = root
        self.store = store or Store()
        self.s = self.store.settings
        self.mgr = engine.DownloadManager(self.store)
        self.L = Lang(self.s.get("language", "bn"))
        self.filter = "all"
        self.category = "all"
        self.search = ""
        self.cards = {}
        self.last_key = None
        self.last_clip = self.read_clip()
        self.done_seen = {t.id for t in self.mgr.tasks if t.status == engine.COMPLETED}
        self.selftest = selftest
        root.title(f"SFIDM Desktop {__version__}")
        root.geometry("1040x700")
        root.minsize(760, 480)
        self.set_icon()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.build()
        self.tick()

    # ---- helpers -------------------------------------------------------------
    @property
    def th(self):
        return THEMES.get(self.s.get("theme"), THEMES["Midnight Cyber"])

    def set_icon(self):
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        try:
            if sys.platform == "win32" and os.path.exists(os.path.join(base, "assets", "icon.ico")):
                self.root.iconbitmap(os.path.join(base, "assets", "icon.ico"))
            elif os.path.exists(os.path.join(base, "assets", "icon.png")):
                self.icon_img = tk.PhotoImage(file=os.path.join(base, "assets", "icon.png"))
                self.root.iconphoto(True, self.icon_img)
        except tk.TclError:
            pass

    def read_clip(self):
        try:
            return self.root.clipboard_get().strip()
        except tk.TclError:
            return ""

    def copy(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.last_clip = text

    # ---- layout --------------------------------------------------------------
    def build(self):
        for w in self.root.winfo_children():
            w.destroy()
        self.cards = {}
        self.last_key = None
        th, L = self.th, self.L
        self.root.configure(bg=th["bg"])
        hov = mix(th["bg"], th["text"], 0.10)

        # top bar
        top = tk.Frame(self.root, bg=mix(th["bg"], th["card"], 0.6), padx=18, pady=10)
        top.pack(fill="x")
        tk.Label(top, text="⚡", bg=top["bg"], fg=th["accent"], font=(FONT, 20, "bold")).pack(side="left")
        titles = tk.Frame(top, bg=top["bg"])
        titles.pack(side="left", padx=(6, 0))
        tk.Label(titles, text="SFIDM", bg=top["bg"], fg=th["text"], font=(FONT, 15, "bold")).pack(anchor="w")
        self.sub = tk.Label(titles, text="", bg=top["bg"], fg=th["muted"], font=(FONT, 9))
        self.sub.pack(anchor="w")
        Button(top, "⚙", self.open_settings, top["bg"], th["text"], hov, font=(FONT, 14), padx=8).pack(side="right")
        Button(top, "🎨", self.theme_menu, top["bg"], th["text"], hov, font=(FONT, 13), padx=8).pack(side="right")
        Button(top, "EN" if L.code == "bn" else "বাং", self.toggle_lang, top["bg"], th["accent"], hov,
               font=(FONT, 11, "bold"), padx=10).pack(side="right")
        self.speed = tk.Label(top, text="", bg=mix(th["card"], th["accent"], 0.15), fg=th["accent"],
                              font=(FONT, 10, "bold"), padx=10, pady=3)
        self.speed.pack(side="right", padx=12)

        # toolbar
        bar = tk.Frame(self.root, bg=th["bg"], padx=18, pady=10)
        bar.pack(fill="x")
        self.toolbar = bar
        self.chips = {}
        for key in ("all", "active", "paused", "done", "failed_tab"):
            c = Button(bar, L(key), lambda k=key: self.set_filter(k), th["card"], th["text"],
                       mix(th["card"], th["accent"], 0.25), padx=14, pady=5)
            c.pack(side="left", padx=(0, 6))
            self.chips[key] = c
        self.cat_var = tk.StringVar(value=self.category)
        cats = ["all"] + CATEGORY_ORDER
        om = tk.OptionMenu(bar, self.cat_var, *cats, command=lambda v: self.set_category(v))
        om.config(bg=th["card"], fg=th["text"], activebackground=th["card"], activeforeground=th["accent"],
                  highlightthickness=0, bd=0, font=(FONT, 10), relief="flat", padx=8)
        om["menu"].config(bg=th["card"], fg=th["text"], font=(FONT, 10))
        for i, c in enumerate(cats):
            om["menu"].entryconfig(i, label=(L("all") if c == "all" else f"{CATEGORY_ICONS[c]}  {c}"))
        om.pack(side="left", padx=(6, 6))
        self.search_var = tk.StringVar(value=self.search)
        se = tk.Entry(bar, textvariable=self.search_var, bg=th["card"], fg=th["text"], insertbackground=th["text"],
                      relief="flat", font=(FONT, 10), width=18)
        se.pack(side="left", ipady=5, padx=(4, 0))
        self.search_var.trace_add("write", lambda *a: self.set_search(self.search_var.get()))

        Button(bar, L("add"), self.open_add, th["accent"], on_accent(th), mix(th["accent"], "#FFFFFF", 0.2),
               font=(FONT, 10, "bold"), padx=16).pack(side="right")
        for key, cmd in (("clear_done", self.mgr.clear_completed), ("resume_all", self.mgr.resume_all),
                         ("pause_all", self.mgr.pause_all)):
            Button(bar, L(key), lambda c=cmd: (c(), self.refresh(True)), th["bg"], th["muted"], hov,
                   font=(FONT, 9), padx=8).pack(side="right", padx=2)

        # banner (clipboard link / finished download)
        self.banner = tk.Frame(self.root, bg=mix(th["card"], th["accent"], 0.18), padx=18, pady=8)
        self.banner_text = tk.Label(self.banner, text="", bg=self.banner["bg"], fg=th["text"], font=(FONT, 10),
                                    anchor="w")
        self.banner_text.pack(side="left", fill="x", expand=True)
        self.banner_btns = tk.Frame(self.banner, bg=self.banner["bg"])
        self.banner_btns.pack(side="right")
        self.banner_job = None

        # status bar
        status = tk.Frame(self.root, bg=mix(th["bg"], th["card"], 0.6), padx=18, pady=5)
        status.pack(side="bottom", fill="x")
        self.status_left = tk.Label(status, text="", bg=status["bg"], fg=th["muted"], font=(FONT, 9))
        self.status_left.pack(side="left")
        ver = ytdlp_version()
        eng = f"yt-dlp {ver}" if ver else f"yt-dlp: {L('engine_missing')}"
        ff = "FFmpeg ✓" if find_ffmpeg() else "FFmpeg ✗"
        tk.Label(status, text=f"{eng}  •  {ff}  •  v{__version__}", bg=status["bg"], fg=th["muted"],
                 font=(FONT, 9)).pack(side="right")

        # scrolling list
        holder = tk.Frame(self.root, bg=th["bg"])
        holder.pack(fill="both", expand=True, padx=(18, 4), pady=(0, 8))
        self.canvas = tk.Canvas(holder, bg=th["bg"], highlightthickness=0, bd=0)
        sb = tk.Scrollbar(holder, orient="vertical", command=self.canvas.yview, width=12)
        self.canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=th["bg"])
        self.win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.win, width=e.width - 12))
        self.root.bind_all("<MouseWheel>", self.on_wheel)
        self.root.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-2, "units"))
        self.root.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(2, "units"))
        self.empty = tk.Label(self.inner, text=L("empty"), bg=th["bg"], fg=th["muted"], font=(FONT, 12),
                              justify="center", pady=80)

        self.root.bind("<Control-n>", lambda e: self.open_add())
        self.root.bind("<Control-v>", lambda e: self.paste_shortcut(e))
        self.refresh(force=True)

    def on_wheel(self, e):
        self.canvas.yview_scroll(int(-e.delta / 120) * 2, "units")

    def paste_shortcut(self, e):
        if isinstance(e.widget, (tk.Entry, tk.Text)):
            return None
        self.open_add(self.read_clip())
        return "break"

    # ---- list ----------------------------------------------------------------
    def visible(self):
        f = self.filter
        out = []
        for t in self.mgr.tasks:
            if f == "active" and t.status not in (engine.DOWNLOADING, engine.QUEUED, engine.SCHEDULED):
                continue
            if f == "paused" and t.status != engine.PAUSED:
                continue
            if f == "done" and t.status != engine.COMPLETED:
                continue
            if f == "failed_tab" and t.status != engine.FAILED:
                continue
            if self.category != "all" and t.category != self.category:
                continue
            if self.search and self.search.lower() not in (t.filename or t.url).lower():
                continue
            out.append(t)
        return out

    def refresh(self, force=False):
        th, L = self.th, self.L
        tasks = self.visible()
        key = (self.mgr.version, tuple((t.id, t.status) for t in tasks), self.filter, self.category, self.search)
        if force or key != self.last_key:
            self.last_key = key
            for c in self.cards.values():
                c.frame.destroy()
            self.cards = {}
            self.empty.pack_forget()
            for t in tasks:
                c = Card(self, self.inner, t)
                c.frame.pack(fill="x", pady=(0, 8))
                self.cards[t.id] = c
            if not tasks:
                self.empty.pack(fill="both", expand=True)
            for k, chip in self.chips.items():
                on = k == self.filter
                chip.set_colors(th["accent"] if on else th["card"],
                                mix(th["accent"], "#FFFFFF", 0.2) if on else mix(th["card"], th["accent"], 0.25))
                chip.config(fg=on_accent(th) if on else th["text"])
        else:
            for c in self.cards.values():
                c.update()
        running = sum(1 for t in self.mgr.tasks if t.status == engine.DOWNLOADING)
        self.sub.config(text=f"{L.num(running)}{L('running')}" if L.code == "bn" else f"{running}{L('running')}")
        self.speed.config(text=f"⚡ {human_size(self.mgr.total_speed())}/s")
        self.status_left.config(text=f"📁 {self.store.download_root()}")

    def tick(self):
        try:
            self.refresh()
            self.check_finished()
            if self.s.get("clipboard_watch", True):
                self.check_clipboard()
        finally:
            self.root.after(500, self.tick)

    def check_finished(self):
        for t in self.mgr.tasks:
            if t.status == engine.COMPLETED and t.id not in self.done_seen:
                self.done_seen.add(t.id)
                self.root.bell()
                self.show_banner(f"✅  {self.L('st_completed')}: {t.filename}",
                                 [(self.L("open"), lambda p=t.path: open_path(p)),
                                  (self.L("open_folder"), lambda p=t.path: show_in_folder(p))], 8000)

    def check_clipboard(self):
        clip = self.read_clip()
        if clip == self.last_clip:
            return
        self.last_clip = clip
        if not clip.startswith(("http://", "https://")) or "\n" in clip or len(clip) > 2000:
            return
        if any(t.url == clip for t in self.mgr.tasks):
            return
        short = clip if len(clip) < 80 else clip[:77] + "…"
        self.show_banner(f"🔗  {self.L('clip_found')}  {short}",
                         [(self.L("download"), lambda u=clip: self.open_add(u)),
                          (self.L("dismiss"), None)], 15000)

    def show_banner(self, text, actions, ms):
        th = self.th
        for w in self.banner_btns.winfo_children():
            w.destroy()
        self.banner_text.config(text=text)
        for i, (label, cmd) in enumerate(actions):
            primary = i == 0
            Button(self.banner_btns, label, lambda c=cmd: (self.hide_banner(), c and c()),
                   th["accent"] if primary else self.banner["bg"], on_accent(th) if primary else th["text"],
                   mix(th["accent"], "#FFFFFF", 0.2) if primary else mix(self.banner["bg"], "#FFFFFF", 0.1),
                   padx=12, pady=3).pack(side="left", padx=3)
        if not self.banner.winfo_ismapped():
            self.banner.pack(fill="x", after=self.toolbar)
        if self.banner_job:
            self.root.after_cancel(self.banner_job)
        self.banner_job = self.root.after(ms, self.hide_banner)

    def hide_banner(self):
        self.banner.pack_forget()
        self.banner_job = None

    def set_filter(self, k):
        self.filter = k
        self.refresh(True)

    def set_category(self, v):
        self.category = v
        self.refresh(True)

    def set_search(self, v):
        self.search = v.strip()
        self.refresh()

    # ---- theme / language ---------------------------------------------------
    def theme_menu(self):
        m = tk.Menu(self.root, tearoff=0, font=(FONT, 10))
        for name in THEMES:
            m.add_radiobutton(label=name, command=lambda n=name: self.set_theme(n),
                              value=name, variable=tk.StringVar(value=self.s.get("theme")))
        m.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())

    def set_theme(self, name):
        self.s["theme"] = name
        self.mgr.dirty = True
        self.build()

    def toggle_lang(self):
        self.s["language"] = "en" if self.L.code == "bn" else "bn"
        self.L = Lang(self.s["language"])
        self.mgr.dirty = True
        self.build()

    # ---- dialogs -------------------------------------------------------------
    def dialog(self, title, width=560):
        th = self.th
        d = tk.Toplevel(self.root, bg=th["card"], padx=22, pady=18)
        d.title(title)
        d.transient(self.root)
        d.resizable(False, False)
        d.geometry(f"+{self.root.winfo_rootx() + 120}+{self.root.winfo_rooty() + 80}")
        d.minsize(width, 100)
        tk.Label(d, text=title, bg=th["card"], fg=th["text"], font=(FONT, 14, "bold")).pack(anchor="w", pady=(0, 10))
        return d

    def finish_dialog(self, d):
        d.update_idletasks()
        if not self.selftest:
            d.grab_set()
        d.focus_set()

    def label(self, parent, text):
        tk.Label(parent, text=text, bg=self.th["card"], fg=self.th["muted"], font=(FONT, 9)).pack(anchor="w",
                                                                                                    pady=(8, 2))

    def radio_row(self, parent, var, options):
        th = self.th
        row = tk.Frame(parent, bg=th["card"])
        row.pack(anchor="w", fill="x")
        for value, text in options:
            tk.Radiobutton(row, text=text, value=value, variable=var, bg=th["card"], fg=th["text"],
                           selectcolor=th["bg"], activebackground=th["card"], activeforeground=th["accent"],
                           font=(FONT, 10), highlightthickness=0).pack(side="left", padx=(0, 10))
        return row

    def quality_options(self):
        L = self.L
        return [(q, L("q_best") if q == "best" else L("q_mp3") if q == "mp3" else f"{q}p") for q in QUALITIES]

    def open_add(self, prefill=None):
        th, L = self.th, self.L
        d = self.dialog(L("add_title"))
        self.label(d, L("link"))
        txt = tk.Text(d, height=4, bg=th["bg"], fg=th["text"], insertbackground=th["text"], relief="flat",
                      font=(FONT, 10), wrap="char", padx=8, pady=6)
        txt.pack(fill="x")
        clip = prefill if prefill is not None else self.read_clip()
        if clip and clip.startswith(("http://", "https://")):
            txt.insert("1.0", clip)
        self.label(d, L("filename"))
        name = tk.Entry(d, bg=th["bg"], fg=th["text"], insertbackground=th["text"], relief="flat", font=(FONT, 10))
        name.pack(fill="x", ipady=5)
        self.label(d, L("quality"))
        q = tk.StringVar(value=self.s.get("default_quality", "best"))
        self.radio_row(d, q, self.quality_options())
        when = tk.StringVar(value="now")
        row = self.radio_row(d, when, [("now", L("start_now")), ("later", L("start_later"))])
        row.pack_configure(pady=(10, 0))
        at = tk.Entry(row, width=7, bg=th["bg"], fg=th["text"], insertbackground=th["text"], relief="flat",
                      font=(FONT, 10), justify="center")
        at.insert(0, (datetime.now() + timedelta(hours=1)).strftime("%H:%M"))
        at.pack(side="left", ipady=3)
        err = tk.Label(d, text="", bg=th["card"], fg=STATUS_COLORS["failed"], font=(FONT, 9))
        err.pack(anchor="w", pady=(6, 0))

        def submit():
            urls = [u.strip() for u in txt.get("1.0", "end").split() if u.strip().startswith(("http://", "https://"))]
            if not urls:
                err.config(text=L("no_link"))
                return
            start_at = None
            if when.get() == "later":
                try:
                    hh, mm = (int(x) for x in at.get().strip().split(":"))
                    target = datetime.now().replace(hour=hh, minute=mm, second=0, microsecond=0)
                    if target <= datetime.now():
                        target += timedelta(days=1)
                    start_at = target.timestamp()
                except ValueError:
                    err.config(text=L("bad_time"))
                    return
            fname = name.get().strip() if len(urls) == 1 else ""
            for u in urls:
                self.mgr.add(u, filename=fname, quality=q.get(), start_at=start_at)
            self.last_clip = self.read_clip()
            self.hide_banner()
            d.destroy()
            self.set_filter("all")

        btns = tk.Frame(d, bg=th["card"])
        btns.pack(fill="x", pady=(14, 0))
        Button(btns, L("start"), submit, th["accent"], on_accent(th), mix(th["accent"], "#FFFFFF", 0.2),
               font=(FONT, 10, "bold"), padx=18).pack(side="right")
        Button(btns, L("cancel"), d.destroy, th["card"], th["muted"], mix(th["card"], "#FFFFFF", 0.08)).pack(
            side="right", padx=6)
        d.bind("<Return>", lambda e: submit() if e.widget is not txt else None)
        d.bind("<Escape>", lambda e: d.destroy())
        self.finish_dialog(d)
        txt.focus_set()
        return d

    def open_settings(self):
        th, L, s = self.th, self.L, self.s
        d = self.dialog(L("settings"))
        self.label(d, L("folder"))
        frow = tk.Frame(d, bg=th["card"])
        frow.pack(fill="x")
        folder = tk.StringVar(value=self.store.download_root())
        tk.Entry(frow, textvariable=folder, bg=th["bg"], fg=th["text"], insertbackground=th["text"], relief="flat",
                 font=(FONT, 10)).pack(side="left", fill="x", expand=True, ipady=5)
        Button(frow, L("browse"), lambda: folder.set(filedialog.askdirectory(parent=d) or folder.get()),
               th["bg"], th["text"], mix(th["bg"], "#FFFFFF", 0.1)).pack(side="left", padx=(6, 0))
        self.label(d, L("set_threads"))
        threads = tk.IntVar(value=s.get("threads", 8))
        self.radio_row(d, threads, [(4, "4x"), (8, "8x"), (16, "16x"), (32, "32x")])
        self.label(d, L("set_parallel"))
        par = tk.IntVar(value=s.get("max_parallel", 3))
        self.radio_row(d, par, [(i, L.num(i)) for i in (1, 2, 3, 5, 8)])
        self.label(d, L("set_speed"))
        sp = tk.IntVar(value=s.get("speed_limit_kbps", 0))
        self.radio_row(d, sp, [(k, L("unlimited") if k == 0 else (f"{k // 1024} MB/s" if k >= 1024 else f"{k} KB/s"))
                               for k in SPEED_OPTIONS])
        self.label(d, L("set_quality"))
        dq = tk.StringVar(value=s.get("default_quality", "best"))
        self.radio_row(d, dq, self.quality_options())
        clip = tk.BooleanVar(value=s.get("clipboard_watch", True))
        tk.Checkbutton(d, text=L("set_clip"), variable=clip, bg=th["card"], fg=th["text"], selectcolor=th["bg"],
                       activebackground=th["card"], activeforeground=th["accent"], font=(FONT, 10),
                       highlightthickness=0).pack(anchor="w", pady=(12, 0))
        ver = ytdlp_version()
        info = (f"{L('engine')}: yt-dlp {ver or L('engine_missing')}   •   FFmpeg: "
                f"{L('ok') if find_ffmpeg() else L('engine_missing')}")
        tk.Label(d, text=info, bg=th["card"], fg=th["muted"], font=(FONT, 9)).pack(anchor="w", pady=(12, 0))

        def save():
            s["download_root"] = folder.get().strip()
            s["threads"] = threads.get()
            s["max_parallel"] = par.get()
            s["default_quality"] = dq.get()
            s["clipboard_watch"] = clip.get()
            self.mgr.set_speed_limit(sp.get())
            self.mgr.dirty = True
            d.destroy()
            self.refresh(True)

        btns = tk.Frame(d, bg=th["card"])
        btns.pack(fill="x", pady=(16, 0))
        Button(btns, L("save"), save, th["accent"], on_accent(th), mix(th["accent"], "#FFFFFF", 0.2),
               font=(FONT, 10, "bold"), padx=18).pack(side="right")
        Button(btns, L("cancel"), d.destroy, th["card"], th["muted"], mix(th["card"], "#FFFFFF", 0.08)).pack(
            side="right", padx=6)
        d.bind("<Escape>", lambda e: d.destroy())
        self.finish_dialog(d)
        return d

    def show_error(self, t):
        th = self.th
        d = self.dialog(self.L("error"), width=640)
        box = tk.Text(d, height=12, bg=th["bg"], fg=th["text"], relief="flat", font=("Consolas", 9), wrap="word",
                      padx=8, pady=6)
        box.insert("1.0", f"{t.url}\n\n{t.error}")
        box.pack(fill="both")
        btns = tk.Frame(d, bg=th["card"])
        btns.pack(fill="x", pady=(10, 0))
        Button(btns, self.L("copy_link"), lambda: self.copy(t.error), th["accent"], on_accent(th)).pack(side="right")
        self.finish_dialog(d)

    def on_close(self):
        self.mgr.shutdown()
        self.root.destroy()


def selftest(root, app):
    """Used by the GitHub build: open every screen once, fail on any error."""
    errors = []
    root.report_callback_exception = lambda *a: errors.append(a)
    now = time.time()
    samples = [
        ("Ubuntu_24.04_Desktop.iso", engine.PAUSED, 4_800_000_000, 2_100_000_000),
        ("Tutorial_Full_HD.mp4", engine.COMPLETED, 850_000_000, 850_000_000),
        ("song.mp3", engine.FAILED, 0, 0),
        ("backup.zip", engine.SCHEDULED, 0, 0),
    ]
    for name, st, total, done in samples:
        t = app.mgr.add("https://example.com/" + name, filename=name, start_at=now + 3600)
        t.status, t.total, t.downloaded = st, total, done
        if st == engine.FAILED:
            t.error = "ERROR: test error"
    steps = [
        lambda: app.refresh(True),
        lambda: app.set_filter("done"), lambda: app.set_filter("failed_tab"), lambda: app.set_filter("all"),
        lambda: app.set_category("Videos"), lambda: app.set_category("all"),
        lambda: app.set_search("song"), lambda: app.set_search(""),
        app.toggle_lang, app.toggle_lang,
        *[lambda n=n: app.set_theme(n) for n in THEMES],
        lambda: app.open_add("https://example.com/file.zip").destroy(),
        lambda: app.open_settings().destroy(),
        lambda: app.show_banner("test", [("OK", None)], 1000),
        lambda: app.show_error(app.mgr.tasks[0]),
    ]

    def run(i=0):
        if i < len(steps):
            try:
                steps[i]()
                root.update()
            except Exception as e:  # noqa: BLE001
                errors.append(e)
            root.after(50, run, i + 1)
        else:
            app.mgr.shutdown()
            app.selftest_errors = errors
            root.destroy()

    root.after(300, run)


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)    # sharp text on HiDPI screens
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SFIDM.Desktop")
        except Exception:  # noqa: BLE001
            pass
    root = tk.Tk()
    if "--selftest" in argv:
        import tempfile
        from pathlib import Path
        tmp = Path(tempfile.mkdtemp())
        store = Store(tmp / "state.json")
        store.settings["download_root"] = str(tmp / "dl")
        app = App(root, store=store, selftest=True)
        selftest(root, app)
        root.mainloop()
        errors = getattr(app, "selftest_errors", ["did not finish"])
        print("SELFTEST", "FAILED" if errors else "OK", errors)
        sys.exit(1 if errors else 0)
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
