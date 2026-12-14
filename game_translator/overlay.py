"""Giao diện tkinter: khung dịch nổi và màn hình chọn vùng.
Mọi hàm ở đây CHỈ được gọi từ luồng chính."""
import ctypes
import tkinter as tk
from ctypes import wintypes

BG = "#111111"
GAP = 8  # khoảng cách giữa khung dịch và vùng chọn (điểm ảnh)


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


def work_area(left, top, right, bottom):
    """Vùng làm việc (trừ thanh taskbar) của màn hình chứa hình chữ nhật đã cho,
    đúng cả khi có nhiều màn hình. Trả về (trái, trên, phải, dưới) hoặc None nếu không lấy được."""
    try:
        user32 = ctypes.windll.user32
        user32.MonitorFromRect.restype = wintypes.HMONITOR
        user32.MonitorFromRect.argtypes = [ctypes.POINTER(wintypes.RECT), wintypes.DWORD]
        user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MonitorInfo)]
        rect = wintypes.RECT(left, top, right, bottom)
        monitor = user32.MonitorFromRect(ctypes.byref(rect), 2)  # 2 = MONITOR_DEFAULTTONEAREST
        info = _MonitorInfo(cbSize=ctypes.sizeof(_MonitorInfo))
        if not user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return None
        w = info.rcWork
        return w.left, w.top, w.right, w.bottom
    except Exception:
        return None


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
        self.region = None   # vùng hội thoại đang theo dõi
        self.side = None     # khung dịch nằm "below" (dưới) hay "above" (trên) vùng chọn; None = tự do

    def _start_drag(self, e):
        self._dx = e.x_root - self.win.winfo_x()
        self._dy = e.y_root - self.win.winfo_y()

    def _drag(self, e):
        self.side = None  # người dùng tự đặt vị trí: từ giờ chỉ giữ khung trong màn hình
        self.win.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def apply_style(self):
        """Áp dụng lại phông chữ và độ đậm sau khi đổi cài đặt."""
        self.win.attributes("-alpha", self.cfg.overlay_alpha)
        self.label.config(font=(self.cfg.font_family, self.cfg.font_size))
        self.status.config(font=(self.cfg.font_family, 9))
        self._reposition()

    def set_text(self, text):
        self.label.config(text=text)
        self._reposition()

    def set_status(self, text):
        self.status.config(text=text)
        self._reposition()

    def place_near(self, region):
        """Đặt khung dịch NGOÀI vùng chọn (để OCR không đọc nhầm bản dịch): bên dưới nếu còn
        chỗ, nếu không thì bên trên. Khung thoại thường nằm sát đáy màn hình nên hay rơi vào
        trường hợp đặt bên trên; khi đó bản dịch dài ra sẽ mở rộng lên trên.
        Trả về False nếu vùng chọn gần kín màn hình, không còn chỗ bên ngoài."""
        self.region = dict(region)
        r_left, r_top = region["left"], region["top"]
        r_right, r_bottom = r_left + region["width"], r_top + region["height"]
        area = work_area(r_left, r_top, r_right, r_bottom)
        if area:
            a_left, a_top, a_right, a_bottom = area
            width = min(max(300, region["width"]), a_right - a_left - 2 * GAP)
            space_below = a_bottom - (r_bottom + GAP)
            space_above = (r_top - GAP) - a_top
            self.side = "below" if space_below >= 250 or space_below >= space_above else "above"
            fits = max(space_below, space_above) >= 80
        else:
            width = max(300, region["width"])
            self.side, fits = "below", True
        self.label.config(wraplength=max(200, width - 24))  # trừ padx hai bên
        self._reposition()
        return fits  # False: vùng chọn gần kín màn hình, khung dịch buộc phải đè lên vùng chọn

    def _reposition(self):
        """Đặt lại vị trí theo kích thước hiện tại của khung dịch và giữ khung trong màn hình."""
        win = self.win
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        if self.side and self.region:
            r = self.region
            x = r["left"]
            if self.side == "below":
                y = r["top"] + r["height"] + GAP
            else:
                y = r["top"] - GAP - h
        else:
            x, y = win.winfo_x(), win.winfo_y()
        area = work_area(x, y, x + w, y + h)
        if area:
            a_left, a_top, a_right, a_bottom = area
            x = max(a_left, min(x, a_right - w))
            y = max(a_top, min(y, a_bottom - h))
        if (x, y) != (win.winfo_x(), win.winfo_y()):
            win.geometry(f"+{x}+{y}")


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
