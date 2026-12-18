import ctypes
from ctypes import wintypes
import sys


def bounded_geometry(rect, work, minimum=(690, 350)):
    x, y, width, height = rect
    left, top, right, bottom = work
    available_w, available_h = max(1, right - left), max(1, bottom - top)
    width = max(min(minimum[0], available_w), min(int(width), available_w))
    height = max(min(minimum[1], available_h), min(int(height), available_h))
    x = max(left, min(int(x), right - width))
    y = max(top, min(int(y), bottom - height))
    return x, y, width, height


def workarea_geometry(work):
    left, top, right, bottom = work
    return left, top, max(1, right - left), max(1, bottom - top)


def resize_geometry(rect, dx, dy, work, minimum=(690, 350)):
    left, top, right, bottom = work
    x, y, width, height = rect
    available_w, available_h = max(1, right - left), max(1, bottom - top)
    x = max(left, min(x, right - min(minimum[0], available_w)))
    y = max(top, min(y, bottom - min(minimum[1], available_h)))
    width = max(min(minimum[0], right - x), min(width + dx, right - x))
    height = max(min(minimum[1], bottom - y), min(height + dy, bottom - y))
    return x, y, width, height


def valid_geometry(value):
    return isinstance(value, (list, tuple)) and len(value) == 4 and all(type(x) is int for x in value) and 100 <= value[2] <= 16384 and 100 <= value[3] <= 16384 and all(abs(x) <= 65536 for x in value[:2])


def enable_dpi():
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("XYTSOURCE.IPurr")
    except (AttributeError, OSError):
        pass
    try:
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        ctypes.windll.user32.SetProcessDPIAware()


class MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


class WindowsFrame:
    def __init__(self, root, icon):
        self.root = root
        self.handle = None
        self.icons = []
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        u = self.user
        u.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        u.GetAncestor.restype = wintypes.HWND
        u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.GetWindowLongW.restype = ctypes.c_long
        u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]
        u.SetWindowLongW.restype = ctypes.c_long
        u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        u.SetWindowPos.restype = wintypes.BOOL
        u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        u.ShowWindow.restype = wintypes.BOOL
        u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        u.GetWindowRect.restype = wintypes.BOOL
        u.MonitorFromRect.argtypes = [ctypes.POINTER(wintypes.RECT), wintypes.DWORD]
        u.MonitorFromRect.restype = wintypes.HANDLE
        u.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MonitorInfo)]
        u.GetMonitorInfoW.restype = wintypes.BOOL
        u.IsIconic.argtypes = [wintypes.HWND]
        u.IsIconic.restype = wintypes.BOOL
        u.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        u.LoadImageW.restype = wintypes.HANDLE
        u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.SendMessageW.restype = ctypes.c_ssize_t
        u.DestroyIcon.argtypes = [wintypes.HANDLE]
        u.DestroyIcon.restype = wintypes.BOOL
        self.handle = u.GetAncestor(root.winfo_id(), 2)
        if not self.handle:
            raise OSError("No window handle")
        style = u.GetWindowLongW(self.handle, -16) & 0xFFFFFFFF
        exstyle = u.GetWindowLongW(self.handle, -20) & 0xFFFFFFFF
        style = style & ~(0x00C00000 | 0x00010000 | 0x00040000)
        style |= 0x80000000 | 0x00080000 | 0x00020000
        exstyle = (exstyle | 0x00040000) & ~0x00000080
        u.SetWindowLongW(self.handle, -16, ctypes.c_long(style).value)
        u.SetWindowLongW(self.handle, -20, ctypes.c_long(exstyle).value)
        if not u.SetWindowPos(self.handle, None, 0, 0, 0, 0, 0x0037):
            raise OSError("Window style update failed")
        if u.GetWindowLongW(self.handle, -16) & (0x00C00000 | 0x00010000):
            raise OSError("Native caption or maximize remains")
        self.icons = [u.LoadImageW(None, str(icon), 1, n, n, 0x0010) for n in (16, 32)]
        for index, handle in enumerate(self.icons):
            if handle:
                u.SendMessageW(self.handle, 0x0080, index, handle)
        u.ShowWindow(self.handle, 0)
        u.ShowWindow(self.handle, 5)

    def rect(self):
        rect = wintypes.RECT()
        if not self.user.GetWindowRect(self.handle, ctypes.byref(rect)):
            raise OSError("Window rect unavailable")
        return rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top

    def workarea(self, rect=None):
        x, y, w, h = rect or self.rect()
        native = wintypes.RECT(x, y, x + w, y + h)
        handle = self.user.MonitorFromRect(ctypes.byref(native), 2)
        info = MonitorInfo()
        info.cbSize = ctypes.sizeof(info)
        if handle and self.user.GetMonitorInfoW(handle, ctypes.byref(info)):
            r = info.rcWork
            return r.left, r.top, r.right, r.bottom
        return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def position(self, rect):
        x, y, width, height = rect
        return bool(self.user.SetWindowPos(self.handle, None, x, y, width, height, 0x0014))

    def move(self, x, y):
        self.user.SetWindowPos(self.handle, None, x, y, 0, 0, 0x0015)

    def minimize(self):
        self.user.ShowWindow(self.handle, 6)

    def minimized(self):
        return bool(self.user.IsIconic(self.handle))

    def dpi(self):
        try:
            method = self.user.GetDpiForWindow
            method.argtypes = [wintypes.HWND]
            method.restype = wintypes.UINT
            return method(self.handle) or 96
        except AttributeError:
            return 96

    def recover_if_offscreen(self, minimum):
        if self.minimized():
            return
        rect = self.rect()
        work = self.workarea(rect)
        x, y, w, h = rect
        left, top, right, bottom = work
        if x >= right - 32 or x + w <= left + 32 or y < top - 8 or y >= bottom - 32:
            self.position(bounded_geometry(rect, work, minimum))

    def close(self):
        for icon in self.icons:
            if icon:
                self.user.DestroyIcon(icon)
        self.icons = []


SIGNATURE = "BY XYTSOURCE"
