"""Cài đặt (tkinter): chọn profile, nhập API key, sửa bối cảnh game, thuật ngữ và tham số.
Hai chế độ:
- "launch": cửa sổ thường, mở khi khởi động; bấm "Bắt đầu dịch" để chạy.
- "live": bảng overlay tối, không viền, nổi trên game (F7 hoặc menu chuột phải); thay đổi
  được áp dụng ngay. Câu hỏi và lỗi hiện ngay trong bảng, không bật hộp thoại Windows.
Mọi hàm ở đây CHỈ được gọi từ luồng chính."""
import dataclasses
import json
import os
import re
import tkinter as tk
import tkinter.font as tkfont
import webbrowser
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

from dotenv import set_key

from .config import Config

ROOT_DIR = Path(__file__).resolve().parent.parent
PROFILES_DIR = ROOT_DIR / "profiles"
ENV_FILE = ROOT_DIR / ".env"
STATE_FILE = ROOT_DIR / "cache" / "settings_ui.json"  # nhớ profile dùng lần trước
API_KEY_URL = "https://aistudio.google.com/apikey"
DEFAULT_LABEL = "(Mặc định: không dùng profile)"

MODELS = ["gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-4-neon", "gemini-4-carbon"]
THINKING_LEVELS = ["minimal", "low", "medium", "high"]

# (tên trường, nhãn, kiểu, nhỏ nhất, lớn nhất, gợi ý)
TRANSLATE_FIELDS = [
    ("context_lines", "Số câu ngữ cảnh", int, 0, 20, "số câu trước gửi kèm để giữ mạch hội thoại"),
    ("timeout_s", "Thời gian chờ (giây)", float, 3, 120, "Gemini im lặng quá lâu thì báo lỗi"),
    ("cache_match", "Độ giống để dùng lại", float, 0.5, 1.0, "0.9 = giống 90%; 1.0 = chỉ khớp chính xác"),
]
OCR_FIELDS = [
    ("stable_ms", "Chờ chữ đứng yên (ms)", int, 0, 5000, "tăng nếu chữ trong game chạy chậm"),
    ("poll_ms", "Chu kỳ kiểm tra (ms)", int, 20, 2000, "nhỏ = phản hồi nhanh hơn, tốn CPU hơn"),
    ("diff_threshold", "Độ nhạy thay đổi", float, 0.1, 50, "nhỏ = nhạy hơn"),
    ("min_ocr_score", "Độ tin cậy OCR tối thiểu", float, 0, 1, "bỏ các dòng đọc kém chắc chắn hơn mức này"),
    ("upscale", "Phóng to ảnh", float, 0.5, 4, "tăng lên 1.5–2.0 nếu chữ trong game nhỏ"),
    ("similar_skip", "Ngưỡng coi như chưa đổi", float, 0.5, 1.0, "chữ giống câu trước từ mức này thì bỏ qua"),
]
DISPLAY_FIELDS = [
    ("font_size", "Cỡ chữ", int, 8, 48, ""),
    ("overlay_alpha", "Độ đậm khung dịch", float, 0.2, 1.0, "1.0 = không trong suốt"),
]
NUMERIC_FIELDS = TRANSLATE_FIELDS + OCR_FIELDS + DISPLAY_FIELDS

# Bảng màu: cửa sổ thường (launch) và overlay tối (live)
LIGHT = dict(muted="gray", link="#1a5fb4", status="#555555", error="#c01c28")
DARK = dict(bg="#161616", panel="#232323", field="#2b2b2b", border="#454545", fg="#e8e8e8",
            muted="#9a9a9a", link="#6cb4ff", accent="#2f6fb5", status="#9a9a9a", error="#ff7b72",
            close_hover="#c42b1c")
OVERLAY_ALPHA = 0.96


# ---------- Tiện ích ----------
def current_api_key():
    return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""


def save_api_key(key):
    """Ghi key vào .env (giữ nguyên các dòng khác) và cập nhật biến môi trường của tiến trình."""
    ENV_FILE.touch(exist_ok=True)
    set_key(str(ENV_FILE), "GEMINI_API_KEY", key, quote_mode="never")
    os.environ["GEMINI_API_KEY"] = key


def parse_glossary(text):
    """Mỗi dòng 'Tiếng Anh = Tiếng Việt'; bỏ qua dòng trống và dòng bắt đầu bằng #."""
    glossary = {}
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        en, sep, vi = line.partition("=")
        if not sep or not en.strip() or not vi.strip():
            raise ValueError(f"Thuật ngữ dòng {n} phải có dạng 'Tiếng Anh = Tiếng Việt': {line}")
        glossary[en.strip()] = vi.strip()
    return glossary


def format_glossary(glossary):
    return "\n".join(f"{k} = {v}" for k, v in glossary.items())


def format_number(value):
    return f"{value:g}" if isinstance(value, float) else str(value)


def last_profile():
    try:
        path = json.loads(STATE_FILE.read_text(encoding="utf-8")).get("last_profile")
    except Exception:
        return None
    if path and (ROOT_DIR / path).exists():
        return ROOT_DIR / path
    return None


def remember_profile(path):
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        value = None
        if path:
            path = Path(path).resolve()
            value = str(path.relative_to(ROOT_DIR)) if path.is_relative_to(ROOT_DIR) else str(path)
        STATE_FILE.write_text(json.dumps({"last_profile": value}), encoding="utf-8")
    except Exception as e:
        print(f"[settings] Không lưu được profile gần nhất: {e}")


def _same(a, b):
    if a is None or b is None:
        return a is b
    return Path(a).resolve() == Path(b).resolve()


# ---------- Cửa sổ / bảng cài đặt ----------
class SettingsWindow:
    def __init__(self, master, cfg=None, profile=None, mode="launch",
                 on_start=None, on_apply=None, on_close=None):
        """cfg=None: nạp cấu hình từ file profile (None = mặc định).
        on_start(cfg, profile): chế độ launch, khi bấm "Bắt đầu dịch".
        on_apply(cfg): chế độ live, khi áp dụng cài đặt vào chương trình đang chạy.
        on_close(): sau khi cửa sổ đóng."""
        self.mode = mode
        self.overlay = mode == "live"
        self.colors = DARK if self.overlay else LIGHT
        self.on_start = on_start
        self.on_apply = on_apply
        self.on_close = on_close
        self.profile = None
        self.base_cfg = Config()   # cấu hình như trong file, dùng để biết có thay đổi chưa lưu
        self.base_key = ""
        self.vars = {}
        self._prompt_cancel = None

        win = tk.Toplevel(master)
        win.title("Game Translator VI - Cài đặt")
        self.win = win
        # Kích thước tính theo điểm ảnh nên phải nhân theo tỉ lệ phóng to của Windows (125%, 150%...)
        self.scale = float(win.tk.call("tk", "scaling")) / (96 / 72)
        if self.overlay:
            self._setup_overlay()
        else:
            win.geometry(f"{self._px(700)}x{self._px(620)}")
            win.minsize(self._px(600), self._px(520))
            win.protocol("WM_DELETE_WINDOW", self.close)
        self._build()

        if cfg is not None:
            self._show(dataclasses.replace(cfg), profile)
        elif not self._load_profile(profile):
            self._show(Config(), None)
        if self.overlay:
            self._center()
        win.lift()
        win.focus_force()

    def _px(self, n):
        return int(n * self.scale)

    # ---------- Overlay ----------
    def _setup_overlay(self):
        c, win = self.colors, self.win
        win.overrideredirect(True)  # bỏ viền và thanh tiêu đề của Windows
        win.attributes("-topmost", True)
        win.attributes("-alpha", OVERLAY_ALPHA)
        win.configure(bg=c["border"])  # viền 1px quanh bảng
        win.bind("<Escape>", lambda e: self._escape())

        style = ttk.Style(win)
        style.theme_use("clam")  # theme mặc định của Windows không đổi được màu nền
        style.configure(".", background=c["bg"], foreground=c["fg"], fieldbackground=c["field"],
                        bordercolor=c["border"], lightcolor=c["field"], darkcolor=c["field"],
                        troughcolor=c["bg"], selectbackground=c["accent"], selectforeground="white",
                        insertcolor=c["fg"], arrowcolor=c["fg"], focuscolor=c["accent"])
        style.configure("TNotebook", background=c["bg"], borderwidth=0)
        style.configure("TNotebook.Tab", background=c["panel"], foreground=c["muted"],
                        padding=(12, 4), borderwidth=0, focuscolor=c["field"])  # ẩn khung chấm focus
        style.map("TNotebook.Tab", background=[("selected", c["field"])],
                  foreground=[("selected", c["fg"])])
        style.configure("TButton", background=c["field"], padding=(12, 3))
        style.map("TButton", background=[("active", c["border"])])
        style.configure("Accent.TButton", background=c["accent"], foreground="white")
        style.map("Accent.TButton", background=[("active", "#3b82d6")])
        style.map("TCombobox", fieldbackground=[("readonly", c["field"])],
                  foreground=[("readonly", c["fg"])], selectbackground=[("readonly", c["field"])],
                  selectforeground=[("readonly", c["fg"])])
        style.configure("TCheckbutton", indicatorbackground=c["field"], indicatorforeground=c["fg"])
        style.map("TCheckbutton", background=[("active", c["bg"])])
        style.configure("Vertical.TScrollbar", background=c["field"], arrowcolor=c["muted"])
        # Danh sách xổ xuống của Combobox là Listbox thường: đặt màu qua option database
        win.option_add("*TCombobox*Listbox.background", c["field"])
        win.option_add("*TCombobox*Listbox.foreground", c["fg"])
        win.option_add("*TCombobox*Listbox.selectBackground", c["accent"])
        win.option_add("*TCombobox*Listbox.selectForeground", "white")

    def _build_titlebar(self):
        c = self.colors
        bar = tk.Frame(self.body, bg=c["panel"])
        bar.pack(fill="x")
        self.title_label = tk.Label(bar, text="", bg=c["panel"], fg=c["fg"],
                                    font=("Segoe UI", 10, "bold"), padx=10, pady=6)
        self.title_label.pack(side="left")
        hint = tk.Label(bar, text="F7 hoặc Esc để đóng · kéo thanh này để di chuyển",
                        bg=c["panel"], fg=c["muted"], font=("Segoe UI", 9))
        hint.pack(side="left")
        close = tk.Label(bar, text="✕", bg=c["panel"], fg=c["fg"], font=("Segoe UI", 11),
                         padx=14, cursor="hand2")
        close.pack(side="right", fill="y")
        close.bind("<Button-1>", lambda e: self.close())
        close.bind("<Enter>", lambda e: close.configure(bg=c["close_hover"]))
        close.bind("<Leave>", lambda e: close.configure(bg=c["panel"]))
        for w in (bar, self.title_label, hint):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._drag)

    def _start_drag(self, e):
        self._dx = e.x_root - self.win.winfo_x()
        self._dy = e.y_root - self.win.winfo_y()

    def _drag(self, e):
        self.win.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _center(self):
        w, h = self._px(680), self._px(600)
        x = (self.win.winfo_screenwidth() - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f"{w}x{h}+{x}+{y}")

    def _escape(self):
        if self.prompt.winfo_manager():  # đang hiện câu hỏi -> Esc = huỷ câu hỏi
            self._prompt_choice(self._prompt_cancel)
        else:
            self.close()

    # ---------- Dựng giao diện ----------
    def _build(self):
        self.body = ttk.Frame(self.win)
        if self.overlay:
            self.body.pack(fill="both", expand=True, padx=1, pady=1)
            self._build_titlebar()
        else:
            self.body.pack(fill="both", expand=True)
            top = ttk.Frame(self.body, padding=(10, 10, 10, 0))
            top.pack(fill="x")
            ttk.Label(top, text="Profile:").pack(side="left")
            self.profile_var = tk.StringVar()
            self.profile_box = ttk.Combobox(top, textvariable=self.profile_var, state="readonly", width=34)
            self.profile_box.pack(side="left", padx=6)
            self.profile_box.bind("<<ComboboxSelected>>", self._on_profile_selected)
            ttk.Button(top, text="Lưu", command=self.save).pack(side="left")
            ttk.Button(top, text="Lưu thành profile mới...", command=self.save_as).pack(side="left", padx=(6, 0))

        self.notebook = ttk.Notebook(self.body)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)
        self._build_game_tab()
        self.translate_tab = self._build_translate_tab()
        self._build_numeric_tab("Nhận dạng chữ", OCR_FIELDS)
        self._build_display_tab()

        # Thanh câu hỏi trong bảng overlay (thay cho hộp thoại); chỉ hiện khi cần
        self.prompt = ttk.Frame(self.body, padding=(10, 0, 10, 8))

        self.bottom = ttk.Frame(self.body, padding=(10, 0, 10, 10))
        self.bottom.pack(fill="x")
        self.status = ttk.Label(self.bottom, text="", foreground=self.colors["status"])
        self.status.pack(side="left", fill="x", expand=True)
        if self.mode == "launch":
            ttk.Button(self.bottom, text="Bắt đầu dịch", command=self.start).pack(side="right")
        else:
            ttk.Button(self.bottom, text="Đóng", command=self.close).pack(side="right")
            ttk.Button(self.bottom, text="Lưu", command=self.save).pack(side="right", padx=6)
            ttk.Button(self.bottom, text="Áp dụng", style="Accent.TButton",
                       command=self.apply).pack(side="right")

    def _scrolled_text(self, parent, **kw):
        frame = ttk.Frame(parent)
        if self.overlay:
            c = self.colors
            kw.update(bg=c["field"], fg=c["fg"], insertbackground=c["fg"], relief="flat",
                      selectbackground=c["accent"], selectforeground="white",
                      highlightthickness=1, highlightbackground=c["border"], highlightcolor=c["accent"])
        text = tk.Text(frame, undo=True, font=("Segoe UI", 10), **kw)
        sb = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)
        return frame, text

    def _hint(self, parent, text):
        return ttk.Label(parent, text=text, foreground=self.colors["muted"])

    def _build_game_tab(self):
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="Game")
        ttk.Label(tab, text="Bối cảnh game: thể loại, nhân vật, giới tính, cách xưng hô, giọng văn...").pack(anchor="w")
        frame, self.context_text = self._scrolled_text(tab, height=10, wrap="word")
        frame.pack(fill="both", expand=True, pady=(2, 10))
        ttk.Label(tab, text="Thuật ngữ: mỗi dòng một cặp  Tiếng Anh = Tiếng Việt  (dòng bắt đầu bằng # bị bỏ qua)").pack(anchor="w")
        frame, self.glossary_text = self._scrolled_text(tab, height=8, wrap="none")
        frame.pack(fill="both", expand=True, pady=(2, 0))

    def _field_rows(self, frame, specs, row):
        for name, label, _typ, _lo, _hi, hint in specs:
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
            var = tk.StringVar()
            ttk.Entry(frame, textvariable=var, width=12).grid(row=row, column=1, sticky="w", padx=8)
            self._hint(frame, hint).grid(row=row, column=2, sticky="w")
            self.vars[name] = var
            row += 1
        return row

    def _build_translate_tab(self):
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="Dịch")
        tab.columnconfigure(2, weight=1)

        ttk.Label(tab, text="API key Gemini").grid(row=0, column=0, sticky="w", pady=3)
        self.key_var = tk.StringVar()
        self.key_entry = ttk.Entry(tab, textvariable=self.key_var, width=42, show="•")
        self.key_entry.grid(row=0, column=1, columnspan=2, sticky="w", padx=8)
        self.show_key = tk.BooleanVar(value=False)
        ttk.Checkbutton(tab, text="Hiện key", variable=self.show_key,
                        command=lambda: self.key_entry.configure(show="" if self.show_key.get() else "•")
                        ).grid(row=1, column=1, sticky="w", padx=8)
        link = ttk.Label(tab, text=f"Lấy key tại {API_KEY_URL}", foreground=self.colors["link"], cursor="hand2")
        link.grid(row=1, column=2, sticky="w")
        link.bind("<Button-1>", lambda e: webbrowser.open(API_KEY_URL))

        ttk.Label(tab, text="Model").grid(row=2, column=0, sticky="w", pady=(12, 3))
        self.vars["model"] = tk.StringVar()
        ttk.Combobox(tab, textvariable=self.vars["model"], values=MODELS, width=24
                     ).grid(row=2, column=1, sticky="w", padx=8, pady=(12, 3))
        self._hint(tab, "hydrogen, flash-lite: nhanh; neon, carbon: cần gói trả phí"
                   ).grid(row=2, column=2, sticky="w", pady=(12, 3))

        ttk.Label(tab, text="Mức suy nghĩ").grid(row=3, column=0, sticky="w", pady=3)
        self.vars["thinking_level"] = tk.StringVar()
        ttk.Combobox(tab, textvariable=self.vars["thinking_level"], values=THINKING_LEVELS,
                     state="readonly", width=12).grid(row=3, column=1, sticky="w", padx=8)
        self._hint(tab, "minimal, low: nhanh; medium, high: kỹ hơn nhưng chậm").grid(row=3, column=2, sticky="w")

        self._field_rows(tab, TRANSLATE_FIELDS, 4)
        return tab

    def _build_numeric_tab(self, title, specs):
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text=title)
        self._field_rows(tab, specs, 0)
        return tab

    def _build_display_tab(self):
        tab = ttk.Frame(self.notebook, padding=10)
        self.notebook.add(tab, text="Hiển thị")
        ttk.Label(tab, text="Phông chữ").grid(row=0, column=0, sticky="w", pady=3)
        self.vars["font_family"] = tk.StringVar()
        families = sorted({f for f in tkfont.families(self.win) if not f.startswith("@")})
        ttk.Combobox(tab, textvariable=self.vars["font_family"], values=families, width=24
                     ).grid(row=0, column=1, columnspan=2, sticky="w", padx=8)
        self._field_rows(tab, DISPLAY_FIELDS, 1)

    # ---------- Câu hỏi và thông báo ----------
    # Cửa sổ thường dùng hộp thoại của Windows. Overlay hiện thanh câu hỏi ngay trong bảng: hộp thoại
    # rời có thể bị game che và làm game mất focus. Vì thanh câu hỏi không chặn chờ như hộp thoại,
    # mọi bước tiếp theo được truyền dưới dạng hàm (callback).
    def _ask(self, title, message, choices):
        """choices: [(nhãn, hàm hoặc None)] gồm 2 hoặc 3 lựa chọn; lựa chọn cuối là huỷ."""
        if self.overlay:
            self._show_prompt(message, choices)
            return
        if len(choices) == 3:
            ans = messagebox.askyesnocancel(title, message, parent=self.win)
            idx = 2 if ans is None else (0 if ans else 1)
        else:
            idx = 0 if messagebox.askyesno(title, message, parent=self.win) else 1
        if choices[idx][1]:
            choices[idx][1]()

    def _ask_text(self, title, message, callback):
        if not self.overlay:
            value = simpledialog.askstring(title, message, parent=self.win)
            if value is not None:
                callback(value)
            return
        var = tk.StringVar()
        self._show_prompt(message, [("Lưu", lambda: callback(var.get())), ("Huỷ", None)], var=var)

    def _error(self, title, message):
        if self.overlay:
            self._show_prompt(f"{title}: {message}", [("OK", None)], error=True)
        else:
            messagebox.showerror(title, message, parent=self.win)

    def _show_prompt(self, message, choices, var=None, error=False):
        for w in self.prompt.winfo_children():
            w.destroy()
        color = self.colors["error"] if error else self.colors["fg"]
        ttk.Label(self.prompt, text=message, foreground=color, wraplength=self._px(640),
                  justify="left").pack(anchor="w", pady=(0, 4))
        row = ttk.Frame(self.prompt)
        row.pack(anchor="w")
        if var is not None:
            entry = ttk.Entry(row, textvariable=var, width=30)
            entry.pack(side="left", padx=(0, 6))
            entry.bind("<Return>", lambda e: self._prompt_choice(choices[0][1]))
            entry.focus_set()
        for i, (label, cb) in enumerate(choices):
            ttk.Button(row, text=label, style="Accent.TButton" if i == 0 else "TButton",
                       command=lambda cb=cb: self._prompt_choice(cb)).pack(side="left", padx=(0, 6))
        self._prompt_cancel = choices[-1][1]
        self.prompt.pack(fill="x", before=self.bottom)

    def _prompt_choice(self, callback):
        self.prompt.pack_forget()
        if callback:
            callback()

    def _set_status(self, text, error=False):
        self.status.configure(text=text, foreground=self.colors["error" if error else "status"])

    # ---------- Đọc / ghi form ----------
    def _profile_choices(self):
        paths = sorted(PROFILES_DIR.glob("*.json"))
        if self.profile is not None and not any(_same(p, self.profile) for p in paths):
            paths.append(self.profile)  # profile nằm ngoài thư mục profiles/ (chạy bằng --profile)
        choices = {DEFAULT_LABEL: None}
        for p in paths:
            choices[self._label(p)] = p
        return choices

    def _label(self, path):
        if path is None:
            return DEFAULT_LABEL
        path = Path(path)
        return path.stem if _same(path.parent, PROFILES_DIR) else str(path)

    def _load_profile(self, path):
        try:
            cfg = Config.load(str(path) if path else None)
        except Exception as e:
            self._error("Không đọc được profile", f"{path}\n{e}")
            return False
        self._show(cfg, Path(path) if path else None)
        return True

    def _update_profile_label(self):
        if self.overlay:
            self.title_label.configure(text=f"Cài đặt · {self._label(self.profile)}")
        else:
            self.choices = self._profile_choices()
            self.profile_box.configure(values=list(self.choices))
            self.profile_var.set(self._label(self.profile))

    def _show(self, cfg, profile):
        self.base_cfg = cfg
        self.profile = profile
        self.base_key = current_api_key()
        self._update_profile_label()

        self.context_text.delete("1.0", "end")
        self.context_text.insert("1.0", cfg.game_context)
        self.context_text.edit_reset()
        self.glossary_text.delete("1.0", "end")
        self.glossary_text.insert("1.0", format_glossary(cfg.glossary))
        self.glossary_text.edit_reset()
        self.key_var.set(self.base_key)
        for name in ("model", "thinking_level", "font_family"):
            self.vars[name].set(getattr(cfg, name))
        for name, *_ in NUMERIC_FIELDS:
            self.vars[name].set(format_number(getattr(cfg, name)))
        self._set_status("")

    def _read_form(self):
        """Trả về (cfg, key). Báo ValueError nếu dữ liệu không hợp lệ."""
        cfg = dataclasses.replace(self.base_cfg)  # giữ cache_file của profile đang mở
        cfg.game_context = self.context_text.get("1.0", "end-1c")
        cfg.glossary = parse_glossary(self.glossary_text.get("1.0", "end-1c"))
        for name, label in (("model", "Model"), ("thinking_level", "Mức suy nghĩ"), ("font_family", "Phông chữ")):
            value = self.vars[name].get().strip()
            if not value:
                raise ValueError(f"Chưa chọn '{label}'.")
            setattr(cfg, name, value)
        for name, label, typ, lo, hi, _hint in NUMERIC_FIELDS:
            raw = self.vars[name].get().strip().replace(",", ".")
            try:
                value = typ(raw)
            except ValueError:
                raise ValueError(f"'{label}' phải là số{' nguyên' if typ is int else ''}.") from None
            if not lo <= value <= hi:
                raise ValueError(f"'{label}' phải nằm trong khoảng {lo} đến {hi}.")
            setattr(cfg, name, value)
        return cfg, self.key_var.get().strip()

    def _validated(self):
        try:
            return self._read_form()
        except ValueError as e:
            self._error("Cài đặt chưa hợp lệ", str(e))
            return None

    def _is_dirty(self):
        try:
            cfg, key = self._read_form()
        except ValueError:
            return True
        return cfg != self.base_cfg or key != self.base_key

    def _write_key(self, key):
        if key and key != self.base_key:
            try:
                save_api_key(key)
            except Exception as e:
                self._error("Không lưu được API key", str(e))
                return False
            self.base_key = key
        return True

    def _write_profile(self, cfg, path, merge=True):
        try:
            cfg.save(path, merge=merge)
        except Exception as e:
            self._error("Không lưu được profile", f"{path}\n{e}")
            return False
        return True

    # ---------- Hành động ----------
    # then: hàm gọi tiếp khi lưu xong (VD: đóng cửa sổ, chuyển profile); không gọi nếu lưu thất bại hoặc bị huỷ
    def save(self, then=None):
        form = self._validated()
        if not form:
            return
        cfg, key = form
        if self.profile is None:
            self.save_as(form, then)
            return
        if not (self._write_key(key) and self._write_profile(cfg, self.profile)):
            return
        self.base_cfg = cfg
        if self.overlay:
            self.on_apply(cfg)
        self._set_status(f"Đã lưu {self.profile.name}")
        if then:
            then()

    def save_as(self, form=None, then=None):
        form = form or self._validated()
        if form:
            self._ask_text("Lưu profile mới", "Tên profile mới (VD: ten_game):",
                           lambda name: self._save_as_named(form, name, then))

    def _save_as_named(self, form, name, then):
        name = re.sub(r'[\\/:*?"<>|\s]+', "_", name.strip()).removesuffix(".json")
        if not name:
            self._error("Chưa có tên", "Hãy nhập tên cho profile mới.")
            return
        path = PROFILES_DIR / f"{name}.json"
        if path.exists():
            self._ask("Ghi đè?", f"Profile {path.name} đã có. Ghi đè lên nó?",
                      [("Ghi đè", lambda: self._write_new_profile(form, path, then)), ("Huỷ", None)])
        else:
            self._write_new_profile(form, path, then)

    def _write_new_profile(self, form, path, then):
        cfg, key = form
        if not (self._write_key(key) and self._write_profile(cfg, path, merge=False)):
            return
        if self.overlay:
            # Đang chạy: vẫn dùng bộ nhớ đệm cũ; bộ nhớ đệm riêng của profile mới dùng từ lần chạy sau
            self.base_cfg = cfg
            self.profile = path
            self._update_profile_label()
            self.on_apply(cfg)
        else:
            # Nạp lại từ file để profile mới có bộ nhớ đệm riêng (cache/<tên>.json)
            self._load_profile(path)
        self._set_status(f"Đã lưu {path.name}")
        if then:
            then()

    def apply(self):
        form = self._validated()
        if not form:
            return
        cfg, key = form
        if self._write_key(key):
            self.on_apply(cfg)
            self._set_status("Đã áp dụng (chưa lưu vào profile)" if cfg != self.base_cfg else "Đã áp dụng")

    def start(self):
        form = self._validated()
        if not form:
            return
        cfg, key = form
        if not key:
            self.notebook.select(self.translate_tab)
            self.key_entry.focus_set()
            self._error("Thiếu API key", "Hãy nhập API key Gemini trước khi chạy.")
            return
        if not self._write_key(key):
            return

        def go(save):
            if save and not self._write_profile(cfg, self.profile):
                return
            remember_profile(self.profile)
            self.on_start(cfg, self.profile)

        if self.profile is not None and cfg != self.base_cfg:
            self._ask("Lưu thay đổi?", f"Lưu thay đổi vào profile {self.profile.name}?\n"
                      "Nếu không lưu, thay đổi chỉ dùng cho lần chạy này.",
                      [("Lưu", lambda: go(True)), ("Không lưu", lambda: go(False)), ("Huỷ", None)])
        else:
            go(False)

    def _on_profile_selected(self, _event=None):
        new = self.choices.get(self.profile_var.get())
        if _same(new, self.profile):
            return
        self.profile_var.set(self._label(self.profile))  # giữ lựa chọn cũ cho tới khi nạp xong
        if self._is_dirty():
            self._ask("Thay đổi chưa lưu",
                      f"Lưu thay đổi của {self._label(self.profile)} trước khi chuyển profile?",
                      [("Lưu", lambda: self.save(then=lambda: self._load_profile(new))),
                       ("Không lưu", lambda: self._load_profile(new)), ("Huỷ", None)])
        else:
            self._load_profile(new)

    def close(self):
        if self._is_dirty():
            self._ask("Thay đổi chưa lưu", "Có thay đổi chưa lưu vào profile. Lưu trước khi đóng?",
                      [("Lưu", lambda: self.save(then=self._destroy)),
                       ("Không lưu", self._destroy), ("Huỷ", None)])
        else:
            self._destroy()

    def _destroy(self):
        self.win.destroy()
        if self.on_close:
            self.on_close()


def run_launcher(profile=None):
    """Mở cửa sổ cài đặt khi khởi động. Trả về (cfg, profile) hoặc None nếu người dùng đóng cửa sổ."""
    root = tk.Tk()
    root.withdraw()
    result = {}

    def start(cfg, path):
        result["value"] = (cfg, path)
        root.destroy()

    SettingsWindow(root, profile=profile or last_profile(), mode="launch",
                   on_start=start, on_close=root.destroy)
    root.mainloop()
    return result.get("value")
