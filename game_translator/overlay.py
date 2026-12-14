"""Giao diện tkinter: khung dịch nổi và màn hình chọn vùng.
Mọi hàm ở đây CHỈ được gọi từ luồng chính."""
import tkinter as tk

BG = "#111111"


class Overlay:
    """Khung dịch nổi trên game. Kéo chuột trái để di chuyển, chuột phải để mở menu.
    menu_items: danh sách (nhãn, hàm) cho menu chuột phải; None là đường kẻ ngăn cách."""

    def __init__(self, root, cfg, menu_items):
        self.cfg = cfg
        self.menu = tk.Menu(root, tearoff=False)
        for item in menu_items:
            if item is None:
                self.menu.add_separator()
            else:
                self.menu.add_command(label=item[0], command=item[1])
        win = tk.Toplevel(root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-alpha", cfg.overlay_alpha)
        win.configure(bg=BG)
        self.label = tk.Label(win, text="", fg="white", bg=BG,
                              font=(cfg.font_family, cfg.font_size), wraplength=600,
                              justify="left", padx=12, pady=6)
        self.label.pack(anchor="w")
        self.status = tk.Label(win, text="", fg="#888888", bg=BG,
                               font=(cfg.font_family, 9), padx=12)
        self.status.pack(anchor="w")
        for w in (self.label, self.status, win):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._drag)
            w.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        win.geometry("+50+50")
        self.win = win
        self._dx = self._dy = 0

    def _start_drag(self, e):
        self._dx = e.x_root - self.win.winfo_x()
        self._dy = e.y_root - self.win.winfo_y()

    def _drag(self, e):
        self.win.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def apply_style(self):
        """Áp dụng lại phông chữ và độ đậm sau khi đổi cài đặt."""
        self.win.attributes("-alpha", self.cfg.overlay_alpha)
        self.label.config(font=(self.cfg.font_family, self.cfg.font_size))
        self.status.config(font=(self.cfg.font_family, 9))

    def set_text(self, text):
        self.label.config(text=text)

    def set_status(self, text):
        self.status.config(text=text)

    def place_below(self, region):
        self.label.config(wraplength=max(300, region["width"]))
        # Khung dịch đặt NGOÀI vùng chọn để OCR không đọc nhầm bản dịch
        self.win.geometry(f"+{region['left']}+{region['top'] + region['height'] + 8}")


def select_region(root, on_selected):
    """Mở màn hình mờ toàn màn hình để kéo chọn vùng. Esc để huỷ."""
    sel = tk.Toplevel(root)
    sel.attributes("-fullscreen", True)
    sel.attributes("-alpha", 0.3)
    sel.attributes("-topmost", True)
    cv = tk.Canvas(sel, cursor="cross", bg="black", highlightthickness=0)
    cv.pack(fill="both", expand=True)
    st = {}

    def down(e):
        # Canvas vẽ theo toạ độ e.x/e.y, vùng chọn lưu theo toạ độ màn hình e.x_root/e.y_root
        st.update(x=e.x_root, y=e.y_root, cx=e.x, cy=e.y)
        st["rect"] = cv.create_rectangle(e.x, e.y, e.x, e.y, outline="red", width=3)

    def move(e):
        if "rect" in st:
            cv.coords(st["rect"], st["cx"], st["cy"], e.x, e.y)

    def up(e):
        if "x" not in st:
            return
        x1, x2 = sorted((st["x"], e.x_root))
        y1, y2 = sorted((st["y"], e.y_root))
        sel.destroy()
        if x2 - x1 > 10 and y2 - y1 > 10:
            on_selected({"left": x1, "top": y1, "width": x2 - x1, "height": y2 - y1})

    cv.bind("<ButtonPress-1>", down)
    cv.bind("<B1-Motion>", move)
    cv.bind("<ButtonRelease-1>", up)
    sel.bind("<Escape>", lambda e: sel.destroy())
    sel.focus_force()
