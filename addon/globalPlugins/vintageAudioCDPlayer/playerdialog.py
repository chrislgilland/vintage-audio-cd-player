"""Main window and settings dialog for Vintage Audio CD Player.

Developed by Chris Gilland.
"""
import random
import threading

import wx

try:
    import ui
except Exception:
    class _UI:
        @staticmethod
        def message(text):
            pass
    ui = _UI()

try:
    from .themes import THEMES, THEME_NAMES, DEFAULT_THEME, ROYGBIV, ROYGBIV_DIMMED, \
        hex_to_rgb, button_colors
    from .playorder import PlayOrder, REPEAT_LABELS, MODE_LABELS, \
        MODE_OFF, MODE_INTRO
    from . import engine as engine_mod
    from . import metadata as metadata_mod
except Exception:
    from themes import THEMES, THEME_NAMES, DEFAULT_THEME, ROYGBIV, ROYGBIV_DIMMED, \
        hex_to_rgb, button_colors
    from playorder import PlayOrder, REPEAT_LABELS, MODE_LABELS, \
        MODE_OFF, MODE_INTRO
    import engine as engine_mod
    import metadata as metadata_mod


def _colour(hex_value):
    r, g, b = hex_to_rgb(hex_value)
    return wx.Colour(r, g, b)


def _blotches(width, height, seed=None):
    """Rainbow blotches in the fixed layout approved by Chris Gilland.

    Large overlapping ROYGBIV ellipses in a set placement and order
    (orange top-left, yellow top-centre, green top-right, blue
    bottom-left, indigo bottom-centre, violet bottom-right, with
    smaller red and orange blotches in the middle and a green blotch
    at the bottom centre), drawn in the dimmed rainbow palette.
    Positions are fractions of the painted area, so the pattern is
    the same at any size. The seed argument is accepted for call
    compatibility and ignored: the pattern never changes.
    """
    layout = [
        # (x, y, w, h, index into ROYGBIV_DIMMED)
        (-0.06, -0.15, 0.38, 0.59, 1),   # orange, top left
        (0.22, -0.18, 0.41, 0.62, 2),    # yellow, top centre
        (0.69, -0.12, 0.38, 0.56, 3),    # green, top right
        (-0.09, 0.32, 0.40, 0.62, 4),    # blue, bottom left
        (0.21, 0.35, 0.43, 0.65, 5),     # indigo, bottom centre
        (0.69, 0.32, 0.40, 0.62, 6),     # violet, bottom right
        (0.12, 0.18, 0.26, 0.41, 0),     # red, middle left
        (0.62, 0.21, 0.25, 0.38, 1),     # orange, middle right
        (0.29, 0.71, 0.35, 0.50, 3),     # green, bottom centre
    ]
    return [(int(x * width), int(y * height), int(w * width),
             int(h * height), ROYGBIV_DIMMED[i]) for x, y, w, h, i in layout]


class LidPanel(wx.Panel):
    """Custom-painted clamshell lid with a clear window and a disc.

    Decorative only: never focusable.
    """

    def __init__(self, parent, engine):
        super().__init__(parent, style=wx.FULL_REPAINT_ON_RESIZE)
        self.engine = engine
        self.theme_name = DEFAULT_THEME
        self.angle = 0.0
        self.SetCanFocus(False)
        self.Bind(wx.EVT_PAINT, self._on_paint)

    def _on_paint(self, event):
        dc = wx.PaintDC(self)
        width, height = self.GetClientSize()
        if width < 10 or height < 10:
            return
        shell = _colour(THEMES.get(self.theme_name, "#000000"))
        # Lid body in the theme colour (or rainbow blotches).
        if self.theme_name == "Rainbow":
            dc.SetBrush(wx.Brush(_colour(ROYGBIV_DIMMED[0])))
            dc.SetPen(wx.NullPen)
            dc.DrawRectangle(0, 0, width, height)
            for x, y, w, h, color in _blotches(width, height):
                dc.SetBrush(wx.Brush(_colour(color)))
                dc.DrawEllipse(x, y, w, h)
        else:
            dc.SetBrush(wx.Brush(shell))
            dc.SetPen(wx.Pen(wx.Colour(60, 60, 60), 2))
            dc.DrawRoundedRectangle(5, 5, width - 10, height - 10, 30)
        # Hinge shading along the top edge.
        dc.SetPen(wx.Pen(wx.Colour(80, 80, 80), 3))
        dc.DrawLine(30, 14, width - 30, 14)
        # Clear circular window in the centre (not theme coloured).
        cx, cy = width // 2, height // 2 + 5
        radius = max(30, min(width, height) // 2 - 35)
        dc.SetBrush(wx.Brush(wx.Colour(25, 25, 25)))
        dc.SetPen(wx.Pen(wx.Colour(200, 200, 200), 3))
        dc.DrawCircle(cx, cy, radius)
        if self.engine is not None and self.engine.has_disc:
            self._draw_disc(dc, cx, cy, radius - 6)
        # If no disc, the dark empty well above is all that shows.

    def _draw_disc(self, dc, cx, cy, radius):
        dc.SetBrush(wx.Brush(wx.Colour(210, 210, 215)))
        dc.SetPen(wx.Pen(wx.Colour(150, 150, 155), 1))
        dc.DrawCircle(cx, cy, radius)
        # Rainbow sheen arcs, rotated by the current angle.
        import math
        for i, color in enumerate(ROYGBIV):
            start = math.radians(self.angle + i * 50)
            x = cx + int((radius - 12) * math.cos(start))
            y = cy + int((radius - 12) * math.sin(start))
            dc.SetPen(wx.Pen(_colour(color), 4))
            dc.DrawLine(cx, cy, x, y)
        # Centre hole.
        dc.SetBrush(wx.Brush(wx.Colour(25, 25, 25)))
        dc.SetPen(wx.Pen(wx.Colour(120, 120, 120), 1))
        dc.DrawCircle(cx, cy, max(8, radius // 6))


class SettingsDialog(wx.Dialog):
    def __init__(self, parent, drives, current_drive, lookup_online, theme):
        super().__init__(parent, title="Vintage Audio CD Player Settings",
                         style=wx.DEFAULT_DIALOG_STYLE)
        self.SetEscapeId(wx.ID_CANCEL)
        sizer = wx.BoxSizer(wx.VERTICAL)

        sizer.Add(wx.StaticText(self, label="Drive"), 0,
                  wx.ALL, 8)
        # 1. Drive combo: always enabled and focusable, even when empty.
        self.drive_combo = wx.ComboBox(
            self, style=wx.CB_READONLY, choices=[str(d) for d in drives])
        self._drive_letters = [d.letter for d in drives]
        if current_drive in self._drive_letters:
            self.drive_combo.SetSelection(
                self._drive_letters.index(current_drive))
        elif drives:
            self.drive_combo.SetSelection(0)
        sizer.Add(self.drive_combo, 0, wx.EXPAND | wx.ALL, 8)

        # 2. Online lookup check box (checked by default).
        self.lookup_check = wx.CheckBox(
            self, label="Automatically look up track titles from the "
                        "CD databases")
        self.lookup_check.SetValue(bool(lookup_online))
        sizer.Add(self.lookup_check, 0, wx.ALL, 8)

        sizer.Add(wx.StaticText(self, label="Theme"), 0, wx.ALL, 8)
        # 3. Theme combo.
        self.theme_combo = wx.ComboBox(
            self, style=wx.CB_READONLY, choices=THEME_NAMES)
        if theme in THEME_NAMES:
            self.theme_combo.SetSelection(THEME_NAMES.index(theme))
        else:
            self.theme_combo.SetSelection(
                THEME_NAMES.index(DEFAULT_THEME))
        sizer.Add(self.theme_combo, 0, wx.EXPAND | wx.ALL, 8)

        # 4. OK, 5. Cancel (OK before Cancel in tab order).
        row = wx.BoxSizer(wx.HORIZONTAL)
        self.ok_button = wx.Button(self, wx.ID_OK, label="OK")
        self.cancel_button = wx.Button(self, wx.ID_CANCEL, label="Cancel")
        row.Add(self.ok_button, 0, wx.ALL, 8)
        row.Add(self.cancel_button, 0, wx.ALL, 8)
        sizer.Add(row, 0, wx.ALIGN_RIGHT)
        self.SetSizerAndFit(sizer)
        self.drive_combo.SetFocus()

    def values(self):
        letter = None
        sel = self.drive_combo.GetSelection()
        if 0 <= sel < len(self._drive_letters):
            letter = self._drive_letters[sel]
        theme_sel = self.theme_combo.GetSelection()
        theme = (THEME_NAMES[theme_sel] if 0 <= theme_sel < len(THEME_NAMES)
                 else DEFAULT_THEME)
        return letter, self.lookup_check.GetValue(), theme


class _ServedNameAccessible(wx.Accessible):
    """Serves a control's name to screen readers.

    Some controls (the track list) never surface their window
    name to NVDA, which then falls back to the bare role. The
    name is served through the accessibility object instead —
    the route the volume slider proved live.
    """

    def __init__(self, window, name):
        wx.Accessible.__init__(self, window)
        self._name = name

    def GetName(self, childId):
        if childId == wx.ACC_SELF:
            return (wx.ACC_OK, self._name)
        return wx.Accessible.GetName(self, childId)


class _VolumeAccessible(wx.Accessible):
    """Serves the volume slider's name and value to screen readers.

    The native vertical trackbar reports its raw position, which
    runs opposite to the audible volume and arrives as a bare
    number. The slider's own value is the true volume, so the
    accessible name and value come from it: the name labels the
    control, and the value is a percentage with the word percent
    spelled out, so no punctuation setting can swallow it.
    """

    def __init__(self, slider):
        wx.Accessible.__init__(self, slider)
        self._slider = slider

    def GetName(self, childId):
        if childId == wx.ACC_SELF:
            return (wx.ACC_OK, "Volume up down")
        return wx.Accessible.GetName(self, childId)

    def GetValue(self, childId):
        if childId == wx.ACC_SELF:
            return (wx.ACC_OK, "%d percent" % int(self._slider.GetValue()))
        return wx.Accessible.GetValue(self, childId)


class PlayerDialog(wx.Dialog):
    def __init__(self, parent, eng, store):
        display_w, display_h = wx.GetDisplaySize()
        width = min(900, max(480, display_w - 40))
        height = min(700, max(420, display_h - 60))
        super().__init__(
            parent, title="Vintage Audio CD Player",
            size=(width, height),
            style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER)
        self.Centre()
        # Chris's cosmetic call: the player fills the screen.
        try:
            self.Maximize(True)
        except Exception:
            pass
        self.engine = eng
        self.store = store
        self.order = PlayOrder(0)
        self.theme_name = store.get("theme", DEFAULT_THEME) or DEFAULT_THEME
        if self.theme_name not in THEMES:
            self.theme_name = DEFAULT_THEME
        self.metadata = None
        self._lookup_token = 0
        self._buttons = []

        sx = width / 900.0
        sy = height / 700.0

        def pos(x, y, w, h):
            return (int(x * sx), int(y * sy)), (int(w * sx), int(h * sy))

        # LCD display (not focusable).
        p, s = pos(25, 18, 850, 52)
        self.lcd = wx.Panel(self, pos=p, size=s)
        self.lcd.SetBackgroundColour(wx.Colour(10, 30, 10))
        self.lcd_text = wx.StaticText(self.lcd, label="No disc",
                                      pos=(10, 6))
        self.lcd_text.SetForegroundColour(wx.Colour(140, 255, 140))
        font = self.lcd_text.GetFont()
        font.SetPointSize(13)
        self.lcd_text.SetFont(font)
        self.lcd_artist = wx.StaticText(self.lcd, label="", pos=(10, 30))
        self.lcd_artist.SetForegroundColour(wx.Colour(140, 255, 140))

        # Lid (decorative, never focusable).
        p, s = pos(25, 85, 500, 300)
        self.lid = LidPanel(self, self.engine)
        self.lid.SetPosition(p)
        self.lid.SetSize(s)

        # --- Controls created in exact tab order -------------------
        def make_button(label, x, y, w=132, toggle=False):
            pp, ss = pos(x, y, w, 44)
            cls = wx.ToggleButton if toggle else wx.Button
            btn = cls(self, label=label, pos=pp, size=ss)
            self._buttons.append(btn)
            return btn

        # 1-6 transport row
        self.btn_previous = make_button("Previous Track", 25, 450)
        self.btn_rewind = make_button("Rewind", 168, 450)
        self.btn_play = make_button("Play", 311, 450)
        self.btn_stop = make_button("Stop", 454, 450)
        self.btn_ff = make_button("Fast Forward", 597, 450)
        self.btn_next = make_button("Next Track", 740, 450, w=135)
        # 7-9 second row (Settings and Close also live on this row)
        self.btn_eject = make_button("Eject", 25, 515)
        self.btn_repeat = make_button("Repeat", 168, 515)
        self.btn_mode = make_button("Play Mode", 311, 515)
        # 10 Track list (created here to preserve tab order; placed
        # visually beside the lid)
        p, s = pos(545, 85, 235, 300)
        self.track_list = wx.ListBox(self, pos=p, size=s)
        self.track_list.SetName("Tracks list view")
        try:
            self._track_list_accessible = _ServedNameAccessible(
                self.track_list, "Tracks list view")
            self.track_list.SetAccessible(self._track_list_accessible)
        except Exception:
            self._track_list_accessible = None
        # 11 Volume vertical slider
        p, s = pos(815, 85, 55, 255)
        self.volume_slider = wx.Slider(
            self, value=int(self.engine.volume), minValue=0, maxValue=100,
            style=wx.SL_VERTICAL | wx.SL_INVERSE, pos=p, size=s)
        self.volume_slider.SetLineSize(5)
        self.volume_slider.SetPageSize(5)
        self.volume_slider.SetName("Volume up down")
        try:
            self._volume_accessible = _VolumeAccessible(self.volume_slider)
            self.volume_slider.SetAccessible(self._volume_accessible)
        except Exception:
            self._volume_accessible = None
        # 12 Mute toggle
        self.btn_mute = make_button("Mute", 790, 350, w=85, toggle=True)
        # 13 Settings (no accelerator)
        self.btn_settings = make_button("Settings", 454, 515)
        # 14 Close
        self.btn_close = make_button("Close", 597, 515)

        self._bind()
        self._apply_theme()
        self._timer = wx.Timer(self)
        self.Bind(wx.EVT_TIMER, self._on_timer, self._timer)
        self._timer.Start(250)
        self.Bind(wx.EVT_CLOSE, self._on_close_event)
        self.Bind(wx.EVT_PAINT, self._on_dialog_paint)

    # -- accelerators -------------------------------------------------
    def _bind(self):
        ids = {}

        def new_id(key, handler):
            ident = wx.NewId()
            ids[key] = ident
            self.Bind(wx.EVT_MENU, handler, id=ident)
            return ident

        entries = []
        mapping = [
            (ord("B"), self._on_previous), (ord("R"), self._on_rewind),
            (ord("P"), self._on_play_pause), (ord("S"), self._on_stop),
            (ord("F"), self._on_ff), (ord("N"), self._on_next),
            (ord("J"), self._on_eject), (ord("E"), self._on_repeat),
            (ord("D"), self._on_mode), (ord("T"), self._on_focus_tracks),
            (ord("V"), self._on_focus_volume), (ord("M"), self._on_mute),
            (ord("C"), self._on_close_button),
        ]
        for key, handler in mapping:
            entries.append(wx.AcceleratorEntry(
                wx.ACCEL_ALT, key, new_id(key, handler)))
        self.SetAcceleratorTable(wx.AcceleratorTable(entries))

        self.btn_previous.Bind(wx.EVT_BUTTON, self._on_previous)
        self.btn_rewind.Bind(wx.EVT_BUTTON, self._on_rewind)
        self.btn_play.Bind(wx.EVT_BUTTON, self._on_play_pause)
        self.btn_stop.Bind(wx.EVT_BUTTON, self._on_stop)
        self.btn_ff.Bind(wx.EVT_BUTTON, self._on_ff)
        self.btn_next.Bind(wx.EVT_BUTTON, self._on_next)
        self.btn_eject.Bind(wx.EVT_BUTTON, self._on_eject)
        self.btn_repeat.Bind(wx.EVT_BUTTON, self._on_repeat)
        self.btn_mode.Bind(wx.EVT_BUTTON, self._on_mode)
        self.btn_mute.Bind(wx.EVT_TOGGLEBUTTON, self._on_mute)
        self.btn_settings.Bind(wx.EVT_BUTTON, self._on_settings)
        self.btn_close.Bind(wx.EVT_BUTTON, self._on_close_button)
        self.volume_slider.Bind(wx.EVT_SLIDER, self._on_volume)
        self.track_list.Bind(wx.EVT_LISTBOX_DCLICK, self._on_list_activate)
        self.track_list.Bind(wx.EVT_KEY_DOWN, self._on_list_key)
        self.Bind(wx.EVT_CHAR_HOOK, self._on_char_hook)

    # -- theme ----------------------------------------------------------
    def _on_dialog_paint(self, event):
        dc = wx.PaintDC(self)
        width, height = self.GetClientSize()
        if self.theme_name == "Rainbow":
            dc.SetBrush(wx.Brush(_colour(ROYGBIV_DIMMED[0])))
            dc.SetPen(wx.NullPen)
            dc.DrawRectangle(0, 0, width, height)
            for x, y, w, h, color in _blotches(width, height, seed=7):
                dc.SetBrush(wx.Brush(_colour(color)))
                dc.SetPen(wx.NullPen)
                dc.DrawEllipse(x, y, w, h)
        event.Skip()

    def _apply_theme(self):
        shell = THEMES.get(self.theme_name, "#000000")
        self.SetBackgroundColour(_colour(shell))
        self.lid.theme_name = self.theme_name
        bg, fg = button_colors(self.theme_name)
        for btn in self._buttons:
            btn.SetBackgroundColour(_colour(bg))
            btn.SetForegroundColour(_colour(fg))
        # LCD stays dark background / light text in every theme.
        self.lcd.SetBackgroundColour(wx.Colour(10, 30, 10))
        self.Refresh()

    # -- disc / metadata --------------------------------------------------
    def refresh_disc(self):
        self.engine.reload()
        self._lookup_token += 1
        token = self._lookup_token
        self.metadata = None
        self.track_list.Clear()
        if not self.engine.has_disc:
            self.order = PlayOrder(0)
            self._update_display()
            return
        self.order = PlayOrder(self.engine.track_count)
        for i in range(self.engine.track_count):
            length = self.engine.track_length(i + 1)
            self.track_list.Append("Track %d (%d:%02d)" % (
                i + 1, int(length // 60), int(length % 60)))
        self._update_display()
        self._start_lookup(token)

    def _start_lookup(self, token):
        toc = self.engine.toc
        if not toc:
            return

        def apply(result):
            if token != self._lookup_token:
                return
            if result:
                self.metadata = result
                self._apply_metadata()
                self._update_display()
            else:
                # Pass 3: CD-Text, local, silent on failure.
                def cdtext_worker():
                    found = None
                    try:
                        found = engine_mod.read_cd_text(
                            self.engine.drive_letter)
                    except Exception:
                        found = None
                    wx.CallAfter(apply_cdtext, found)

                def apply_cdtext(found):
                    if token != self._lookup_token or not found:
                        return
                    self.metadata = found
                    self._apply_metadata()
                    self._update_display()

                threading.Thread(target=cdtext_worker, daemon=True).start()

        if self.store.get("lookupOnline", True):
            metadata_mod.lookup_online_async(
                toc, self.store,
                lambda result: wx.CallAfter(apply, result))
        else:
            apply(None)

    def _apply_metadata(self):
        if not self.metadata:
            return
        titles = self.metadata.get("tracks") or []
        self.track_list.Clear()
        for i in range(self.engine.track_count):
            title = titles[i] if i < len(titles) else ""
            length = self.engine.track_length(i + 1)
            if title:
                self.track_list.Append("%d. %s (%d:%02d)" % (
                    i + 1, title, int(length // 60), int(length % 60)))
            else:
                self.track_list.Append("Track %d (%d:%02d)" % (
                    i + 1, int(length // 60), int(length % 60)))

    # -- transport handlers ----------------------------------------------
    def _play(self, track):
        if track is None:
            return
        self.order.set_current(track)
        limit = self.order.intro_limit()
        if self.engine.play_track(track, limit_seconds=limit):
            self.btn_play.SetLabel("Pause")
        self._update_display()

    def _on_play_pause(self, event=None):
        if self.engine.is_playing:
            self.engine.pause()
            self.btn_play.SetLabel("Play")
        elif self.engine.is_paused:
            self.engine.resume()
            self.btn_play.SetLabel("Pause")
        else:
            track = self.engine.current_track or 1
            track = self.order.start(track)
            self._play(track)
        self._update_display()

    def _on_stop(self, event=None):
        self.engine.stop()
        # A real stop, like a hardware player: Shuffle, Intro
        # Scan and both Repeat modes disengage, and the player
        # forgets where it was and cues back up on track 1.
        self.order.reset_modes()
        self.order.set_current(1)
        self.btn_play.SetLabel("Play")
        self._update_display()

    def _on_previous(self, event=None):
        if not self.engine.has_disc:
            return
        # Real CD player behaviour: more than a few seconds into a
        # track, Previous restarts the current track; near the start
        # of a track, Previous goes to the previous track.
        current = self.engine.current_track
        if current and (self.engine.is_playing or self.engine.is_paused) \
                and self.engine.position() > 3.0:
            self.order.set_current(current)
            self._play(current)
            return
        self.order.set_current(current or 1)
        self._play(self.order.manual_previous())

    def _on_next(self, event=None):
        if not self.engine.has_disc:
            return
        self.order.set_current(self.engine.current_track or 1)
        nxt = self.order.manual_next()
        if nxt is None:
            self._on_stop()
        else:
            self._play(nxt)

    def _on_rewind(self, event=None):
        self.engine.seek(-10.0)

    def _on_ff(self, event=None):
        self.engine.seek(10.0)

    def _on_eject(self, event=None):
        self._lookup_token += 1
        self.engine.eject()
        self.order = PlayOrder(0)
        self.metadata = None
        self.track_list.Clear()
        self.btn_play.SetLabel("Play")
        self._update_display()

    def _on_repeat(self, event=None):
        state = self.order.cycle_repeat()
        ui.message(REPEAT_LABELS[state])

    def _on_mode(self, event=None):
        if self.engine.current_track:
            self.order.set_current(self.engine.current_track)
        state = self.order.cycle_mode()
        ui.message(MODE_LABELS[state])

    def _on_mute(self, event=None):
        # The handler owns the state: it toggles the engine and
        # pushes the result into the button. (It used to copy the
        # button's state into the engine, so the Alt, M route —
        # which never touches the button — copied "off" forever
        # and nothing ever muted.)
        self.engine.muted = not self.engine.muted
        try:
            self.btn_mute.SetValue(self.engine.muted)
        except Exception:
            pass
        ui.message("Muted" if self.engine.muted else "Sound on")

    def _on_volume(self, event=None):
        value = self.volume_slider.GetValue()
        # Vertical slider with SL_INVERSE: top is maximum.
        self.engine.volume = value
        self.store.set("volume", value)
        self.store.save()

    def _on_focus_tracks(self, event=None):
        self.track_list.SetFocus()

    def _on_focus_volume(self, event=None):
        self.volume_slider.SetFocus()

    def _on_list_activate(self, event=None):
        sel = self.track_list.GetSelection()
        if sel != wx.NOT_FOUND:
            self._play(self.order.start(sel + 1))

    def _on_list_key(self, event):
        if event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            self._on_list_activate()
        else:
            event.Skip()

    def _on_char_hook(self, event):
        # A wx.Dialog claims the Enter key for its own default
        # button handling before the focused control ever sees it;
        # with no default button set, the keypress simply vanishes.
        # Intercept Enter one step earlier for the controls that
        # depend on it: the track list, the Mute toggle, and the
        # Eject button. Not skipping here also keeps the ordinary
        # key path from activating a second time.
        if event.GetKeyCode() in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER):
            focus = wx.Window.FindFocus()
            if focus is self.track_list:
                self._on_list_activate()
                return
            if focus is self.btn_mute:
                self._on_mute()
                return
            if focus is self.btn_eject:
                self._on_eject()
                return
        event.Skip()

    def on_track_end(self):
        """Called from the engine reader thread at natural completion."""
        wx.CallAfter(self._handle_track_end)

    def _handle_track_end(self):
        self.btn_play.SetLabel("Play")
        nxt = self.order.natural_end()
        if nxt is not None:
            self._play(nxt)
        self._update_display()

    # -- settings / close --------------------------------------------------
    def _on_settings(self, event=None):
        drives = engine_mod.enumerate_drives()
        dlg = SettingsDialog(
            self, drives, self.engine.drive_letter,
            bool(self.store.get("lookupOnline", True)), self.theme_name)
        try:
            if dlg.ShowModal() == wx.ID_OK:
                letter, lookup_online, theme = dlg.values()
                old_drive = self.engine.drive_letter
                self.store.set("lookupOnline", lookup_online)
                self.store.set("theme", theme)
                self.store.set("drive", letter)
                self.store.save()
                self.theme_name = theme
                self._apply_theme()
                if letter != old_drive:
                    self.engine.set_drive(letter)
                    self.btn_play.SetLabel("Play")
                    self.refresh_disc()
        finally:
            dlg.Destroy()

    def _hide(self):
        self.Hide()

    def _on_close_button(self, event=None):
        self._hide()

    def _on_close_event(self, event):
        # The X hides the window; it never destroys it, and playback
        # (owned by the plugin, not this dialog) continues.
        self._hide()

    # -- display -------------------------------------------------------------
    def _on_timer(self, event=None):
        if self.engine.is_playing:
            self.lid.angle = (self.lid.angle + 12) % 360
            self.lid.Refresh()
        self._update_display()

    def _update_display(self):
        # Deliberately not gated on the window being shown: the
        # label must already tell the truth at the moment the
        # window appears, or the first announcement is the
        # constructor's placeholder ("No disc") even with a disc
        # loaded and playing. Updating a hidden label is harmless.
        if not self.engine.has_disc:
            self.lcd_text.SetLabel("No disc")
            self.lcd_artist.SetLabel("")
            return
        track = self.engine.current_track or 1
        pos = self.engine.position()
        length = self.engine.track_length(track)
        self.lcd_text.SetLabel("Track %d of %d  %d:%02d / %d:%02d" % (
            track, self.engine.track_count,
            int(pos // 60), int(pos % 60),
            int(length // 60), int(length % 60)))
        if self.metadata and (self.metadata.get("artist") or
                              self.metadata.get("album")):
            self.lcd_artist.SetLabel("%s - %s" % (
                self.metadata.get("artist", ""),
                self.metadata.get("album", "")).strip(" -"))
        else:
            self.lcd_artist.SetLabel("")
