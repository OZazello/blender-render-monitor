"""Native Blender window with optional Win32 placement."""
import json
from pathlib import Path
import sys
import bpy
from . import preferences

window = area = handle = None
pinned = False
previous = None
user = None
SCREEN_MARKER = "render_monitor_window"
if sys.platform == "win32":
    import ctypes as c
    from ctypes import wintypes as w
    user = c.windll.user32
    user.GetActiveWindow.restype = w.HWND
    user.SetWindowPos.argtypes = [w.HWND, w.HWND, c.c_int, c.c_int, c.c_int, c.c_int, w.UINT]
    user.MonitorFromRect.argtypes = [c.POINTER(w.RECT), w.DWORD]
    user.MonitorFromRect.restype = w.HANDLE
    class MonitorInfo(c.Structure):
        _fields_ = [("size", w.DWORD), ("monitor", w.RECT),
                    ("work", w.RECT), ("flags", w.DWORD)]

    user.GetMonitorInfoW.argtypes = [w.HANDLE, c.POINTER(MonitorInfo)]



def config():
    return Path(bpy.utils.user_resource("CONFIG", create=True)) / "render_monitor.json"


def exists():
    return window is not None and any(win == window for win in bpy.context.window_manager.windows)


def topmost(value):
    global pinned
    if handle and user.SetWindowPos(handle, -1 if value else -2, 0, 0, 0, 0, 19):
        pinned = bool(user.GetWindowLongW(handle, -20) & 8)
        return pinned == value
    return False


# Compact mode only changes the monitor's own top-level window.
# Remove caption and sizing frame together to avoid the native minimum height.
expanded = None
GWL_STYLE = -16
FRAME = 0x00C00000 | 0x00040000
FRAME_CHANGED = 0x0020 | 0x0010 | 0x0004


def compact_frame(enabled):
    """Ask the desktop compositor for a native shadow and Windows 11 corners."""
    if not handle:
        return
    dwm = c.windll.dwmapi
    corners = c.c_int(2 if enabled else 0)  # DWMWCP_ROUND / DEFAULT
    margins = (c.c_int * 4)(*([int(enabled)] * 4))
    if sys.getwindowsversion().build >= 22000:
        dwm.DwmSetWindowAttribute(handle, 33, c.byref(corners), c.sizeof(corners))
    dwm.DwmExtendFrameIntoClientArea(handle, c.byref(margins))


def start_compact():
    # Wait until Blender has computed the header height in the target DPI.
    if exists() and handle and not expanded:
        toggle_compact()



def toggle_compact():
    global expanded
    if not exists() or not handle:
        raise RuntimeError("Monitor window unavailable")
    if expanded is None:
        if user.IsZoomed(handle) or user.IsIconic(handle):
            raise RuntimeError("Restore the window first")
        remember()
        rect = w.RECT()
        style = user.GetWindowLongW(handle, GWL_STYLE)
        if not style or not user.GetWindowRect(handle, c.byref(rect)):
            raise RuntimeError("Cannot read monitor placement")
        header = next(r for r in area.regions if r.type == "HEADER")
        width = max(window.width, round(685 * bpy.context.preferences.system.ui_scale))
        # A narrow monitor near a screen edge can grow when collapsed.
        # Keep the expand button inside the same display's work area.
        left, top = rect.left, rect.top
        height = header.height + 3
        info = MonitorInfo()
        info.size = c.sizeof(info)
        monitor = user.MonitorFromRect(c.byref(rect), 2)
        if user.GetMonitorInfoW(monitor, c.byref(info)):
            work = info.work
            width = min(width, work.right-work.left)
            left = max(work.left, min(left, work.right-width))
            top = max(work.top, min(top, work.bottom-height))
        expanded = (style, rect)
        user.SetWindowLongW(handle, GWL_STYLE, style & ~FRAME)
        if not user.SetWindowPos(handle, 0, left, top, width, height, FRAME_CHANGED):
            toggle_compact()
            raise RuntimeError("Could not collapse monitor")
    else:
        style, rect = expanded
        compact_frame(False)
        user.SetWindowLongW(handle, GWL_STYLE, style)
        if not user.SetWindowPos(handle, 0, rect.left, rect.top,
                                 rect.right-rect.left, rect.bottom-rect.top, FRAME_CHANGED):
            raise RuntimeError("Could not restore monitor")
        expanded = None
    if expanded:
        compact_frame(True)
    area.tag_redraw()



def remember():
    global previous
    if not handle or user.IsIconic(handle) or user.IsZoomed(handle):
        return
    r = w.RECT()
    if user.GetWindowRect(handle, c.byref(r)):
        if expanded:
            r = expanded[1]
        data = [r.left, r.top, r.right-r.left, r.bottom-r.top, pinned]
        if data != previous:
            previous = data
            try:
                config().write_text(json.dumps(data))
            except OSError as exc:
                print("Render Monitor placement:", exc)


def restore():
    x, y, width, height, pin = 100, 100, 690, 555, False
    try:
        values = json.loads(config().read_text())
        if (isinstance(values, list) and len(values)==5 and
                all(type(v) is int and abs(v)<100000 for v in values[:4])):
            x, y, width, height, pin = values
    except (OSError, ValueError):
        pass
    if not user.MonitorFromRect(c.byref(w.RECT(x,y,x+60,y+30)), 0):
        x, y = 100, 100
    # Move first, letting WM_DPICHANGED apply before requesting pixel size.
    user.SetWindowPos(handle, 0, x, y, 0, 0, 21)
    user.SetWindowPos(handle, 0, x, y, max(width,460), max(height,390), 20)
    topmost(bool(pin))


def ensure_bottom():
    """Blender may reapply the preferred alignment after the window opens."""
    if area is None or area not in list(window.screen.areas) or area.type != "INFO":
        return
    header = next((r for r in area.regions if r.type == "HEADER"), None)
    if header and header.alignment == "TOP":
        with bpy.context.temp_override(window=window, area=area, region=header):
            bpy.ops.screen.region_flip()



def show(*, render_start=False):
    global area, window, handle, pinned, previous
    if exists() and area in list(window.screen.areas) and area.type == "INFO":
        if handle:
            if user.IsIconic(handle):
                user.ShowWindow(handle, 9)
            user.BringWindowToTop(handle)
        return
    release()
    before = list(bpy.context.window_manager.windows)
    old = user.GetActiveWindow() if user else None
    # window_new can raise the main window and rename Blender Render.
    render_view = None
    if render_start and old:
        title = c.create_unicode_buffer(256)
        user.GetWindowTextW(w.HWND(old), title, len(title))
        if title.value == "Blender Render":
            render_view = w.HWND(old)
    if "FINISHED" not in bpy.ops.wm.window_new():
        raise RuntimeError("Blender refused window_new")
    window = next(win for win in bpy.context.window_manager.windows if win not in before)
    area = max(window.screen.areas, key=lambda a: a.width*a.height)
    area.type = "INFO"
    window.screen[SCREEN_MARKER] = True
    with bpy.context.temp_override(window=window, area=area):
        area.spaces.active.show_region_header = True
    ensure_bottom()
    prefs = preferences.current()
    if prefs:
        from . import dashboard
        dashboard.sound = prefs.sound
    if user:
        active = user.GetActiveWindow()
        if active and active != old:
            handle = w.HWND(active)
            restore()
            if prefs:
                topmost(prefs.pin)
                if prefs.mode == "COMPACT" and not bpy.app.timers.is_registered(start_compact):
                    bpy.app.timers.register(start_compact, first_interval=.18)
            if render_view:
                # HWND_TOP keeps Render View non-topmost below a pinned monitor.
                no_activate_move_size = 0x10 | 0x02 | 0x01
                user.SetWindowPos(render_view, 0 if pinned else handle,
                                  0, 0, 0, 0, no_activate_move_size)


def release():
    global window, area, handle, pinned, previous, expanded
    if bpy.app.timers.is_registered(start_compact):
        bpy.app.timers.unregister(start_compact)
    if exists() and handle:
        remember()
        if expanded:
            toggle_compact()
        topmost(False)
    expanded = None
    window = area = handle = previous = None
    pinned = False


def close():
    """Close only the window owned by this running monitor."""
    target = window if exists() else None
    release()
    if target and len(bpy.context.window_manager.windows) > 1:
        with bpy.context.temp_override(window=target):
            bpy.ops.wm.window_close()


def close_saved():
    """Discard marked monitor windows restored from a blend's saved UI."""
    for candidate in list(bpy.context.window_manager.windows):
        screen = candidate.screen
        if (candidate != window and screen.get(SCREEN_MARKER) and len(screen.areas) == 1
                and screen.areas[0].type == "INFO"
                and len(bpy.context.window_manager.windows) > 1):
            with bpy.context.temp_override(window=candidate):
                bpy.ops.wm.window_close()


@bpy.app.handlers.persistent
def after_load(*_):
    if not bpy.app.timers.is_registered(close_saved):
        bpy.app.timers.register(close_saved, first_interval=.1)

def origin():
    rect = w.RECT()
    user.GetWindowRect(handle, c.byref(rect))
    return rect.left, rect.top


def move(x, y):
    """Move the strip and keep the expanded window anchored to its new location."""
    if not expanded or not handle:
        return
    if user.SetWindowPos(handle, 0, x, y, 0, 0, 21):
        rect = expanded[1]
        width, height = rect.right-rect.left, rect.bottom-rect.top
        info = MonitorInfo()
        info.size = c.sizeof(info)
        current = w.RECT()
        user.GetWindowRect(handle, c.byref(current))
        monitor = user.MonitorFromRect(c.byref(current), 2)
        if user.GetMonitorInfoW(monitor, c.byref(info)):
            work = info.work
            x = max(work.left, min(x, work.right-width))
            y = max(work.top, min(y, work.bottom-height))
        rect.left, rect.top, rect.right, rect.bottom = x, y, x+width, y+height
