#!/usr/bin/env python3
"""What the site needs to know about its audio files (audio/*.m4b narrations,
podcasts/*.m4a): duration, chapters, and whether a browser can stream them.

build_pages.py calls probe() for every audio file, so the player on a landing
page shows the real duration and the chapter list without anything to maintain
by hand. Pure Python: no ffmpeg needed to build the site.

    probe(path) -> {"duration": seconds, "chapters": [{"start": s, "title": t}],
                    "streamable": True/False, "why": "..."}

"Streamable" means the file's index (the MP4 'moov' box) sits BEFORE the audio
data and the file is not fragmented (DASH). Only then can a browser start
playing at once, show the duration and seek anywhere. ffmpeg and NotebookLM
often write files that are not; --fix repairs them without re-encoding.

Run it directly:

    python3 audiometa.py          # report on every audio file of the site
    python3 audiometa.py --fix    # rewrite the non-streamable ones (lossless, needs ffmpeg)
"""

import os
import re
import shutil
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIRS = ("audio", "podcasts")
MP4_EXT = (".m4a", ".m4b", ".mp4")
CONTAINERS = {b"moov", b"udta", b"mvex", b"trak", b"mdia"}


def _boxes(buf, start=0, end=None):
    """(type, payload_start, payload_end) for each box in buf[start:end]."""
    end = len(buf) if end is None else end
    pos = start
    while pos + 8 <= end:
        size, kind = struct.unpack(">I4s", buf[pos:pos + 8])
        head = 8
        if size == 1:
            size = struct.unpack(">Q", buf[pos + 8:pos + 16])[0]
            head = 16
        elif size == 0:
            size = end - pos
        if size < head or pos + size > end:
            return
        yield kind, pos + head, pos + size
        pos += size


def _find(buf, path, start=0, end=None):
    """Payload (start, end) of the first box at a path like (b"udta", b"chpl")."""
    for kind, a, b in _boxes(buf, start, end):
        if kind == path[0]:
            return (a, b) if len(path) == 1 else _find(buf, path[1:], a, b)
    return None


def probe(path):
    """Duration, chapters and streamability of an MP4 audio file; {} for anything else."""
    if not path.lower().endswith(MP4_EXT) or not os.path.exists(path):
        return {}
    order, moov = [], None
    try:
        with open(path, "rb") as f:
            size, pos = os.path.getsize(path), 0
            while pos + 8 <= size:
                f.seek(pos)
                n, kind = struct.unpack(">I4s", f.read(8))
                if n == 1:
                    n = struct.unpack(">Q", f.read(8))[0]
                elif n == 0:
                    n = size - pos
                if n < 8:
                    break
                order.append(kind)
                if kind == b"moov" and moov is None:
                    f.seek(pos)
                    moov = f.read(n)[8:]
                pos += n
    except (OSError, struct.error):
        return {}
    if moov is None:
        return {}
    out = {"duration": 0.0, "chapters": []}

    box = _find(moov, (b"mvhd",))
    if box:
        a = box[0]
        if moov[a] == 1:
            scale, dur = struct.unpack(">IQ", moov[a + 20:a + 32])
        else:
            scale, dur = struct.unpack(">II", moov[a + 12:a + 20])
        if scale and dur:
            out["duration"] = dur / scale
        elif scale:   # fragmented file: the duration lives in mvex/mehd
            mehd = _find(moov, (b"mvex", b"mehd"))
            if mehd:
                m = mehd[0]
                frag = struct.unpack(">Q", moov[m + 4:m + 12])[0] if moov[m] == 1 \
                    else struct.unpack(">I", moov[m + 4:m + 8])[0]
                out["duration"] = frag / scale

    box = _find(moov, (b"udta", b"chpl"))   # Nero chapters, written by ffmpeg and m4b tools
    if box:
        a, b = box
        p = a + 4 + (4 if moov[a] else 0)
        if p < b:
            count, p = moov[p], p + 1
            for _ in range(count):
                if p + 9 > b:
                    break
                start = struct.unpack(">q", moov[p:p + 8])[0] / 1e7
                n = moov[p + 8]
                title = moov[p + 9:p + 9 + n].decode("utf-8", "replace")
                out["chapters"].append({"start": round(start, 3), "title": tidy(title)})
                p += 9 + n

    fragmented = b"moof" in order
    late = b"mdat" in order and order.index(b"moov") > order.index(b"mdat")
    out["streamable"] = not (fragmented or late)
    out["why"] = ("fragmented (DASH) file: no duration or seeking in some browsers" if fragmented
                  else "index at the end of the file: slow to start" if late else "")
    return out


def tidy(title):
    """'SECTION 2  Organizational Approaches' / '2 From the…' -> '2. Organizational…'."""
    t = re.sub(r"\s+", " ", title).strip()
    m = re.match(r"(?i)^(?:section|chapter|part)?\s*(\d{1,2}(?:\.\d{1,2})*)[.:]?\s+(\S.*)$", t)
    return f"{m.group(1)}. {m.group(2)}" if m else t


def clock(seconds):
    """3768.6 -> '1:02:49' ; 194.8 -> '3:15'."""
    s = int(round(seconds))
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def human(seconds):
    """3768.6 -> '1 h 3 min' ; 2931 -> '49 min'."""
    m = max(1, int(round(seconds / 60)))
    return f"{m // 60} h {m % 60} min" if m >= 60 and m % 60 else f"{m // 60} h" if m >= 60 else f"{m} min"


def iso8601(seconds):
    """3768.6 -> 'PT1H2M49S' (schema.org duration)."""
    s = int(round(seconds))
    return "PT" + (f"{s // 3600}H" if s >= 3600 else "") + (f"{s % 3600 // 60}M" if s >= 60 else "") + f"{s % 60}S"


def site_files():
    for d in AUDIO_DIRS:
        full = os.path.join(ROOT, d)
        if os.path.isdir(full):
            for name in sorted(os.listdir(full)):
                if name.lower().endswith(MP4_EXT):
                    yield f"{d}/{name}"


def fix(rel):
    """Rewrite a file so that browsers can stream it: same audio, bit for bit
    (-c copy), chapters and tags kept, index moved to the front."""
    src = os.path.join(ROOT, rel)
    tmp = os.path.splitext(src)[0] + ".streamable-tmp.m4a"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", src, "-map", "0:a", "-map_chapters", "0",
           "-map_metadata", "0", "-c", "copy", "-movflags", "+faststart", "-f", "ipod", tmp]
    try:
        subprocess.run(cmd, check=True)
        if not probe(tmp).get("streamable"):
            raise RuntimeError("ffmpeg output is still not streamable")
        with open(tmp, "rb") as a, open(src, "r+b") as b:   # overwrite in place: keeps the URL
            shutil.copyfileobj(a, b)
            b.truncate()
        return True
    except (OSError, subprocess.CalledProcessError, RuntimeError) as err:
        print(f"    could not fix {rel}: {err}")
        return False
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def main():
    do_fix = "--fix" in sys.argv[1:]
    bad = 0
    for rel in site_files():
        info = probe(os.path.join(ROOT, rel))
        mb = os.path.getsize(os.path.join(ROOT, rel)) / 1e6
        if not info:
            print(f"?   {rel}: not a readable MP4 file")
            continue
        ok = info["streamable"]
        if not ok and do_fix and shutil.which("ffmpeg"):
            print(f"... {rel}: {info['why']} -> rewriting")
            if fix(rel):
                info = probe(os.path.join(ROOT, rel))
                ok = info["streamable"]
        bad += not ok
        print(f"{'ok ' if ok else 'BAD'} {rel}: {clock(info['duration'])} · {mb:.1f} MB · "
              f"{len(info['chapters'])} chapters" + ("" if ok else f" · {info['why']}"))
        if mb >= 95:
            print(f"    WARNING: {mb:.0f} MB, at the 100 MB limit of GitHub (see DEPLOYMENT.md, section 4)")
    if bad and not do_fix:
        print(f"\n{bad} file(s) will play badly in browsers. Fix them (lossless) with:  python3 audiometa.py --fix")
    elif bad and not shutil.which("ffmpeg"):
        print("\nffmpeg not found: install it to use --fix")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
