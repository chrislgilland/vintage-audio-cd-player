"""Bundled CD playback engine for Vintage Audio CD Player.

Developed by Chris Gilland.
Pure Python + ctypes against Windows itself (kernel32 / winmm).
No external player program is used. CD audio is raw PCM
(44100 Hz, 16-bit, stereo), so no decoder is needed. Volume and
mute are applied in software by scaling PCM samples before output,
so they affect only this player: never system volume, never speech.

Every Windows failure is reported as a graceful state (no drive,
no disc, cannot play); nothing raises into the caller's GUI thread.
Importing this module on a non-Windows system does not crash.
"""
import ctypes
import struct
import sys
import threading
import time

IS_WINDOWS = sys.platform.startswith("win")

SECTOR_SIZE = 2352
FRAMES_PER_SECOND = 75
SAMPLE_RATE = 44100

GENERIC_READ = 0x80000000
OPEN_EXISTING = 3
INVALID_HANDLE = -1

IOCTL_CDROM_READ_TOC = 0x00024000
IOCTL_CDROM_RAW_READ = 0x0002403E
IOCTL_CDROM_READ_TOC_EX = 0x00024054
IOCTL_STORAGE_EJECT_MEDIA = 0x002D4808
IOCTL_STORAGE_QUERY_PROPERTY = 0x002D1400
DRIVE_CDROM = 5
TRACK_MODE_CDDA = 2

WAVE_MAPPER = -1
CALLBACK_EVENT = 0x00050000
WHDR_DONE = 0x00000001
BUFFER_SECTORS = 20
BUFFER_COUNT = 6


def _msf_to_frame(address_bytes):
    """TrackData Address is MSF in bytes 1,2,3 (minutes, seconds, frames)."""
    try:
        minutes = address_bytes[1]
        seconds = address_bytes[2]
        frames = address_bytes[3]
        return ((minutes * 60) + seconds) * FRAMES_PER_SECOND + frames
    except Exception:
        return 0


class DriveInfo:
    def __init__(self, letter, label):
        self.letter = letter  # e.g. "E"
        self.label = label

    def __str__(self):
        return "%s: %s" % (self.letter, self.label)


def enumerate_drives():
    """Return a list of DriveInfo for every CD-ROM drive, or []."""
    drives = []
    if not IS_WINDOWS:
        return drives
    try:
        kernel32 = ctypes.windll.kernel32
        mask = kernel32.GetLogicalDrives()
        for i in range(26):
            if not (mask >> i) & 1:
                continue
            letter = chr(ord("A") + i)
            root = "%s:\\" % letter
            try:
                dtype = kernel32.GetDriveTypeW(root)
            except Exception:
                continue
            if dtype != DRIVE_CDROM:
                continue
            label = _device_product_string(letter) or "CD-ROM drive"
            drives.append(DriveInfo(letter, label))
    except Exception:
        return []
    return drives


def _open_handle(letter, access=0):
    if not IS_WINDOWS:
        return None
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateFileW(
            "\\\\.\\%s:" % letter, access, 3, None, OPEN_EXISTING, 0, None)
        if handle == INVALID_HANDLE or not handle:
            return None
        return handle
    except Exception:
        return None


def _device_product_string(letter):
    if not IS_WINDOWS:
        return None
    handle = _open_handle(letter, 0)
    if handle is None:
        return None
    try:
        kernel32 = ctypes.windll.kernel32

        class STORAGE_PROPERTY_QUERY(ctypes.Structure):
            _fields_ = [("PropertyId", ctypes.c_int),
                        ("QueryType", ctypes.c_int),
                        ("AdditionalParameters", ctypes.c_ubyte * 1)]

        query = STORAGE_PROPERTY_QUERY(0, 0)
        out = ctypes.create_string_buffer(1024)
        returned = ctypes.c_ulong(0)
        ok = kernel32.DeviceIoControl(
            handle, IOCTL_STORAGE_QUERY_PROPERTY,
            ctypes.byref(query), ctypes.sizeof(query),
            out, ctypes.sizeof(out), ctypes.byref(returned), None)
        if not ok:
            return None
        data = out.raw
        # STORAGE_DEVICE_DESCRIPTOR: product string offset at byte 16.
        if len(data) < 20:
            return None
        product_offset = struct.unpack_from("<I", data, 16)[0]
        if not product_offset or product_offset >= len(data):
            return None
        end = data.find(b"\x00", product_offset)
        name = data[product_offset:end].decode("ascii", "replace").strip()
        return name or None
    except Exception:
        return None
    finally:
        try:
            ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:
            pass


def read_toc(letter):
    """Return {"tracks": [start frames], "leadout": frame,
    "lengths": [seconds per track]} or None if no disc / failure."""
    if not IS_WINDOWS:
        return None
    handle = _open_handle(letter, GENERIC_READ)
    if handle is None:
        return None
    try:
        kernel32 = ctypes.windll.kernel32
        buf = ctypes.create_string_buffer(4 + 100 * 8)
        returned = ctypes.c_ulong(0)
        ok = kernel32.DeviceIoControl(
            handle, IOCTL_CDROM_READ_TOC, None, 0,
            buf, ctypes.sizeof(buf), ctypes.byref(returned), None)
        if not ok or returned.value < 4:
            return None
        raw = buf.raw[:returned.value]
        first, last = raw[2], raw[3]
        starts = {}
        leadout = None
        for off in range(4, len(raw) - 7, 8):
            entry = raw[off:off + 8]
            number = entry[2]
            frame = _msf_to_frame(entry[4:8])
            if number == 0xAA:
                leadout = frame
            elif 1 <= number <= 99:
                starts[number] = frame
        if not starts or leadout is None:
            return None
        ordered = [starts[n] for n in sorted(starts)]
        lengths = []
        for i, start in enumerate(ordered):
            end = ordered[i + 1] if i + 1 < len(ordered) else leadout
            lengths.append(max(0.0, (end - start) / float(FRAMES_PER_SECOND)))
        if not (first <= len(ordered) and last >= 1):
            pass  # tolerate odd TOCs; ordered list is what matters
        return {"tracks": ordered, "leadout": leadout, "lengths": lengths}
    except Exception:
        return None
    finally:
        try:
            ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:
            pass


def read_cd_text(letter):
    """Best-effort CD-Text. Return metadata dict or None, silently."""
    if not IS_WINDOWS:
        return None
    handle = _open_handle(letter, GENERIC_READ)
    if handle is None:
        return None
    try:
        kernel32 = ctypes.windll.kernel32
        # CDROM_READ_TOC_EX: Format=2 (CD_TEXT), Reserved1, Msf=0,
        # SessionTrack=0, Reserved2, Reserved3.
        inbuf = bytes([2, 0, 0, 0, 0, 0, 0])
        out = ctypes.create_string_buffer(65536)
        returned = ctypes.c_ulong(0)
        ok = kernel32.DeviceIoControl(
            handle, IOCTL_CDROM_READ_TOC_EX,
            inbuf, len(inbuf), out, ctypes.sizeof(out),
            ctypes.byref(returned), None)
        if not ok or returned.value < 4:
            return None
        raw = out.raw[:returned.value]
        # After the 4-byte header, text packs are 18 bytes each:
        # type, track, sequence/block info, 12 text bytes, 2 CRC bytes.
        chunks = {}
        for off in range(4, len(raw) - 17, 18):
            pack = raw[off:off + 18]
            ptype, track, seq = pack[0], pack[1], pack[2]
            if ptype not in (0x80, 0x81, 0x85):
                continue
            text = pack[4:16].split(b"\x00")[0]
            chunks.setdefault((ptype, track), []).append((seq, text))
        album, artist = "", ""
        titles = {}
        for (ptype, track), pieces in chunks.items():
            joined = b"".join(t for _, t in sorted(pieces))
            try:
                value = joined.decode("utf-8", "replace").strip("\x00").strip()
            except Exception:
                continue
            if ptype == 0x80 and track == 0:
                album = value
            elif ptype == 0x85 and track == 0:
                artist = value
            elif ptype == 0x81 and track >= 1:
                titles[track] = value
        if not titles and not album:
            return None
        count = max(titles) if titles else 0
        return {"artist": artist, "album": album,
                "tracks": [titles.get(i + 1, "") for i in range(count)],
                "source": "cdtext"}
    except Exception:
        return None
    finally:
        try:
            ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:
            pass


class _WaveHeader(ctypes.Structure):
    _fields_ = [("lpData", ctypes.c_char_p),
                ("dwBufferLength", ctypes.c_ulong),
                ("dwBytesRecorded", ctypes.c_ulong),
                ("dwUser", ctypes.c_void_p),
                ("dwFlags", ctypes.c_ulong),
                ("dwLoops", ctypes.c_ulong),
                ("lpNext", ctypes.c_void_p),
                ("reserved", ctypes.c_void_p)]


class _WaveFormatEx(ctypes.Structure):
    _fields_ = [("wFormatTag", ctypes.c_ushort),
                ("nChannels", ctypes.c_ushort),
                ("nSamplesPerSec", ctypes.c_ulong),
                ("nAvgBytesPerSec", ctypes.c_ulong),
                ("nBlockAlign", ctypes.c_ushort),
                ("wBitsPerSample", ctypes.c_ushort),
                ("cbSize", ctypes.c_ushort)]


class Engine:
    """Owns playback state and the reader thread for one drive."""

    def __init__(self, on_track_end=None):
        self.on_track_end = on_track_end  # callable, from reader context
        self.drive_letter = None
        self.toc = None
        self.volume = 80
        self.muted = False
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread = None
        self._playing = False
        self._paused = False
        self._track = None          # 1-based current track
        self._track_start_frame = 0
        self._track_end_frame = 0
        self._position_base = 0.0   # seconds into track at anchor
        self._anchor = None         # monotonic time of anchor

    # -- disc ---------------------------------------------------------
    def set_drive(self, letter):
        self.stop()
        self.drive_letter = letter
        self.toc = None
        if letter:
            self.toc = read_toc(letter)
        return self.toc

    def reload(self):
        if self.drive_letter:
            self.toc = read_toc(self.drive_letter)
        return self.toc

    @property
    def has_disc(self):
        return bool(self.toc and self.toc.get("tracks"))

    @property
    def track_count(self):
        return len(self.toc["tracks"]) if self.has_disc else 0

    def track_length(self, track):
        if self.has_disc and 1 <= track <= self.track_count:
            return self.toc["lengths"][track - 1]
        return 0.0

    # -- state ----------------------------------------------------------
    @property
    def is_playing(self):
        return self._playing and not self._paused

    @property
    def is_paused(self):
        return self._playing and self._paused

    @property
    def current_track(self):
        return self._track

    def position(self):
        """Seconds into the current track."""
        with self._lock:
            if self._playing and not self._paused and self._anchor is not None:
                pos = self._position_base + (time.monotonic() - self._anchor)
            else:
                pos = self._position_base
            length = self.track_length(self._track) if self._track else 0.0
            return max(0.0, min(pos, length)) if length else max(0.0, pos)

    # -- transport --------------------------------------------------------
    def play_track(self, track, offset_seconds=0.0, limit_seconds=None):
        if not self.has_disc or not (1 <= track <= self.track_count):
            return False
        self._teardown_reader()
        starts = self.toc["tracks"]
        start_frame = starts[track - 1] + int(offset_seconds * FRAMES_PER_SECOND)
        if track < self.track_count:
            end_frame = starts[track]
        else:
            end_frame = self.toc["leadout"]
        if limit_seconds is not None:
            end_frame = min(end_frame,
                            starts[track - 1] + int(limit_seconds * FRAMES_PER_SECOND))
        with self._lock:
            self._track = track
            self._track_start_frame = start_frame
            self._track_end_frame = end_frame
            self._position_base = offset_seconds
            self._anchor = time.monotonic()
            self._playing = True
            self._paused = False
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._reader_main,
            args=(start_frame, end_frame), daemon=True)
        self._thread.start()
        return True

    def pause(self):
        with self._lock:
            if not self._playing or self._paused:
                return
            self._position_base = self.position()
            self._paused = True
            self._anchor = None

    def resume(self):
        with self._lock:
            if not self._playing or not self._paused:
                return
            self._paused = False
            self._anchor = time.monotonic()

    def stop(self):
        self._teardown_reader()
        with self._lock:
            self._playing = False
            self._paused = False
            self._position_base = 0.0
            self._anchor = None
            self._track = None

    def seek(self, delta_seconds):
        if not self._playing or self._track is None:
            return False
        length = self.track_length(self._track)
        new_pos = self.position() + delta_seconds
        new_pos = max(0.0, min(new_pos, max(0.0, length - 0.25)))
        track = self._track
        was_paused = self._paused
        ok = self.play_track(track, offset_seconds=new_pos)
        if ok and was_paused:
            self.pause()
        return ok

    def eject(self):
        self.stop()
        if not IS_WINDOWS or not self.drive_letter:
            return
        handle = _open_handle(self.drive_letter, GENERIC_READ)
        if handle is None:
            return
        try:
            returned = ctypes.c_ulong(0)
            ctypes.windll.kernel32.DeviceIoControl(
                handle, IOCTL_STORAGE_EJECT_MEDIA, None, 0, None, 0,
                ctypes.byref(returned), None)
        except Exception:
            pass
        finally:
            try:
                ctypes.windll.kernel32.CloseHandle(handle)
            except Exception:
                pass
        self.toc = None

    # -- reader thread -----------------------------------------------------
    def _teardown_reader(self):
        self._stop_event.set()
        thread = self._thread
        self._thread = None
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)
        self._stop_event.clear()

    def _reader_main(self, start_frame, end_frame):
        natural_end = False
        try:
            if not IS_WINDOWS:
                return
            natural_end = self._stream(start_frame, end_frame)
        except Exception:
            natural_end = False
        with self._lock:
            was_playing = self._playing
            if natural_end:
                self._playing = False
                self._paused = False
                self._anchor = None
        if natural_end and was_playing and self.on_track_end is not None:
            try:
                self.on_track_end()
            except Exception:
                pass

    def _stream(self, start_frame, end_frame):
        """Read sectors and feed waveOut. Returns True on natural end."""
        kernel32 = ctypes.windll.kernel32
        winmm = ctypes.windll.winmm
        drive = _open_handle(self.drive_letter, GENERIC_READ)
        if drive is None:
            return False
        event = kernel32.CreateEventW(None, True, False, None)
        fmt = _WaveFormatEx(1, 2, SAMPLE_RATE, SAMPLE_RATE * 4, 4, 16, 0)
        wave = ctypes.c_void_p()
        if winmm.waveOutOpen(ctypes.byref(wave), WAVE_MAPPER,
                             ctypes.byref(fmt), event, None,
                             CALLBACK_EVENT) != 0:
            kernel32.CloseHandle(event)
            kernel32.CloseHandle(drive)
            return False
        headers = []
        buffers = []
        try:
            for _ in range(BUFFER_COUNT):
                data = ctypes.create_string_buffer(SECTOR_SIZE * BUFFER_SECTORS)
                header = _WaveHeader()
                header.lpData = ctypes.cast(data, ctypes.c_char_p)
                header.dwBufferLength = ctypes.sizeof(data)
                header.dwFlags = 0
                winmm.waveOutPrepareHeader(wave, ctypes.byref(header),
                                           ctypes.sizeof(header))
                headers.append(header)
                buffers.append(data)
            frame = start_frame
            idx = 0
            written = [False] * BUFFER_COUNT

            def wait_done(header):
                """Wait until waveOut has finished with this buffer.
                Honours pause and stop. Returns False if stopped."""
                while not (header.dwFlags & WHDR_DONE):
                    if self._stop_event.is_set():
                        return False
                    if self._paused:
                        winmm.waveOutPause(wave)
                        while self._paused and not self._stop_event.is_set():
                            time.sleep(0.05)
                        if self._stop_event.is_set():
                            return False
                        winmm.waveOutRestart(wave)
                        continue
                    time.sleep(0.005)
                return True

            while frame < end_frame:
                if self._stop_event.is_set():
                    return False
                if self._paused:
                    winmm.waveOutPause(wave)
                    while self._paused and not self._stop_event.is_set():
                        time.sleep(0.05)
                    if self._stop_event.is_set():
                        return False
                    winmm.waveOutRestart(wave)
                header = headers[idx]
                buf = buffers[idx]
                # A buffer may only be refilled once waveOut has
                # finished playing it. (The earlier loop recycled
                # buffers that were still playing and overwrote the
                # audio mid-play; playback raced through the track,
                # garbled, like fast-forward scan.)
                if written[idx]:
                    if not wait_done(header):
                        return False
                    winmm.waveOutUnprepareHeader(
                        wave, ctypes.byref(header), ctypes.sizeof(header))
                    written[idx] = False
                count = min(BUFFER_SECTORS, end_frame - frame)

                class RAW_READ_INFO(ctypes.Structure):
                    _fields_ = [("DiskOffset", ctypes.c_longlong),
                                ("SectorCount", ctypes.c_ulong),
                                ("TrackMode", ctypes.c_int)]

                # DiskOffset for raw reads is the byte offset in
                # 2048-byte units of the starting LBA (frame 150 = LBA 0).
                info = RAW_READ_INFO((frame - 150) * 2048, count,
                                     TRACK_MODE_CDDA)
                returned = ctypes.c_ulong(0)
                ok = kernel32.DeviceIoControl(
                    drive, IOCTL_CDROM_RAW_READ,
                    ctypes.byref(info), ctypes.sizeof(info),
                    buf, SECTOR_SIZE * count,
                    ctypes.byref(returned), None)
                if not ok or returned.value == 0:
                    return False
                data = self._scale(buf.raw[:returned.value])
                ctypes.memmove(buf, data, min(len(data), ctypes.sizeof(buf)))
                header.dwBufferLength = returned.value
                header.dwFlags = 0
                winmm.waveOutPrepareHeader(wave, ctypes.byref(header),
                                           ctypes.sizeof(header))
                winmm.waveOutWrite(wave, ctypes.byref(header),
                                   ctypes.sizeof(header))
                written[idx] = True
                frame += count
                idx = (idx + 1) % BUFFER_COUNT
            # Drain: the track ends only when every queued buffer
            # has actually finished playing.
            for i in range(BUFFER_COUNT):
                if written[i]:
                    if not wait_done(headers[i]):
                        return False
            return True
        finally:
            try:
                winmm.waveOutReset(wave)
                for header in headers:
                    winmm.waveOutUnprepareHeader(
                        wave, ctypes.byref(header), ctypes.sizeof(header))
                winmm.waveOutClose(wave)
            except Exception:
                pass
            try:
                kernel32.CloseHandle(event)
                kernel32.CloseHandle(drive)
            except Exception:
                pass

    def _scale(self, pcm):
        """Apply software volume / mute to 16-bit stereo PCM bytes."""
        gain = 0.0 if self.muted else (self.volume / 100.0)
        if gain >= 0.999:
            return pcm
        count = len(pcm) // 2
        samples = struct.unpack("<%dh" % count, pcm[:count * 2])
        scaled = [max(-32768, min(32767, int(s * gain))) for s in samples]
        return struct.pack("<%dh" % count, *scaled)
