"""Disc insert / eject watcher for Vintage Audio CD Player.

Event-driven, not polling: a hidden top-level window on a dedicated
thread receives Windows' own WM_DEVICECHANGE broadcasts
(DBT_DEVICEARRIVAL / DBT_DEVICEREMOVECOMPLETE for volumes). When the
changed volume includes the player's drive letter, the callback
fires. The callback runs on this thread; the plugin marshals it to
the GUI thread with wx.CallAfter.

Developed by Chris Gilland.
"""
import ctypes
import sys
import threading

IS_WINDOWS = sys.platform.startswith("win")

WM_QUIT = 0x0012
WM_DEVICECHANGE = 0x0219
DBT_DEVICEARRIVAL = 0x8000
DBT_DEVICEREMOVECOMPLETE = 0x8004
DBT_DEVTYP_VOLUME = 0x0002

try:
    _WNDPROC = ctypes.WINFUNCTYPE(
        ctypes.c_ssize_t, ctypes.c_void_p, ctypes.c_uint,
        ctypes.c_size_t, ctypes.c_ssize_t)
except Exception:  # not on Windows
    _WNDPROC = None


def letters_from_unitmask(mask):
    """DEV_BROADCAST_VOLUME unitmask -> set of drive letters."""
    letters = set()
    for i in range(26):
        if mask & (1 << i):
            letters.add(chr(ord("A") + i))
    return letters


class _DEV_BROADCAST_HDR(ctypes.Structure):
    _fields_ = [("dbch_size", ctypes.c_ulong),
                ("dbch_devicetype", ctypes.c_ulong),
                ("dbch_reserved", ctypes.c_ulong)]


class _DEV_BROADCAST_VOLUME(ctypes.Structure):
    _fields_ = [("dbcv_size", ctypes.c_ulong),
                ("dbcv_devicetype", ctypes.c_ulong),
                ("dbcv_reserved", ctypes.c_ulong),
                ("dbcv_unitmask", ctypes.c_ulong),
                ("dbcv_flags", ctypes.c_ushort)]


class _WNDCLASS(ctypes.Structure):
    _fields_ = [("style", ctypes.c_uint),
                ("lpfnWndProc", ctypes.c_void_p),
                ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int),
                ("hInstance", ctypes.c_void_p),
                ("hIcon", ctypes.c_void_p),
                ("hCursor", ctypes.c_void_p),
                ("hbrBackground", ctypes.c_void_p),
                ("lpszMenuName", ctypes.c_wchar_p),
                ("lpszClassName", ctypes.c_wchar_p)]


class _MSG(ctypes.Structure):
    _fields_ = [("hwnd", ctypes.c_void_p),
                ("message", ctypes.c_uint),
                ("wParam", ctypes.c_size_t),
                ("lParam", ctypes.c_ssize_t),
                ("time", ctypes.c_ulong),
                ("pt_x", ctypes.c_long),
                ("pt_y", ctypes.c_long)]


class DiscWatcher(threading.Thread):
    """callback(arrived: bool, letters: set of str)."""

    def __init__(self, callback):
        super().__init__(daemon=True, name="VintageCDDiscWatcher")
        self._callback = callback
        self._hwnd = None
        self._wndproc = None  # keep the callback object alive

    def stop(self):
        try:
            if self._hwnd:
                ctypes.windll.user32.PostMessageW(
                    self._hwnd, WM_QUIT, 0, 0)
        except Exception:
            pass

    # -- thread body -------------------------------------------------
    def run(self):
        if not IS_WINDOWS or _WNDPROC is None:
            return
        try:
            self._run_loop()
        except Exception:
            pass

    def _run_loop(self):
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._wndproc = _WNDPROC(self._on_message)
        hinst = kernel32.GetModuleHandleW(None)
        wc = _WNDCLASS()
        wc.lpfnWndProc = ctypes.cast(self._wndproc, ctypes.c_void_p)
        wc.hInstance = hinst
        wc.lpszClassName = "VintageCDDiscWatcherWindow"
        user32.RegisterClassW(ctypes.byref(wc))
        # A top-level window that is never shown still receives
        # device-change broadcasts.
        self._hwnd = user32.CreateWindowExW(
            0, wc.lpszClassName, "VintageCDDiscWatcher", 0,
            0, 0, 0, 0, None, None, hinst, None)
        if not self._hwnd:
            return
        msg = _MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        user32.DestroyWindow(self._hwnd)
        self._hwnd = None

    def _on_message(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_DEVICECHANGE and wparam in (
                    DBT_DEVICEARRIVAL, DBT_DEVICEREMOVECOMPLETE) and lparam:
                hdr = ctypes.cast(lparam, ctypes.POINTER(
                    _DEV_BROADCAST_HDR)).contents
                if hdr.dbch_devicetype == DBT_DEVTYP_VOLUME:
                    vol = ctypes.cast(lparam, ctypes.POINTER(
                        _DEV_BROADCAST_VOLUME)).contents
                    letters = letters_from_unitmask(vol.dbcv_unitmask)
                    if letters:
                        self._callback(
                            wparam == DBT_DEVICEARRIVAL, letters)
        except Exception:
            pass
        try:
            return ctypes.windll.user32.DefWindowProcW(
                hwnd, msg, wparam, lparam)
        except Exception:
            return 0
