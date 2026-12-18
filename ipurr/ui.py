import os
from pathlib import Path
import sys
import time
import tkinter as tk
from tkinter import ttk, font, filedialog
import webbrowser
from PIL import Image, ImageTk

from .i18n import tr
from .model import ALL, FAVORITES, Record, Session, State, ValidationError, merge_states
from .storage import StorageError, atomic_write, backup_encrypt, backup_decrypt, limited_read, save_settings
from .window import WindowsFrame, bounded_geometry, valid_geometry, workarea_geometry, resize_geometry
from .icons import toolbar_icon
from .animation import TypingAnimation
from .humor import MascotHumor, mascot_metrics

ASSETS = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)) / "assets"

PALETTES = {
    "light": {
        "bg": "#FAF8FC", "panel": "#F2EFF6", "field": "#FFFFFF", "text": "#302939",
        "muted": "#71677D", "border": "#DAD3E2", "accent": "#7452A2", "on_accent": "#FFFFFF",
        "selected": "#E5D8F5", "row": "#F5F1F9", "hover": "#EEE7F6", "error": "#A7284D",
        "title": "#F6F2F9",
    },
    "dark": {
        "bg": "#19151F", "panel": "#211B29", "field": "#2C2435", "text": "#EFEAF6",
        "muted": "#B4A8C3", "border": "#43374D", "accent": "#C3A5F5", "on_accent": "#261A37",
        "selected": "#44335B", "row": "#211B29", "hover": "#382A49", "error": "#FFA8BB",
        "title": "#251D2E",
    },
}


class Popup:
    def __init__(self, app, title, width=420):
        self.app = app
        self.previous_grab = app.root.grab_current()
        self.root = tk.Toplevel(app.root)
        self.root.withdraw()
        self.root.title(title)
        self.root.transient(self.previous_grab or app.root)
        self.root.resizable(False, False)
        self.root.configure(bg=app.p["bg"])
        self.root.protocol("WM_DELETE_WINDOW", self.cancel)
        self.root.bind("<Escape>", lambda e: self.cancel())
        self.body = tk.Frame(self.root, bg=app.p["bg"], padx=app.px(16), pady=app.px(14))
        self.body.pack(fill="both", expand=True)
        self.result = None
        self.width = width
        self.error = app.label(self.body, "", color="error", wraplength=app.px(width - 40), justify="left")

    def message(self, key):
        message = self.app.t(key)
        if self.app.humor.enabled and key in ("invalid_ip", "invalid_port", "duplicate_record", "duplicate_group"):
            message += "\n" + self.app.t("joke_" + key)
        self.error.configure(text=message)
        if not self.error.winfo_manager():
            self.error.pack(fill="x", pady=(self.app.px(8), 0))
        self.root.update_idletasks()
        self.root.geometry(f"{max(self.root.winfo_width(), self.root.winfo_reqwidth())}x{self.root.winfo_reqheight()}")

    def finish(self, result=None):
        self.result = result
        self.cancel()

    def cancel(self):
        try:
            if self.root.grab_current() == self.root:
                self.root.grab_release()
        except tk.TclError:
            pass
        if self.root.winfo_exists():
            self.root.destroy()

    def buttons(self, actions):
        row = tk.Frame(self.body, bg=self.app.p["bg"])
        row.pack(fill="x", pady=(self.app.px(12), 0))
        for label, command, primary in reversed(actions):
            self.app.button(row, label, command, primary=primary).pack(side="right", padx=(self.app.px(6), 0))
        return row

    def run(self, focus=None, enter=None):
        if enter:
            self.root.bind("<Return>", lambda e: enter())
        self.root.update_idletasks()
        width = max(self.root.winfo_reqwidth(), self.app.px(self.width))
        height = self.root.winfo_reqheight()
        parent = self.app.window_rect()
        work = self.app.workarea(parent)
        x, y = parent[0] + (parent[2] - width) // 2, parent[1] + (parent[3] - height) // 2
        x, y, width, height = bounded_geometry((x, y, width, height), work, (width, height))
        self.root.geometry(f"{width}x{height}+0+0")
        self.root.deiconify()
        self.root.update_idletasks()
        if sys.platform == "win32":
            try:
                import ctypes
                from ctypes import wintypes as wt
                u = ctypes.windll.user32
                u.GetAncestor.argtypes = [wt.HWND, wt.UINT]
                u.GetAncestor.restype = wt.HWND
                hwnd = u.GetAncestor(self.root.winfo_id(), 2)
                u.SetWindowPos.argtypes = [wt.HWND, wt.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wt.UINT]
                u.SetWindowPos(hwnd, None, x, y, 0, 0, 0x0015)
            except (OSError, AttributeError):
                self.root.geometry(f"+{max(0, x)}+{max(0, y)}")
        else:
            self.root.geometry(f"+{max(0, x)}+{max(0, y)}")
        if not self.root.winfo_viewable():
            self.root.wait_visibility()
        self.root.grab_set()
        if focus is not None:
            focus.focus_set()
        else:
            self.root.focus_set()
        self.app.root.wait_window(self.root)
        try:
            if self.previous_grab is not None and self.previous_grab.winfo_exists():
                self.previous_grab.grab_set()
                self.previous_grab.focus_set()
        except tk.TclError:
            pass
        return self.result


class App:
    def __init__(self, root, state, save, folder=None, settings=None, demo=False):
        self.root = root
        self.session = Session(state, save)
        self.folder = Path(folder) if folder is not None else None
        self.settings = settings or {}
        self.demo = demo
        self.lang = self.settings.get("lang") if self.settings.get("lang") in ("es", "en") else "es"
        self.theme = self.settings.get("theme") if self.settings.get("theme") in PALETTES else "light"
        self.p = PALETTES[self.theme]
        self.current_group = state.groups[0].id
        self.sort_key = None
        self.descending = False
        self.query = tk.StringVar(root)
        self.search_job = None
        self.search_placeholder = False
        self.status_job = None
        self.geometry_job = None
        self.tick_job = None
        self.typing = TypingAnimation()
        self.humor = MascotHumor(demo=demo, enabled=self.settings.get("humor") is not False)
        self.displayed_line = None
        self.frame_index = 1
        self.displayed_art = None
        self.celebration = None
        self.celebrate_until = 0.0
        self.last_window_check = 0.0
        self.maximized = False
        self.restore_rectangle = None
        self.frame = None
        self.drag = None
        self.resize_anchor = None
        self.closing = False
        self.ready = False
        self.custom_chrome = sys.platform == "win32"
        self.dpi = self.initial_dpi()
        self.fonts = {
            "normal": font.Font(root=root, family="Segoe UI", size=-self.px(12)),
            "small": font.Font(root=root, family="Segoe UI", size=-self.px(11)),
            "bold": font.Font(root=root, family="Segoe UI", size=-self.px(12), weight="bold"),
            "title": font.Font(root=root, family="Segoe UI", size=-self.px(16), weight="bold"),
            "heading": font.Font(root=root, family="Segoe UI", size=-self.px(12), weight="bold"),
        }
        self.images = {name: Image.open(ASSETS / f"{name}.png").convert("RGBA") for name in
                       ("type0", "type1", "type2", "type3", "saved", "trash", "move", "error", "search", "open", "icon", "idle", "coffee", "sleep", "glare", "frustrated")}
        self.photo_cache = {}
        self.icon_cache = {}
        self.root.title("IPurr")
        self.root.iconphoto(True, self.photo("icon", 48))
        if sys.platform == "win32":
            try:
                self.root.iconbitmap(default=str(ASSETS / "IPurr.ico"))
            except tk.TclError:
                pass
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        if self.custom_chrome:
            self.root.overrideredirect(True)
        default = (0, 0, self.px(790), self.px(465))
        work = self.workarea()
        default = (work[0] + (work[2] - work[0] - default[2]) // 2,
                   work[1] + (work[3] - work[1] - default[3]) // 2, default[2], default[3])
        requested = self.settings.get("geometry")
        preferred = tuple(requested) if valid_geometry(requested) else default
        initial = bounded_geometry(preferred, work, self.minimum())
        self.root.minsize(min(self.minimum()[0], work[2] - work[0]), min(self.minimum()[1], work[3] - work[1]))
        self.root.geometry(f"{initial[2]}x{initial[3]}+{max(0, initial[0])}+{max(0, initial[1])}")
        self.root.bind("<Alt-F4>", lambda e: self.close())
        self.root.bind("<Control-n>", lambda e: self.record_form())
        self.root.bind("<Control-f>", lambda e: self.search.focus_set())
        self.root.bind("<Control-z>", self.undo_shortcut)
        self.root.bind("<Configure>", self.on_configure, add="+")
        self.root.bind("<Map>", self.on_map, add="+")
        self.query.trace_add("write", self.on_query)
        self.build()
        self.root.deiconify()
        self.root.update_idletasks()
        if self.custom_chrome:
            try:
                self.frame = WindowsFrame(self.root, ASSETS / "IPurr.ico")
                self.frame.position(bounded_geometry(preferred, self.frame.workarea(preferred), self.minimum()))
            except (OSError, AttributeError):
                self.custom_chrome = False
                self.root.withdraw()
                self.root.overrideredirect(False)
                self.build()
                self.root.deiconify()
        self.ready = True
        self.tree.focus_set()
        if self.frame and self.settings.get("maximized") is True:
            self.toggle_maximize()
        self.tick()

    def t(self, key, **values):
        return tr(self.lang, key, **values)

    def initial_dpi(self):
        return max(96, min(288, round(self.root.winfo_fpixels("1i"))))

    def px(self, number):
        return max(1, round(number * self.dpi / 96))

    def minimum(self):
        return self.px(690), self.px(380)

    def window_rect(self):
        if self.frame:
            try:
                return self.frame.rect()
            except OSError:
                pass
        return self.root.winfo_x(), self.root.winfo_y(), self.root.winfo_width(), self.root.winfo_height()

    def workarea(self, rect=None):
        if self.frame:
            return self.frame.workarea(rect)
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def photo(self, name, size):
        key = name, size
        if key not in self.photo_cache:
            image = self.images[name].copy()
            image.thumbnail((size, size), Image.Resampling.LANCZOS)
            self.photo_cache[key] = ImageTk.PhotoImage(image, master=self.root)
        return self.photo_cache[key]

    def label(self, parent, text, variant="normal", color="text", bg=None, **options):
        return tk.Label(parent, text=text, bg=bg or self.p["bg"], fg=self.p[color],
                        font=self.fonts[variant], **options)

    def button(self, parent, text, command, primary=False, bg=None, width=None):
        background = self.p["accent"] if primary else (bg or self.p["panel"])
        fg = self.p["on_accent"] if primary else self.p["text"]
        kwargs = {} if width is None else {"width": width}
        return tk.Button(parent, text=text, command=command, bg=background, fg=fg, bd=0, relief="flat",
                         activebackground=self.p["accent"] if primary else self.p["hover"],
                         activeforeground=fg, font=self.fonts["bold"] if primary else self.fonts["normal"],
                         highlightthickness=1, highlightbackground=background, highlightcolor=self.p["accent"],
                         padx=self.px(9), pady=self.px(3), cursor="hand2", **kwargs)

    def icon_photo(self, name, size=17, color="text"):
        pixels = self.px(size)
        key = name, pixels, self.p[color]
        if key not in self.icon_cache:
            self.icon_cache[key] = ImageTk.PhotoImage(toolbar_icon(name, pixels, self.p[color]), master=self.root)
        return self.icon_cache[key]

    def icon_button(self, parent, name, command, bg=None, width=34, description=""):
        background = bg or self.p["title"]
        return tk.Button(parent, image=self.icon_photo(name), text=description, compound="none",
                         command=command, bg=background, bd=0, relief="flat",
                         activebackground=self.p["hover"], highlightthickness=1,
                         highlightbackground=background, highlightcolor=self.p["accent"],
                         width=self.px(width), pady=self.px(4), cursor="hand2")

    def entry(self, parent, variable, show=None):
        return tk.Entry(parent, textvariable=variable, bg=self.p["field"], fg=self.p["text"],
                        insertbackground=self.p["text"], selectbackground=self.p["selected"],
                        selectforeground=self.p["text"], relief="flat", bd=0, highlightthickness=1,
                        highlightbackground=self.p["border"], highlightcolor=self.p["accent"],
                        font=self.fonts["normal"], show=show or "")

    def combo(self, parent, variable, values):
        return ttk.Combobox(parent, textvariable=variable, values=values, state="readonly", style="IPurr.TCombobox")

    def styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("IPurr.Treeview", background=self.p["field"], fieldbackground=self.p["field"],
                        foreground=self.p["text"], font=self.fonts["normal"], rowheight=self.px(31),
                        borderwidth=0, relief="flat")
        style.map("IPurr.Treeview", background=[("selected", self.p["selected"])],
                  foreground=[("selected", self.p["text"])])
        style.configure("IPurr.Treeview.Heading", font=self.fonts["heading"], background=self.p["panel"],
                        foreground=self.p["text"], relief="flat", padding=(self.px(4), self.px(6)))
        style.map("IPurr.Treeview.Heading", background=[("active", self.p["hover"])])
        style.configure("IPurr.TCombobox", foreground=self.p["text"], background=self.p["panel"],
                        fieldbackground=self.p["field"], arrowcolor=self.p["text"], bordercolor=self.p["border"],
                        font=self.fonts["normal"])
        style.map("IPurr.TCombobox", fieldbackground=[("readonly", self.p["field"])],
                  foreground=[("readonly", self.p["text"])], selectbackground=[("readonly", self.p["selected"])],
                  selectforeground=[("readonly", self.p["text"])])
        self.root.option_add("*TCombobox*Listbox.background", self.p["field"])
        self.root.option_add("*TCombobox*Listbox.foreground", self.p["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", self.p["selected"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", self.p["text"])
        self.root.option_add("*TCombobox*Listbox.font", self.fonts["normal"])
        for name in ("Vertical", "Horizontal"):
            style.configure(f"IPurr.{name}.TScrollbar", background=self.p["border"], troughcolor=self.p["bg"],
                            bordercolor=self.p["bg"], arrowcolor=self.p["muted"], lightcolor=self.p["border"],
                            darkcolor=self.p["border"], width=self.px(10))

    def configure_table_columns(self):
        definitions = (
            ("favorite", "☆", 28, 26, False, "center"),
            ("name", self.t("name"), 126, 80, True, "w"),
            ("host", self.t("host"), 144, 95, True, "w"),
            ("port", self.t("port"), 76, 68, False, "center"),
            ("note", self.t("note"), 118, 68, True, "w"),
            ("actions", "", 28, 25, False, "center"),
            ("go", "", 53, 49, False, "center"),
        )
        for col, label, size, min_size, stretch, anchor in definitions:
            options = {"text": label, "anchor": anchor}
            if col not in ("go", "actions"):
                options["command"] = lambda c=col: self.sort(c)
            self.tree.heading(col, **options)
            measured = self.fonts["heading"].measure(label) + self.px(20) if label else 0
            minimum = max(self.px(min_size), measured)
            width = max(self.px(size), minimum)
            self.tree.column(col, width=width, minwidth=minimum, stretch=stretch, anchor=anchor)

    def build(self):
        selected = self.selected() if hasattr(self, "tree") and self.tree.winfo_exists() else None
        if hasattr(self, "shell"):
            self.shell.destroy()
        self.p = PALETTES[self.theme]
        self.root.configure(bg=self.p["border"])
        self.styles()
        self.shell = tk.Frame(self.root, bg=self.p["bg"], highlightbackground=self.p["border"], highlightthickness=1)
        self.shell.pack(fill="both", expand=True)
        self.shell.grid_columnconfigure(0, weight=1)
        self.shell.grid_rowconfigure(2, weight=1)
        bar = tk.Frame(self.shell, bg=self.p["title"], height=self.px(39))
        bar.grid(row=0, column=0, sticky="ew")
        bar.pack_propagate(False)
        brand = tk.Frame(bar, bg=self.p["title"])
        brand.pack(side="left", fill="y", padx=(self.px(11), self.px(9)))
        logo = tk.Label(brand, image=self.photo("icon", self.px(25)), bg=self.p["title"])
        logo.pack(side="left", padx=(0, self.px(5)))
        title = self.label(brand, "IPurr", "title", bg=self.p["title"])
        title.pack(side="left")
        if self.custom_chrome:
            self.icon_button(bar, "close", self.close, description=self.t("close")).pack(side="right", fill="y")
            self.max_button = self.icon_button(bar, "restore" if self.maximized else "maximize", self.toggle_maximize,
                                               description=self.t("restore_window" if self.maximized else "maximize_window"))
            self.max_button.pack(side="right", fill="y")
            self.icon_button(bar, "minimize", self.minimize, description=self.t("minimize_window")).pack(side="right", fill="y")
        self.icon_button(bar, "moon" if self.theme == "light" else "sun", self.toggle_theme,
                         description=self.t("theme")).pack(side="right", fill="y", padx=self.px(3))
        self.button(bar, "ES", lambda: self.change_language("es"), primary=self.lang == "es", bg=self.p["title"], width=2).pack(side="right", pady=self.px(5))
        self.button(bar, "EN", lambda: self.change_language("en"), primary=self.lang == "en", bg=self.p["title"], width=2).pack(side="right", pady=self.px(5))
        if self.custom_chrome:
            for widget in (bar, brand, logo, title):
                widget.bind("<Button-1>", self.start_drag)
                widget.bind("<B1-Motion>", self.move_drag)
                widget.bind("<ButtonRelease-1>", self.end_drag)
                widget.bind("<Double-Button-1>", self.toggle_maximize)
        tk.Frame(self.shell, bg=self.p["border"], height=1).grid(row=1, column=0, sticky="ew")
        area = tk.Frame(self.shell, bg=self.p["bg"])
        area.grid(row=2, column=0, sticky="nsew")
        side = tk.Frame(area, bg=self.p["panel"], width=self.px(152))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        groupbar = tk.Frame(side, bg=self.p["panel"])
        groupbar.pack(fill="x", padx=self.px(8), pady=(self.px(8), self.px(3)))
        self.label(groupbar, self.t("groups"), "bold", bg=self.p["panel"]).pack(side="left")
        self.icon_button(groupbar, "add", self.add_group, bg=self.p["panel"], width=22,
                         description=self.t("add_group")).pack(side="right")
        self.icon_button(groupbar, "more", self.group_menu_button, bg=self.p["panel"], width=22,
                         description=self.t("groups")).pack(side="right")
        height = self.root.winfo_height()
        self.mascot_size, stage, self.speech_allowed = mascot_metrics(
            height if height > 1 else self.px(465), self.humor.enabled, self.px)
        self.mascot = tk.Frame(side, bg=self.p["panel"], height=stage)
        self.mascot.pack(side="bottom", fill="x", pady=(self.px(3), self.px(4)))
        self.mascot.pack_propagate(False)
        self.displayed_art = f"type{self.frame_index}"
        self.displayed_line = None
        self.cat_label = tk.Label(self.mascot, image=self.photo(self.displayed_art, self.mascot_size), bg=self.p["panel"],
                                  bd=0, cursor="hand2", takefocus=True)
        self.cat_label.place(relx=0.5, rely=1.0, anchor="s")
        self.cat_label.bind("<Button-1>", self.cat_click)
        self.cat_label.bind("<Return>", self.cat_click)
        self.cat_label.bind("<space>", self.cat_click)
        self.cat_label.bind("<Button-3>", self.cat_menu)
        self.cat_label.bind("<Shift-F10>", self.cat_menu)
        self.speech = self.label(self.mascot, "", "small", bg=self.p["field"], wraplength=self.px(128),
                                 justify="center", padx=self.px(4), pady=self.px(3),
                                 highlightbackground=self.p["border"], highlightthickness=1)
        groupbox = tk.Frame(side, bg=self.p["panel"])
        groupbox.pack(fill="both", expand=True, padx=self.px(6))
        self.groups = tk.Listbox(groupbox, selectmode="browse", exportselection=False,
                                 background=self.p["panel"], foreground=self.p["text"],
                                 selectbackground=self.p["selected"], selectforeground=self.p["text"],
                                 font=self.fonts["normal"], bd=0, highlightthickness=0,
                                 activestyle="none", relief="flat", height=5)
        gscroll = ttk.Scrollbar(groupbox, orient="vertical", command=self.groups.yview, style="IPurr.Vertical.TScrollbar")
        self.groups.pack(side="left", fill="both", expand=True)
        self.groups.configure(yscrollcommand=lambda first, last: self.scrollbar_update(
            gscroll, first, last, lambda: gscroll.pack(side="right", fill="y", before=self.groups), gscroll.pack_forget))
        self.groups.bind("<<ListboxSelect>>", self.group_selected)
        self.groups.bind("<Button-3>", self.group_context)
        tk.Frame(area, bg=self.p["border"], width=1).pack(side="left", fill="y")
        content = tk.Frame(area, bg=self.p["bg"], padx=self.px(11), pady=self.px(9))
        content.pack(side="left", expand=True, fill="both")
        tools = tk.Frame(content, bg=self.p["bg"])
        tools.pack(fill="x", pady=(0, self.px(9)))
        search_box = tk.Frame(tools, bg=self.p["field"], highlightthickness=1, highlightbackground=self.p["border"])
        search_box.pack(side="left", expand=True, fill="x", ipady=self.px(2))
        tk.Label(search_box, image=self.icon_photo("search", 18, "muted"), bg=self.p["field"], bd=0).pack(
            side="left", padx=(self.px(8), self.px(5)))
        self.search = self.entry(search_box, self.query)
        self.search.configure(highlightthickness=0)
        self.search.pack(side="left", fill="x", expand=True, ipady=self.px(5))
        self.search.bind("<FocusIn>", self.search_focus)
        self.search.bind("<FocusOut>", self.search_blur)
        self.search.bind("<Escape>", lambda e: self.query.set(""))
        self.icon_button(search_box, "close", lambda: (self.query.set(""), self.search.focus_set()),
                         bg=self.p["field"], width=24, description=self.t("clear_search")).pack(side="right", padx=self.px(2))
        self.button(tools, f"+ {self.t('new_ip')}", self.record_form, primary=True).pack(side="right", padx=(self.px(8), 0), ipady=self.px(3))
        tablebox = tk.Frame(content, bg=self.p["border"], padx=1, pady=1)
        tablebox.pack(fill="both", expand=True)
        columns = ("favorite", "name", "host", "port", "note", "actions", "go")
        self.tree = ttk.Treeview(tablebox, columns=columns, show="headings", selectmode="browse", style="IPurr.Treeview")
        self.configure_table_columns()
        self.tree.grid(row=0, column=0, sticky="nsew")
        ybar = ttk.Scrollbar(tablebox, orient="vertical", command=self.tree.yview, style="IPurr.Vertical.TScrollbar")
        xbar = ttk.Scrollbar(tablebox, orient="horizontal", command=self.tree.xview, style="IPurr.Horizontal.TScrollbar")
        ybar.grid(row=0, column=1, sticky="ns")
        xbar.grid(row=1, column=0, sticky="ew")
        self.tree.configure(
            yscrollcommand=lambda first, last: self.scrollbar_update(ybar, first, last, ybar.grid, ybar.grid_remove),
            xscrollcommand=lambda first, last: self.scrollbar_update(xbar, first, last, xbar.grid, xbar.grid_remove))
        tablebox.columnconfigure(0, weight=1)
        tablebox.rowconfigure(0, weight=1)
        self.tree.tag_configure("even", background=self.p["field"])
        self.tree.tag_configure("odd", background=self.p["row"])
        self.tree.bind("<Button-1>", self.table_click)
        self.tree.bind("<Double-1>", self.table_double)
        self.tree.bind("<Button-3>", self.table_context)
        self.tree.bind("<Delete>", lambda e: self.delete_selected())
        self.tree.bind("<Return>", lambda e: self.open_selected())
        self.tree.bind("<Control-c>", lambda e: self.copy_selected(True))
        self.tree.bind("<Motion>", self.table_hover)
        self.empty = self.label(tablebox, "", color="muted", bg=self.p["field"])
        tk.Frame(self.shell, bg=self.p["border"], height=1).grid(row=3, column=0, sticky="ew")
        foot = tk.Frame(self.shell, bg=self.p["title"], height=self.px(35))
        foot.grid(row=4, column=0, sticky="ew")
        foot.pack_propagate(False)
        self.footer = foot
        self.label(foot, "@xytsource", "small", "muted", bg=self.p["title"]).pack(side="left", padx=self.px(10))
        self.count = self.label(foot, "", "small", "muted", bg=self.p["title"])
        self.count.pack(side="left", padx=self.px(7))
        if self.custom_chrome:
            grip = tk.Label(foot, image=self.icon_photo("resize", 19, "muted"), bg=self.p["title"], cursor="size_nw_se", bd=0)
            grip.pack(side="right", fill="y", padx=(self.px(4), self.px(7)))
            self.resize_grip = grip
            grip.bind("<Button-1>", self.start_resize)
            grip.bind("<B1-Motion>", self.move_resize)
            grip.bind("<ButtonRelease-1>", self.end_drag)
        self.status = self.label(foot, "", "small", "muted", bg=self.p["title"])
        self.status.pack(side="right", padx=self.px(7))
        self.button(foot, self.t("backup_menu"), self.backup_menu, bg=self.p["title"]).pack(side="right")
        self.undo_button = self.button(foot, self.t("undo"), self.undo, bg=self.p["title"])
        self.undo_button.pack(side="right")
        self.populate_groups()
        self.refresh(selected)
        self.set_status()
        self.search_blur()
        self.update_window_controls()

    def scrollbar_update(self, scrollbar, first, last, reveal, hide):
        if not scrollbar.winfo_exists():
            return
        scrollbar.set(first, last)
        needed = float(first) > 0.0001 or float(last) < 0.9999
        visible = bool(scrollbar.winfo_manager())
        if needed and not visible:
            reveal()
        elif not needed and visible:
            hide()

    def search_focus(self, event=None):
        if self.search_placeholder:
            self.search_placeholder = False
            self.search.delete(0, "end")
            self.search.configure(fg=self.p["text"])

    def search_blur(self, event=None):
        if not self.query.get():
            self.search_placeholder = True
            self.search.configure(fg=self.p["muted"])
            self.query.set(self.t("search"))
        elif self.query.get() != self.t("search"):
            self.search_placeholder = False

    def on_query(self, *args):
        if not hasattr(self, "tree"):
            return
        if self.search_job is not None:
            self.root.after_cancel(self.search_job)
        self.search_job = self.root.after(120, self.filter_now)

    def filter_now(self):
        self.search_job = None
        self.refresh()

    def query_text(self):
        return "" if getattr(self, "search_placeholder", False) else self.query.get()

    def populate_groups(self):
        self.group_ids = [ALL, FAVORITES] + [g.id for g in self.session.state.groups]
        if self.current_group not in self.group_ids:
            self.current_group = self.session.state.groups[0].id
        self.groups.delete(0, "end")
        self.groups.insert("end", f"≡  {self.t('all')}", f"★  {self.t('favorites')}")
        for g in self.session.state.groups:
            self.groups.insert("end", f"▱  {g.name}")
        index = self.group_ids.index(self.current_group)
        self.groups.selection_set(index)
        self.groups.see(index)

    def group_selected(self, event=None):
        selection = self.groups.curselection()
        if selection:
            new = self.group_ids[selection[0]]
            if new != self.current_group:
                self.current_group = new
                self.refresh()

    def selected(self):
        if not hasattr(self, "tree"):
            return None
        selection = self.tree.selection()
        return selection[0] if selection else None

    def refresh(self, selected=None):
        selected = selected or self.selected()
        rows = self.session.state.visible(self.current_group, self.query_text(), self.sort_key, self.descending)
        items = self.tree.get_children()
        if items:
            self.tree.delete(*items)
        for i, r in enumerate(rows):
            self.tree.insert("", "end", iid=r.id, values=("★" if r.favorite else "☆", r.name, r.host, r.port, r.note, "⋯", self.t("go")), tags=("odd" if i % 2 else "even",))
        if selected and self.tree.exists(selected):
            self.tree.selection_set(selected)
            self.tree.focus(selected)
            self.tree.see(selected)
        self.count.configure(text=self.t("record_count_single" if len(rows) == 1 else "record_count", count=len(rows)))
        if rows:
            self.empty.place_forget()
        else:
            self.empty.configure(text=self.t("no_results" if self.query_text() else "no_records"))
            self.empty.place(relx=0.5, rely=0.44, anchor="center")
        self.undo_button.configure(state="normal" if self.session.previous else "disabled")

    def sort(self, column):
        self.descending = not self.descending if self.sort_key == column else False
        self.sort_key = column
        self.refresh()

    def table_hover(self, event):
        row = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        self.tree.configure(cursor="hand2" if row and col in ("#1", "#6", "#7") else "")

    def table_click(self, event):
        row = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if not row or self.tree.identify_region(event.x, event.y) != "cell":
            return
        if col in ("#1", "#6", "#7"):
            self.tree.selection_set(row)
            self.tree.focus(row)
            self.tree.focus_set()
            if col == "#1":
                self.toggle_favorite(row)
            elif col == "#6":
                self.record_menu(row, event.x_root, event.y_root)
            else:
                self.open_record(row)
            return "break"

    def table_double(self, event):
        row = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if row and col not in ("#1", "#6", "#7") and self.tree.identify_region(event.x, event.y) == "cell":
            self.record_form(row)
            return "break"

    def table_context(self, event):
        row = self.tree.identify_row(event.y)
        if row:
            self.tree.selection_set(row)
            self.tree.focus(row)
            self.record_menu(row, event.x_root, event.y_root)

    def menu(self, entries, x, y):
        menu = tk.Menu(self.root, tearoff=False, bg=self.p["field"], fg=self.p["text"],
                       activebackground=self.p["selected"], activeforeground=self.p["text"], font=self.fonts["normal"])
        for entry in entries:
            if entry is None:
                menu.add_separator()
            else:
                name, callback = entry
                menu.add_command(label=self.t(name), command=callback)
        try:
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def record_menu(self, record_id, x, y):
        r = self.session.state.record(record_id)
        self.menu([
            ("edit", lambda: self.record_form(r.id)),
            ("move", lambda: self.move_record(r.id)),
            ("favorite_remove" if r.favorite else "favorite_add", lambda: self.toggle_favorite(r.id)),
            None, ("copy_ip", lambda: self.copy_record(r.id, False)),
            ("copy_url", lambda: self.copy_record(r.id, True)),
            None, ("delete", lambda: self.delete_record(r.id)),
        ], x, y)

    def group_menu_button(self):
        self.group_menu(self.current_group, self.groups.winfo_rootx() + self.px(30), self.groups.winfo_rooty())

    def group_context(self, event):
        index = self.groups.nearest(event.y)
        if not self.groups.size():
            return
        self.groups.selection_clear(0, "end")
        self.groups.selection_set(index)
        self.current_group = self.group_ids[index]
        self.refresh()
        self.group_menu(self.current_group, event.x_root, event.y_root)

    def group_menu(self, group_id, x, y):
        entries = [("add_group", self.add_group)]
        if group_id not in (ALL, FAVORITES):
            entries += [
                ("rename_group", lambda: self.rename_group(group_id)),
                ("move_up", lambda: self.reorder_group(group_id, -1)),
                ("move_down", lambda: self.reorder_group(group_id, 1)),
                None, ("delete_group", lambda: self.delete_group(group_id)),
            ]
        self.menu(entries, x, y)

    def set_status(self, key=None):
        if self.status_job is not None:
            self.root.after_cancel(self.status_job)
            self.status_job = None
        self.status.configure(text=self.t(key or ("demo" if self.demo else "saved")))
        if key:
            self.status_job = self.root.after(2600, self.set_status)
            self.humor.speak(key)

    def cat_click(self, event=None):
        if not self.closing and self.root.grab_current() is None:
            self.humor.speak()
        return "break"

    def cat_menu(self, event):
        x = event.x_root if event.x_root > 0 else self.cat_label.winfo_rootx()
        y = event.y_root if event.y_root > 0 else self.cat_label.winfo_rooty()
        self.menu([("humor_off" if self.humor.enabled else "humor_on", self.toggle_humor)], x, y)
        return "break"

    def toggle_humor(self):
        self.humor.set_enabled(not self.humor.enabled)
        self.build()
        self.persist_settings()

    def fit_mascot(self):
        size, stage, allowed = mascot_metrics(self.root.winfo_height(), self.humor.enabled, self.px)
        if size != self.mascot_size or allowed != self.speech_allowed:
            self.mascot_size = size
            self.speech_allowed = allowed
            self.mascot.configure(height=stage)
            self.displayed_art = None
        return allowed

    def render_speech(self, line):
        text = line.text(self.lang) if line and self.speech_allowed else None
        if text == self.displayed_line:
            return
        self.displayed_line = text
        if text:
            self.speech.configure(text=text)
            self.speech.place(relx=0.5, y=0, anchor="n", width=self.px(142), height=self.px(52))
            self.speech.lift()
        else:
            self.speech.place_forget()

    def celebrate(self, art):
        self.celebration = art
        self.celebrate_until = time.monotonic() + 1.5

    def commit(self, state, status="saved", art="saved", select=None):
        try:
            changed = self.session.commit(state)
        except (OSError, StorageError, ValidationError) as exc:
            self.show_error(exc)
            return False
        if changed:
            if select is not None:
                self.current_group = select
            self.populate_groups()
            self.refresh()
            self.set_status(status)
            self.celebrate(art)
        return True

    def show_error(self, error):
        key = str(error) if isinstance(error, (StorageError, ValidationError)) else "storage_error"
        self.celebrate("error")
        self.ask("error_title", self.t(key), "error", [("close", True, True)])

    def ask(self, title, text, art, actions, detail=None):
        popup = Popup(self, self.t(title))
        body = tk.Frame(popup.body, bg=self.p["bg"])
        body.pack(fill="x")
        picture = tk.Label(body, image=self.photo(art, self.px(108)), bg=self.p["bg"], bd=0)
        picture.pack(side="left", padx=(0, self.px(10)))
        right = tk.Frame(body, bg=self.p["bg"])
        right.pack(side="left", fill="both", expand=True, pady=self.px(5))
        self.label(right, text, "bold", wraplength=self.px(252), justify="left", anchor="w").pack(fill="x")
        if detail:
            self.label(right, detail, "small", "muted", wraplength=self.px(252), justify="left", anchor="w").pack(fill="x", pady=(self.px(7), 0))
        popup.buttons([(self.t(label), lambda v=value: popup.finish(v), primary) for label, value, primary in actions])
        return popup.run()

    def form_row(self, parent, key, variable, row, values=None, show=None):
        self.label(parent, self.t(key), "bold", anchor="w").grid(row=row, column=0, sticky="w", pady=self.px(4), padx=(0, self.px(12)))
        widget = self.combo(parent, variable, values) if values is not None else self.entry(parent, variable, show)
        widget.grid(row=row, column=1, sticky="ew", pady=self.px(4), ipady=self.px(3) if values is None else 0)
        return widget

    def record_form(self, record_id=None):
        state = self.session.state
        old = state.record(record_id) if record_id else None
        popup = Popup(self, self.t("edit_ip" if old else "new_ip"), 430)
        grid = tk.Frame(popup.body, bg=self.p["bg"])
        grid.pack(fill="x")
        grid.columnconfigure(1, weight=1)
        dest = old.group if old else (self.current_group if self.current_group not in (ALL, FAVORITES) else state.groups[0].id)
        name, host, port, protocol, note, group = (
            tk.StringVar(popup.root, value=value) for value in (
                old.name if old else "", old.host if old else "", str(old.port) if old else "",
                old.protocol.upper() if old else "HTTP", old.note if old else "", state.group(dest).name,
            ))
        first = self.form_row(grid, "name", name, 0)
        self.form_row(grid, "host", host, 1)
        self.form_row(grid, "port", port, 2)
        self.form_row(grid, "protocol", protocol, 3, ["HTTP", "HTTPS"])
        self.form_row(grid, "note", note, 4)
        self.form_row(grid, "group", group, 5, [state.group(dest).name] if old else [g.name for g in state.groups])
        pending = None

        def submit():
            nonlocal pending
            try:
                group_id = next(g.id for g in state.groups if g.name == group.get())
                record = Record.create(group_id, name.get(), host.get(), port.get(), protocol.get().lower(), note.get(),
                                       old.favorite if old else self.current_group == FAVORITES, old.id if old else None)
                fingerprint = record.group, record.name, record.endpoint, record.note
                duplicate = bool(state.duplicates(record)) and (old is None or old.endpoint != record.endpoint)
                if duplicate and pending != fingerprint:
                    pending = fingerprint
                    popup.message("duplicate_record")
                    submit_button.configure(text=self.t("save_anyway"))
                    return
                updated = state.upsert(record, allow_duplicate=duplicate)
                if self.commit(updated, select=self.current_group if self.current_group in (ALL, FAVORITES) else group_id):
                    popup.finish(record.id)
            except (ValidationError, StopIteration) as exc:
                pending = None
                popup.message(str(exc) if isinstance(exc, ValidationError) else "missing_group")
                submit_button.configure(text=self.t("save"))

        row = tk.Frame(popup.body, bg=self.p["bg"])
        row.pack(fill="x", pady=(self.px(10), 0))
        submit_button = self.button(row, self.t("save"), submit, primary=True)
        submit_button.pack(side="right", padx=(self.px(6), 0))
        self.button(row, self.t("cancel"), popup.cancel).pack(side="right")
        result = popup.run(first, submit)
        if result and self.tree.exists(result):
            self.tree.selection_set(result)
            self.tree.focus(result)
            self.tree.see(result)

    def group_name_form(self, group_id=None):
        state = self.session.state
        popup = Popup(self, self.t("rename_group" if group_id else "add_group"), 340)
        name = tk.StringVar(popup.root, value=state.group(group_id).name if group_id else "")
        self.label(popup.body, self.t("name"), "bold", anchor="w").pack(fill="x")
        field = self.entry(popup.body, name)
        field.pack(fill="x", ipady=self.px(5), pady=(self.px(6), 0))
        def submit():
            try:
                if group_id:
                    new_state = state.rename_group(group_id, name.get())
                    new_id = group_id
                else:
                    new_state, new_id = state.add_group(name.get())
                if self.commit(new_state, select=new_id):
                    popup.finish(new_id)
            except ValidationError as exc:
                popup.message(str(exc))
        popup.buttons([ (self.t("cancel"), popup.cancel, False), (self.t("save"), submit, True)])
        popup.run(field, submit)

    def add_group(self):
        self.group_name_form()

    def rename_group(self, group_id):
        self.group_name_form(group_id)

    def reorder_group(self, group_id, offset):
        self.commit(self.session.state.reorder_group(group_id, offset))

    def choose_group(self, title, text, art, exclude):
        groups = [g for g in self.session.state.groups if g.id != exclude]
        if not groups:
            self.show_error(ValidationError("group_not_empty"))
            return None
        popup = Popup(self, self.t(title))
        body = tk.Frame(popup.body, bg=self.p["bg"])
        body.pack(fill="x")
        tk.Label(body, image=self.photo(art, self.px(96)), bg=self.p["bg"], bd=0).pack(side="left", padx=(0, self.px(10)))
        right = tk.Frame(body, bg=self.p["bg"])
        right.pack(side="left", expand=True, fill="x")
        self.label(right, text, "bold", wraplength=self.px(250), justify="left", anchor="w").pack(fill="x")
        choice = tk.StringVar(popup.root, value=groups[0].name)
        field = self.combo(right, choice, [g.name for g in groups])
        field.pack(fill="x", pady=(self.px(9), 0))
        def submit():
            popup.finish(next((g.id for g in groups if g.name == choice.get()), None))
        popup.buttons([(self.t("cancel"), popup.cancel, False), (self.t("move_confirm" if title == "move_title" else "delete"), submit, True)])
        return popup.run(field)

    def move_record(self, record_id):
        state = self.session.state
        r = state.record(record_id)
        destination = self.choose_group("move_title", self.t("move_prompt") + "\n" + r.name, "move", r.group)
        if destination:
            self.commit(state.move(record_id, destination), "moved", "move", destination)

    def delete_group(self, group_id):
        state = self.session.state
        if len(state.groups) == 1:
            self.show_error(ValidationError("last_group"))
            return
        count = sum(r.group == group_id for r in state.records)
        destination = None
        if count:
            destination = self.choose_group("delete_group", self.t("delete_group_move", count=count), "move", group_id)
            if not destination:
                return
        elif not self.ask("delete_group", self.t("delete_group_prompt"), "trash",
                          [("cancel", False, False), ("trash", True, True)], state.group(group_id).name):
            return
        self.commit(state.delete_group(group_id, destination), "deleted", "trash", destination)

    def delete_selected(self):
        if self.selected():
            self.delete_record(self.selected())
        return "break"

    def delete_record(self, record_id):
        state = self.session.state
        r = state.record(record_id)
        if self.ask("delete_title", self.t("delete_prompt"), "trash",
                    [("cancel", False, False), ("trash", True, True)], f"{r.name} · {r.address}"):
            self.commit(state.delete(record_id), "deleted", "trash")

    def toggle_favorite(self, record_id):
        self.commit(self.session.state.favorite(record_id), "saved", "saved")

    def copy_selected(self, url):
        if self.selected():
            self.copy_record(self.selected(), url)
        return "break"

    def copy_record(self, record_id, url):
        record = self.session.state.record(record_id)
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(record.url if url else record.host)
            self.root.update_idletasks()
        except tk.TclError:
            self.show_error(StorageError("clipboard_failed"))
            return
        self.set_status("copied")

    def open_selected(self):
        if self.selected():
            self.open_record(self.selected())
        return "break"

    def open_record(self, record_id):
        url = self.session.state.record(record_id).url
        try:
            if sys.platform == "win32":
                os.startfile(url)
            elif not webbrowser.open(url):
                raise OSError()
        except (OSError, webbrowser.Error):
            self.show_error(StorageError("browser_failed"))
            return
        self.set_status("opened")
        self.celebrate("open")

    def undo_shortcut(self, event):
        if isinstance(event.widget, (tk.Entry, ttk.Entry)):
            return
        self.undo()
        return "break"

    def undo(self):
        try:
            if self.session.undo():
                self.populate_groups()
                self.refresh()
                self.set_status("undone")
                self.celebrate("saved")
        except (OSError, StorageError, ValidationError) as exc:
            self.show_error(exc)

    def backup_menu(self):
        self.menu([("export", self.export_backup), ("import", self.import_backup)],
                  self.status.winfo_rootx(), self.status.winfo_rooty())

    def password_form(self, confirm):
        popup = Popup(self, self.t("password"), 415)
        self.label(popup.body, self.t("password_hint"), color="muted", wraplength=self.px(360), justify="left").pack(fill="x")
        grid = tk.Frame(popup.body, bg=self.p["bg"])
        grid.pack(fill="x", pady=(self.px(6), 0))
        grid.columnconfigure(1, weight=1)
        password, repeated = tk.StringVar(popup.root), tk.StringVar(popup.root)
        first = self.form_row(grid, "password", password, 0, show="•")
        if confirm:
            self.form_row(grid, "password_again", repeated, 1, show="•")
        def submit():
            value = password.get()
            if not 10 <= len(value) <= 256:
                popup.message("invalid_password")
            elif confirm and value != repeated.get():
                popup.message("password_mismatch")
            else:
                popup.finish(value)
        popup.buttons([(self.t("cancel"), popup.cancel, False), (self.t("save"), submit, True)])
        return popup.run(first, submit)

    def export_backup(self):
        path = filedialog.asksaveasfilename(parent=self.root, title=self.t("export"),
                                            defaultextension=".ipurrbackup", filetypes=[("IPurr backup", "*.ipurrbackup")],
                                            initialfile="IPurr.ipurrbackup")
        if not path:
            return
        path = Path(path)
        if path.suffix.lower() != ".ipurrbackup" or (self.folder and path.resolve() in {
                (self.folder / name).resolve() for name in ("vault.ipurr", "vault.previous.ipurr", "settings.json", "ipurr.lock")}):
            self.show_error(StorageError("protected_path"))
            return
        password = self.password_form(True)
        if password is None:
            return
        try:
            atomic_write(path, backup_encrypt(self.session.state, password))
        except (OSError, StorageError, ValidationError) as exc:
            self.show_error(exc)
            return
        self.set_status("exported")
        self.celebrate("saved")

    def import_backup(self):
        path = filedialog.askopenfilename(parent=self.root, title=self.t("import"), filetypes=[("IPurr backup", "*.ipurrbackup")])
        if not path:
            return
        password = self.password_form(False)
        if password is None:
            return
        try:
            incoming = backup_decrypt(limited_read(path), password)
        except (OSError, StorageError, ValidationError) as exc:
            self.show_error(exc)
            return
        state = self.session.state
        try:
            merged, (_, added, skipped) = merge_states(state, incoming)
            actions = [("cancel", None, False), ("import_replace", "replace", False), ("import_merge", "merge", True)]
        except ValidationError:
            merged, added, skipped = None, 0, 0
            actions = [("cancel", None, False), ("import_replace", "replace", True)]
        summary = self.t("import_summary" if merged is not None else "import_limit", groups=len(incoming.groups), records=len(incoming.records), added=added, skipped=skipped)
        result = self.ask("import_title", summary, "move", actions)
        if result == "merge" and merged is not None:
            self.commit(merged, "imported")
        elif result == "replace" and self.ask("import_title", self.t("replace_prompt"), "error",
                                              [("cancel", False, False), ("replace", True, True)]):
            self.commit(incoming, "imported")

    def change_language(self, lang):
        if lang == self.lang:
            return
        query = self.query_text()
        self.search_placeholder = False
        self.query.set(query)
        self.lang = lang
        self.build()
        self.persist_settings()

    def toggle_theme(self):
        query = self.query_text()
        self.search_placeholder = False
        self.query.set(query)
        self.theme = "dark" if self.theme == "light" else "light"
        self.build()
        self.persist_settings()

    def minimize(self):
        if self.frame:
            self.frame.minimize()
        else:
            self.root.iconify()

    def update_window_controls(self):
        if not self.custom_chrome:
            return
        if hasattr(self, "max_button"):
            self.max_button.configure(
                image=self.icon_photo("restore" if self.maximized else "maximize"),
                text=self.t("restore_window" if self.maximized else "maximize_window"))
        if hasattr(self, "resize_grip"):
            self.resize_grip.configure(cursor="" if self.maximized else "size_nw_se")

    def toggle_maximize(self, event=None):
        if not self.frame or self.minimized():
            return "break"
        current = self.window_rect()
        if self.maximized:
            if not valid_geometry(self.restore_rectangle):
                self.restore_rectangle = (current[0], current[1], self.px(790), self.px(465))
            restored = bounded_geometry(self.restore_rectangle, self.workarea(self.restore_rectangle), self.minimum())
            if not self.frame.position(restored):
                self.show_error(ValidationError("window_error"))
                return "break"
            self.maximized = False
            self.restore_rectangle = None
        else:
            work = self.workarea(current)
            if not self.frame.position(workarea_geometry(work)):
                self.show_error(ValidationError("window_error"))
                return "break"
            self.restore_rectangle = current
            self.maximized = True
        self.drag = self.resize_anchor = None
        self.update_window_controls()
        self.persist_settings()
        return "break"

    def start_drag(self, event):
        x, y, _, _ = self.window_rect()
        self.drag = event.x_root, event.y_root, x, y

    def move_drag(self, event):
        if not self.drag:
            return
        sx, sy, x, y = self.drag
        if self.maximized and self.frame:
            if max(abs(event.x_root - sx), abs(event.y_root - sy)) < self.px(5):
                return
            current = self.window_rect()
            previous = self.restore_rectangle or (current[0], current[1], self.px(790), self.px(465))
            width, height = previous[2:]
            fraction = max(0, min(1, (sx - current[0]) / max(1, current[2])))
            work = self.workarea((event.x_root, event.y_root, 1, 1))
            rectangle = bounded_geometry(
                (event.x_root - round(width * fraction), event.y_root - min(self.px(30), max(0, sy - current[1])), width, height),
                work, self.minimum())
            if not self.frame.position(rectangle):
                return
            self.maximized = False
            self.restore_rectangle = None
            self.update_window_controls()
            self.drag = event.x_root, event.y_root, rectangle[0], rectangle[1]
            return
        nx, ny = x + event.x_root - sx, y + event.y_root - sy
        if self.frame:
            self.frame.move(nx, ny)
        else:
            self.root.geometry(f"+{max(0, nx)}+{max(0, ny)}")

    def start_resize(self, event):
        if not self.maximized:
            self.resize_anchor = (event.x_root, event.y_root, self.window_rect())

    def move_resize(self, event):
        if self.resize_anchor and not self.maximized:
            sx, sy, original = self.resize_anchor
            rectangle = resize_geometry(original, event.x_root - sx, event.y_root - sy,
                                        self.workarea(original), self.minimum())
            if self.frame:
                self.frame.position(rectangle)
            else:
                self.root.geometry(f"{rectangle[2]}x{rectangle[3]}")

    def end_drag(self, event=None):
        self.drag = self.resize_anchor = None
        self.persist_settings()

    def minimized(self):
        return self.frame.minimized() if self.frame else self.root.state() == "iconic"

    def adjust_window_to_workarea(self):
        if not self.frame or self.minimized() or self.drag or self.resize_anchor:
            return
        if self.maximized:
            target = workarea_geometry(self.workarea())
            if self.window_rect() != target:
                self.frame.position(target)
        else:
            self.frame.recover_if_offscreen(self.minimum())

    def on_map(self, event):
        if event.widget == self.root and self.ready and self.frame:
            self.adjust_window_to_workarea()

    def on_configure(self, event):
        if event.widget != self.root or not self.ready or self.closing:
            return
        if self.geometry_job is not None:
            self.root.after_cancel(self.geometry_job)
        self.geometry_job = self.root.after(650, self.geometry_changed)

    def geometry_changed(self):
        self.geometry_job = None
        if not self.minimized():
            self.persist_settings()

    def persist_settings(self):
        if not self.folder or self.closing:
            return
        self.settings.update(lang=self.lang, theme=self.theme, maximized=self.maximized, humor=self.humor.enabled)
        if self.maximized and valid_geometry(self.restore_rectangle):
            self.settings["geometry"] = list(self.restore_rectangle)
        elif not self.minimized() and self.root.winfo_viewable():
            rect = self.window_rect()
            if valid_geometry(rect):
                self.settings["geometry"] = list(rect)
        try:
            save_settings(self.folder, self.settings)
        except OSError:
            pass

    def tick(self):
        if self.closing:
            return
        minimized = self.minimized()
        now = time.monotonic()
        visible = not minimized and self.root.winfo_viewable()
        celebrating = now < self.celebrate_until and bool(self.celebration)
        interactive = visible and self.root.grab_current() is None
        allowed = self.fit_mascot() if visible else False
        line = self.humor.step(now, active=interactive and allowed, busy=celebrating)
        self.frame_index = self.typing.step(now, active=visible and not celebrating and line is None)
        if visible:
            if self.frame and now - self.last_window_check >= 0.45:
                self.last_window_check = now
                if self.root.grab_current() is None:
                    new_dpi = max(96, min(288, self.frame.dpi()))
                    if new_dpi != self.dpi and not self.drag and not self.resize_anchor:
                        self.dpi = new_dpi
                        for name, base in (("normal", 12), ("small", 11), ("bold", 12), ("title", 16), ("heading", 12)):
                            self.fonts[name].configure(size=-self.px(base))
                        self.photo_cache.clear()
                        self.icon_cache.clear()
                        work = self.workarea()
                        self.root.minsize(min(self.minimum()[0], work[2] - work[0]),
                                          min(self.minimum()[1], work[3] - work[1]))
                        if not self.query_text():
                            self.search_placeholder = False
                            self.query.set("")
                        self.build()
                    self.adjust_window_to_workarea()
            self.fit_mascot()
            self.render_speech(line)
            art = self.celebration if celebrating else line.art if line is not None else f"type{self.frame_index}"
            if art != self.displayed_art:
                self.cat_label.configure(image=self.photo(art, self.mascot_size))
                self.displayed_art = art
        self.tick_job = self.root.after(80 if not minimized else 500, self.tick)

    def close(self):
        if self.closing:
            return
        self.persist_settings()
        self.closing = True
        for job in (self.tick_job, self.search_job, self.geometry_job, self.status_job):
            if job is not None:
                try:
                    self.root.after_cancel(job)
                except tk.TclError:
                    pass
        self.root.destroy()
        if self.frame:
            self.frame.close()


SIGNATURE = "BY XYTSOURCE"
