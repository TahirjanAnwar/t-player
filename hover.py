"""ET Player hover preview for File Explorer.

Rest the mouse on a video in a File Explorer window and a small window plays 8 seconds of it without sound, like
on YouTube. In the big icon views it sits right on the thumbnail; in lists and details it pops up beside the mouse.
The window lets clicks through, so double-clicking the video still opens it.

It runs in the background (T-Player.exe --hover, started with Windows) with a tray icon to turn it off.
Finding the file under the mouse uses UI Automation (the name and box of the item) and the Shell windows
(the folder shown), through comtypes, in a background thread so a busy Explorer never freezes the preview.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import queue
import subprocess
import sys
import threading
import time

from PySide6.QtCore import QMetaObject, QObject, QPoint, QRect, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtQuick import QQuickView
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

DEBUG = bool(os.environ.get("TPLAYER_HOVER_DEBUG"))   # log every step to t-player.log
HOVER_DELAY = 0.5           # seconds the mouse rests on a video before its preview starts
POPUP_SIZE = (400, 225)     # the preview's size when it can't sit on a big thumbnail
OVERLAY_MIN = 200           # items at least this wide (extra large icons) get the preview on their thumbnail
LIST_ITEM = 50007           # UI Automation control type of a file in File Explorer's view

user32 = ctypes.windll.user32
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.WindowFromPoint.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, ctypes.c_uint]
user32.GetAncestor.restype = wt.HWND
user32.GetClassNameW.argtypes = [wt.HWND, ctypes.c_wchar_p, ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short


def cursor_pos() -> tuple[int, int]:
    point = wt.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    return point.x, point.y


def buttons_down() -> bool:
    return any(user32.GetAsyncKeyState(button) & 0x8000 for button in (0x01, 0x02, 0x04))


def explorer_window_at(x: int, y: int) -> int:
    """The File Explorer window under the mouse, or 0."""
    hwnd = user32.WindowFromPoint(wt.POINT(x, y))
    if not hwnd:
        return 0
    root = user32.GetAncestor(hwnd, 2)   # GA_ROOT
    name = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(root, name, 64)
    return int(root) if name.value == "CabinetWClass" else 0


SIIGBF_THUMBNAILONLY = 0x08
SIIGBF_INCACHEONLY = 0x10


def make_thumbnailer():
    """thumbnail(path, flags) -> True when Windows has (or now made) a 256 px thumbnail for the file."""
    import comtypes
    from comtypes import COMMETHOD, GUID, HRESULT, IUnknown

    class SIZE(ctypes.Structure):
        _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]

    class IShellItemImageFactory(IUnknown):
        _iid_ = GUID("{BCC18B79-BA16-442F-80C4-8A59C30C463B}")
        _methods_ = [COMMETHOD([], HRESULT, "GetImage", (["in"], SIZE, "size"), (["in"], ctypes.c_int, "flags"),
                               (["out"], ctypes.POINTER(wt.HBITMAP), "bitmap"))]

    shell32, gdi32 = ctypes.windll.shell32, ctypes.windll.gdi32
    create = shell32.SHCreateItemFromParsingName
    create.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.POINTER(GUID),
                       ctypes.POINTER(ctypes.POINTER(IShellItemImageFactory))]
    create.restype = HRESULT
    gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]

    def thumbnail(path: str, flags: int) -> bool:
        factory = ctypes.POINTER(IShellItemImageFactory)()
        try:
            create(path, None, ctypes.byref(IShellItemImageFactory._iid_), ctypes.byref(factory))
            bitmap = factory.GetImage(SIZE(256, 256), flags)
        except (OSError, comtypes.COMError):
            return False
        gdi32.DeleteObject(bitmap)
        return True

    return thumbnail


class Finder(threading.Thread):
    """Answers "which video is at this point of this Explorer window?" away from the window's thread."""

    def __init__(self, video_exts, deliver, log):
        super().__init__(name="hover-finder", daemon=True)
        self.jobs: queue.Queue = queue.Queue()
        self.video_exts = video_exts
        self.deliver = deliver
        self.log = log
        self.listings: dict[str, tuple[float, list[str]]] = {}
        # thumbnail repair: videos in open folders that Windows has no thumbnail for
        self.repair_queue: list[str] = []
        self.checked: set[str] = set()
        self.folders_seen: dict[str, float] = {}
        self.next_folder_scan = 0.0

    def run(self):
        try:
            sys.coinit_flags = 0              # comtypes sets up COM when imported: multithreaded in this thread
            import comtypes
            import comtypes.client
            try:
                comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
            except OSError:
                pass                          # already set up for this thread
            comtypes.client.GetModule("UIAutomationCore.dll")
            from comtypes.gen.UIAutomationClient import CUIAutomation, IUIAutomation, tagPOINT
            uia = comtypes.client.CreateObject(CUIAutomation, interface=IUIAutomation)
            walker = uia.ControlViewWalker
            shell = comtypes.client.CreateObject("Shell.Application", dynamic=True)
        except Exception as error:  # noqa: BLE001
            self.log(f"hover: can't reach File Explorer: {error!r}")
            return
        try:
            thumbnail = make_thumbnailer()
        except Exception as error:  # noqa: BLE001
            self.log(f"hover: thumbnail repair unavailable: {error!r}")
            thumbnail = None
        while True:
            try:
                job = self.jobs.get(timeout=1.0)
            except queue.Empty:           # nobody is hovering: repair a missing thumbnail, if there is one
                if thumbnail:
                    try:
                        self.repair_step(shell, thumbnail)
                    except Exception as error:  # noqa: BLE001
                        self.log(f"hover: thumbnail repair failed: {error!r}")
                continue
            if job is None:
                return
            ticket, x, y, window = job
            started = time.monotonic()
            try:
                found = self.find(uia, walker, shell, tagPOINT(x, y), window)
            except Exception as error:  # noqa: BLE001 - Explorer can refuse or change at any moment
                self.log(f"hover: lookup failed: {error!r}")
                found = None
            if DEBUG:
                self.log(f"hover: lookup #{ticket} at {x},{y} -> {found} ({(time.monotonic() - started) * 1000:.0f} ms)")
            self.deliver(ticket, found)

    def find(self, uia, walker, shell, point, window):
        element = uia.ElementFromPoint(point)
        for _ in range(6):                      # from the picture or the name up to the file's item
            if not element:
                return None
            if element.CurrentControlType == LIST_ITEM:
                break
            element = walker.GetParentElement(element)
        else:
            return None
        name, box = element.CurrentName, element.CurrentBoundingRectangle
        path = self.resolve(shell, window, name) if name else None
        return {"path": path, "rect": (box.left, box.top, box.right, box.bottom)} if path else None

    def resolve(self, shell, window, name):
        view = None
        windows = shell.Windows()
        for i in range(windows.Count):
            candidate = windows.Item(i)
            try:
                if candidate is not None and int(candidate.HWND) == window:
                    view = candidate
                    break
            except Exception:  # noqa: BLE001
                continue
        if view is None:
            return None
        folder = view.Document.Folder
        where = str(folder.Self.Path)
        if os.path.isdir(where):
            names = self.listing(where)
            key = name.lower()      # with "hide extensions" on, Explorer shows the name without its extension
            hits = [n for n in names if n.lower() == key] or [n for n in names if os.path.splitext(n)[0].lower() == key]
            hits = [n for n in hits if os.path.splitext(n)[1].lower() in self.video_exts]
            return os.path.join(where, hits[0]) if hits else None
        items = folder.Items()      # Quick access, libraries and search results have no single folder
        for i in range(min(items.Count, 2000)):
            item = items.Item(i)
            if item is not None and item.Name == name:
                path = str(item.Path)
                if os.path.splitext(path)[1].lower() in self.video_exts and os.path.isfile(path):
                    return path
        return None

    def repair_step(self, shell, thumbnail):
        """Windows can remember "no thumbnail" for a video (for example from before ET Player made thumbnails)
        and then never asks again, so the file keeps showing the app's icon until F5. Here: one video at a time
        from the folders open in File Explorer; a video without a saved thumbnail gets one made, and Explorer
        is told to redraw just that file."""
        now = time.monotonic()
        if now >= self.next_folder_scan:
            self.next_folder_scan = now + 3
            windows = shell.Windows()
            for i in range(windows.Count):
                try:
                    where = str(windows.Item(i).Document.Folder.Self.Path)
                except Exception:  # noqa: BLE001 - a window that is closing, or not a folder
                    continue
                if os.path.isdir(where) and now - self.folders_seen.get(where, -1e9) > 120:
                    self.folders_seen[where] = now
                    videos = [os.path.join(where, n) for n in sorted(self.listing(where))
                              if os.path.splitext(n)[1].lower() in self.video_exts][:400]
                    self.repair_queue.extend(v for v in videos if v not in self.checked)
        while self.repair_queue:
            path = self.repair_queue.pop(0)
            if path in self.checked or not os.path.isfile(path):
                continue
            self.checked.add(path)
            if thumbnail(path, SIIGBF_THUMBNAILONLY | SIIGBF_INCACHEONLY):
                continue                  # Windows has it already: look at the next one
            started = time.monotonic()
            made = thumbnail(path, SIIGBF_THUMBNAILONLY)
            if made:
                ctypes.windll.shell32.SHChangeNotify(0x00002000, 0x0005, ctypes.c_wchar_p(path), None)  # UPDATEITEM
            if DEBUG:
                self.log(f"hover: repaired thumbnail of {path}: {made} ({(time.monotonic() - started) * 1000:.0f} ms)")
            return                        # one made thumbnail per step keeps hover lookups quick

    def listing(self, folder: str) -> list[str]:
        now = time.monotonic()
        cached = self.listings.get(folder)
        if cached and now - cached[0] < 3:
            return cached[1]
        try:
            names = os.listdir(folder)
        except OSError:
            names = []
        if len(self.listings) > 50:
            self.listings.clear()
        self.listings[folder] = (now, names)
        return names


class HoverPreview(QObject):
    found = Signal(int, object)   # the finder's answer, handed to this (the window's) thread

    def __init__(self, tp):
        super().__init__()
        self.tp = tp
        self.view = QQuickView()
        self.view.setFlags(Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint
                           | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
                           | Qt.WindowType.WindowTransparentForInput)
        self.view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        self.view.setColor(Qt.GlobalColor.black)
        self.view.setSource(QUrl.fromLocalFile(str(tp.APP_DIR / "qml" / "HoverPreview.qml")))
        self.box = self.view.rootObject()
        self.box.ready.connect(self.reveal)
        self.found.connect(self.on_found, Qt.ConnectionType.QueuedConnection)
        self.finder = Finder(tp.VIDEO_EXTS, lambda ticket, found: self.found.emit(ticket, found), tp.log)
        self.finder.start()
        self.ticket = 0
        self.asked_at = None
        self.last = (None, None)
        self.still_since = time.monotonic()
        self.asked = False
        self.current = None           # {"path", "rect"} while a preview loads or plays
        self.timer = QTimer(self)
        self.timer.setInterval(80)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def tick(self):
        x, y = cursor_pos()
        now = time.monotonic()
        if (x, y) != self.last:
            self.last, self.still_since, self.asked = (x, y), now, False
            if self.current and not self.over_current(x, y):
                self.close()
            return
        if self.current:
            if buttons_down() or not self.over_current(x, y):
                self.close()
            return
        if self.asked or now - self.still_since < HOVER_DELAY or buttons_down():
            return
        self.asked = True
        window = explorer_window_at(x, y)
        if DEBUG:
            self.tp.log(f"hover: mouse resting at {x},{y}, File Explorer window: {window}")
        if window:
            self.ticket += 1
            self.asked_at = (x, y)
            self.finder.jobs.put((self.ticket, x, y, window))

    def over_current(self, x: int, y: int) -> bool:
        left, top, right, bottom = self.current["rect"]
        return left - 6 <= x <= right + 6 and top - 6 <= y <= bottom + 6

    def on_found(self, ticket: int, found):
        if ticket != self.ticket or not found or self.current or self.last != self.asked_at:
            if DEBUG and found:
                self.tp.log(f"hover: #{ticket} not shown (now #{self.ticket}, mouse {self.last} vs {self.asked_at})")
            return                    # the mouse has moved on, or this isn't a video
        self.current = found
        self.place(found["rect"])
        self.box.setProperty("fileUrl", QUrl.fromLocalFile(found["path"]))
        QMetaObject.invokeMethod(self.box, "start")

    def reveal(self):
        if self.current:              # shown only once the first frame is there: no black flash
            self.view.show()
            self.view.raise_()
            if DEBUG:
                self.tp.log(f"hover: showing {self.current['path']} at {self.view.geometry()}")

    def close(self):
        self.current = None
        self.ticket += 1              # forget lookups that are still on their way
        QMetaObject.invokeMethod(self.box, "stop")
        self.view.hide()

    def place(self, rect):
        x0, y0 = self.last
        screen = QGuiApplication.screenAt(QPoint(int(x0), int(y0))) or QGuiApplication.primaryScreen()
        scale = screen.devicePixelRatio() or 1.0   # Explorer gives physical pixels, Qt places in logical ones
        left, top, right, bottom = (v / scale for v in rect)
        mouse_x, mouse_y = x0 / scale, y0 / scale
        area = screen.availableGeometry()
        item_w, item_h = right - left, bottom - top
        if item_w >= OVERLAY_MIN and item_h >= OVERLAY_MIN * 0.75:
            width = item_w - 8                       # big icon views: right on the thumbnail
            height = width * 9 / 16
            label = min(44.0, item_h * 0.25)         # the file name under the picture
            x = left + 4
            y = top + max(4.0, (item_h - label - height) / 2)
        else:
            width, height = POPUP_SIZE
            if item_h >= 60:                         # icon views: beside the item
                x, y = right + 8, (top + bottom) / 2 - height / 2
                if x + width > area.right():
                    x = left - width - 8
            else:                                    # lists and details: next to the mouse
                x, y = mouse_x + 18, mouse_y + 22
                if x + width > area.right():
                    x = mouse_x - width - 18
                if y + height > area.bottom():
                    y = mouse_y - height - 18
        x = max(area.left(), min(x, area.right() - width))
        y = max(area.top(), min(y, area.bottom() - height))
        self.view.setGeometry(QRect(int(x), int(y), int(width), int(height)))


def claim(server: QLocalServer, name: str) -> bool:
    """Only one helper at a time: False when another one already answers."""
    probe = QLocalSocket()
    probe.connectToServer(name)
    if probe.waitForConnected(300):
        probe.abort()
        return False
    QLocalServer.removeServer(name)
    return server.listen(name)


def tray_texts(tp) -> dict:
    try:
        saved = json.loads(tp.SETTINGS_PATH.read_text(encoding="utf-8")).get("language", "")
    except (OSError, ValueError):
        saved = ""
    locales = tp.load_locales()
    language = tp.pick_language(saved, locales)
    return {**locales.get("en", {}), **locales.get(language, {})}


def run(tp) -> int:
    QApplication.setApplicationName("ET Player hover preview")
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    server = QLocalServer()
    if not claim(server, tp.HOVER_SERVER):
        return 0
    tp.log("hover preview started")

    def on_connection():
        socket = server.nextPendingConnection()
        socket.readyRead.connect(lambda: app.quit() if b"quit" in bytes(socket.readAll()) else None)

    server.newConnection.connect(on_connection)

    texts = tray_texts(tp)
    tray = QSystemTrayIcon(QIcon(str(tp.ICON_PATH)))
    tray.setToolTip(texts.get("hover_tray", "ET Player hover preview"))
    menu = QMenu()
    menu.addAction(texts.get("open_tplayer", "Open ET Player"),
                   lambda: subprocess.Popen([c for c in tp.hover_command() if c != "--hover"], cwd=str(tp.APP_DIR)))

    def turn_off():
        tp.set_hover_autostart(False)
        app.quit()

    menu.addAction(texts.get("hover_off", "Turn off hover preview"), turn_off)
    tray.setContextMenu(menu)
    tray.show()

    preview = HoverPreview(tp)   # noqa: F841 - kept alive while the app runs
    code = app.exec()
    tp.log("hover preview stopped")
    return code
