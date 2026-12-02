"""카드 → 1080×1920 세로 영상(무음, 자막은 카드 글자). 음원·유료 서비스를 쓰지 않는다."""
from __future__ import annotations
import subprocess
from pathlib import Path


def build(cards: list[Path], out: Path, total: float = 24.0, fade: float = 0.5) -> Path:
    import imageio_ffmpeg
    n = len(cards)
    first = 3.0
    rest = (total - first + fade * (n - 1)) / (n - 1)
    durs = [first] + [rest] * (n - 1)
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error"]
    for c, d in zip(cards, durs):
        cmd += ["-loop", "1", "-framerate", "30", "-t", f"{d:.3f}", "-i", str(c)]
    cmd += ["-f", "lavfi", "-t", f"{total}", "-i", "anullsrc=r=44100:cl=stereo"]
    fl = [f"[{i}:v]split[a{i}][b{i}];[a{i}]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=40:3[c{i}];"
          f"[b{i}]scale=1080:1350[d{i}];[c{i}][d{i}]overlay=0:'285+24*max(0,1-t/0.5)':shortest=1,setsar=1,format=yuv420p[v{i}]" for i in range(n)]
    prev, off = "v0", 0.0
    for i in range(1, n):
        off += durs[i - 1] - fade
        fl.append(f"[{prev}][v{i}]xfade=transition=slideleft:duration={fade}:offset={off:.3f}[x{i}]")
        prev = f"x{i}"
    fl.append(f"[{prev}]scale=in_range=pc:out_range=tv,format=yuv420p[out]")
    cmd += ["-filter_complex", ";".join(fl), "-map", "[out]", "-map", f"{n}:a", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-r", "30", "-c:a", "aac", "-t", f"{total}", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True, timeout=600)
    return out
