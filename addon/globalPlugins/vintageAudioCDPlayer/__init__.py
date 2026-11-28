"""Vintage Audio CD Player - global plugin.

Developed by Chris Gilland.
The player opens and closes with the NVDA, Windows, Semicolon
shortcut (a rebindable script gesture). There is deliberately
no menu item. The playback engine lives here, in the plugin,
so hiding the player window never stops a playing CD.
"""
import wx

try:
    import globalPluginHandler
    import gui
    from scriptHandler import script as _nvda_script
except Exception:
    globalPluginHandler = None
    gui = None
    _nvda_script = None


def _script(**kwargs):
    """scriptHandler.script when running in NVDA, else a no-op."""
    if _nvda_script is not None:
        return _nvda_script(**kwargs)

    def deco(fn):
        return fn
    return deco

try:
    from . import engine as engine_mod
    from . import discwatcher as discwatcher_mod
    from .settingsstore import Store
    from .playerdialog import PlayerDialog
except Exception:
    import engine as engine_mod
    import discwatcher as discwatcher_mod
    from settingsstore import Store
    from playerdialog import PlayerDialog

if globalPluginHandler is not None:
    _Base = globalPluginHandler.GlobalPlugin
else:
    _Base = object


class GlobalPlugin(_Base):
    def __init__(self, *args, **kwargs):
        if _Base is not object:
            super().__init__(*args, **kwargs)
        self.store = Store()
        self.engine = engine_mod.Engine(
            on_track_end=self._on_track_end)
        volume = self.store.get("volume", 80)
        try:
            self.engine.volume = int(volume)
        except Exception:
            self.engine.volume = 80
        drives = engine_mod.enumerate_drives()
        saved = self.store.get("drive", None)
        letters = [d.letter for d in drives]
        chosen = saved if saved in letters else (letters[0] if letters else None)
        if chosen:
            self.engine.set_drive(chosen)
        self._dialog = None
        self._watcher = None
        self._disc_token = 0
        try:
            self._watcher = discwatcher_mod.DiscWatcher(
                self._disc_event_from_watcher)
            self._watcher.start()
        except Exception:
            self._watcher = None

    # -- open / close --------------------------------------------------
    @_script(
        description="Opens and closes the Vintage Audio CD Player",
        category="Vintage Audio CD Player",
        gesture="kb:NVDA+windows+;")
    def script_togglePlayer(self, gesture):
        if self._dialog is not None and self._dialog.IsShown():
            try:
                self._dialog.Hide()
            except Exception:
                pass
            return
        self.show_player()

    def show_player(self):
        if self._dialog is None:
            parent = None
            try:
                parent = gui.mainFrame
            except Exception:
                parent = None
            self._dialog = PlayerDialog(parent, self.engine, self.store)
            self._dialog.refresh_disc()
        else:
            # Chris's rule: every bring-up checks the drive afresh,
            # so a waiting disc is always noticed without an
            # eject-and-reinsert. The one exception is while music
            # is playing or paused, which proves the disc is in.
            if not (self.engine.is_playing or self.engine.is_paused):
                self._dialog.refresh_disc()
        self._dialog.Show()
        self._dialog.Raise()
        try:
            self._dialog._update_display()
        except Exception:
            pass
        if not self.engine.has_disc:
            self._schedule_disc_rescan()
        try:
            self._dialog.btn_play.SetFocus()
        except Exception:
            pass

    def _schedule_disc_rescan(self):
        # A disc can already be in the drive yet unread on the very
        # first scan (the drive still settling after an install or a
        # restart makes no announcement for the watcher to hear).
        # Retry on the same settle schedule as a live insertion.
        self._disc_token += 1
        try:
            wx.CallLater(900, self._refresh_for_disc_event,
                         self._disc_token, True, 0)
        except Exception:
            pass

    def _on_track_end(self):
        if self._dialog is not None:
            self._dialog.on_track_end()

    # -- disc insert / eject watching --------------------------------
    def _disc_event_from_watcher(self, arrived, letters):
        # Runs on the watcher thread; marshal to the GUI thread.
        try:
            wx.CallAfter(self._handle_disc_event, arrived, letters)
        except Exception:
            pass

    def _handle_disc_event(self, arrived, letters):
        letter = self.engine.drive_letter
        if not letter or letter.upper() not in letters:
            return
        self._disc_token += 1
        token = self._disc_token
        if arrived:
            # Give the drive a moment to spin up before reading it.
            wx.CallLater(900, self._refresh_for_disc_event, token, True, 0)
        else:
            try:
                if self.engine.is_playing or self.engine.is_paused:
                    self.engine.stop()
                    if self._dialog is not None:
                        self._dialog.btn_play.SetLabel("Play")
            except Exception:
                pass
            self._refresh_for_disc_event(token, False, 0)

    def _refresh_for_disc_event(self, token, arrived, attempt):
        if token != self._disc_token:
            return
        try:
            if self._dialog is not None:
                self._dialog.refresh_disc()
            else:
                self.engine.reload()
        except Exception:
            pass
        if arrived and not self.engine.has_disc and attempt < 1:
            # The drive may still have been spinning up; one retry.
            wx.CallLater(2000, self._refresh_for_disc_event,
                         token, True, attempt + 1)

    def terminate(self):
        try:
            if self._watcher is not None:
                self._watcher.stop()
                self._watcher = None
        except Exception:
            pass
        try:
            self.engine.stop()
        except Exception:
            pass
        try:
            if self._dialog is not None:
                self._dialog.Destroy()
                self._dialog = None
        except Exception:
            pass
        if _Base is not object:
            try:
                super().terminate()
            except Exception:
                pass
