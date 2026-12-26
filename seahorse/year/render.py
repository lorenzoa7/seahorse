"""Makes the file of the film: the frames in parts, one process for each part, then the sound.

`python -m seahorse.year.render script.json film.mp4` renders a checked script.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .. import config, i18n
from .studio import START

MAX_MB = 45  # a bot sends files of 50 MB at most
LONGEST = 90  # seconds


def _ffmpeg() -> str:
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        return get_ffmpeg_exe()
    except (ImportError, RuntimeError):
        return "ffmpeg"


def words(year: int) -> dict:
    """The few texts that every film has, in the language of the user."""
    from .draw import missing
    name = config.USER_NAME.strip()
    if missing(name):  # letters that the font does not have: the film goes without the name
        name = ""
    def said(key, **values):
        return re.sub(r"\s*,\s*(?=\.|$)", "", i18n.t(key, name=name, **values))
    return {"opening": said("year.opening"), "goodbye": said("year.goodbye", year=year + 1), "missed": i18n.t("year.missed"),
            "months": i18n.words("year.months"), "span": i18n.t("year.span")}


def _yuv(px) -> bytes:
    """The frame as YUV 4:2:0, BT.709: a third of the memory of RGBA in the queues of the encoder."""
    import numpy as np
    r, g, b = (px[...,i].astype(np.int32) for i in range(3))
    y = (11966*r + 40254*g + 4064*b + (16<<16) + 32768)>>16
    r, g, b = ((c[::2,::2]+c[1::2,::2]+c[::2,1::2]+c[1::2,1::2]) for c in (r,g,b))
    u = (-6596*r-22189*g + 28784*b + (128<<18) + 131072)>>18; v = (28784*r-26145*g-2639*b + (128<<18) + 131072)>>18
    return b"".join(p.astype(np.uint8).tobytes() for p in (y,u,v))


def _part(job: str, first: int, last: int, out: str) -> None:
    """The frames of one part. It runs in its own process: Skia and the encoder share one core."""
    from .film import FPS, Film, Painter
    data = json.loads(Path(job).read_text(encoding="utf-8")); painter = Painter(Film(data["script"], data["words"]), data["wide"], data["blur"])
    ffmpeg = subprocess.Popen([_ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{painter.wide}x{painter.high}", "-r", str(FPS), "-i", "-",
                               "-c:v", "libx264", "-preset", "faster", "-x264-params", "rc-lookahead=8:ref=2:bframes=2", "-crf", "19", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
                               "-color_trc", "bt709", "-threads", "1", out], stdin=subprocess.PIPE)
    for i in range(first, last):
        ffmpeg.stdin.write(_yuv(painter.at(i / FPS)))
    ffmpeg.stdin.close()
    if ffmpeg.wait():
        raise RuntimeError("ffmpeg could not write a part of the film")


def render(script: dict, out: Path, wide: int = 1080, blur: int = 8, cores: int = 0, texts: dict | None = None) -> Path:
    from . import score
    from .film import FPS, Film
    texts = texts or words(script["year"]); film = Film(script, texts); cores = cores or os.cpu_count() or 1; frames = round(film.total * FPS)
    with tempfile.TemporaryDirectory() as folder:
        job = Path(folder, "job.json"); job.write_text(json.dumps({"script": script, "words": texts, "wide": wide, "blur": blur}), encoding="utf-8")
        parts = cores * 4 if cores > 1 else 1; edges = [frames * i // parts for i in range(parts + 1)]; names = [str(Path(folder, f"{i:03d}.mp4")) for i in range(parts)]
        waiting, running = [[sys.executable, "-c", START, str(config.CODE.parent), "--part", str(job), str(a), str(b), n] for a, b, n in zip(edges, edges[1:], names)], []
        while waiting or running:
            while waiting and len(running) < cores:
                running.append(subprocess.Popen(waiting.pop(0), cwd=folder))
            if running.pop(0).wait():
                for process in running:
                    process.kill()
                if wide > 720:  # maybe no memory left: a smaller film needs half of it
                    return render(script, out, 720, blur, 1, texts)
                raise RuntimeError("a part of the film failed")
        Path(folder, "list.txt").write_text("".join(f"file '{n}'\n" for n in names)); score.write(film, Path(folder, "sound.wav"))
        subprocess.run([_ffmpeg(), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(Path(folder, "list.txt")), "-i", str(Path(folder, "sound.wav")), "-c:v", "copy",
                        "-af", "loudnorm=I=-14:TP=-1:LRA=9", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", str(film.total), str(out)], check=True)
    if out.stat().st_size > MAX_MB * 1e6 and wide > 720:
        return render(script, out, 720, blur, cores, texts)
    return out


def tried(script: dict) -> list[str]:
    from .film import Film, proof
    texts = words(script["year"]); seconds = Film(script, texts).total
    long = [f"The film lasts {seconds:.0f} seconds, and the longest is {LONGEST}. Cut the weakest scene, or the texts that only prepare."]
    return long * (seconds > LONGEST) + proof(script, texts)


if __name__ == "__main__":
    if sys.argv[1] == "--ready":
        from . import film, score  # noqa: F401 - all that a film needs
        subprocess.run([_ffmpeg(), "-version"], check=True, capture_output=True)
        print("ready")
    elif sys.argv[1] == "--try":
        print(json.dumps(tried(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")))))
        sys.exit()
    elif sys.argv[1] == "--part":
        _part(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])
    else:
        print(render(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), Path(sys.argv[2])))
