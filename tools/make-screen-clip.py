"""
Turn a video into a clip the printer's screen can play (Settings, This printer, Play clip), for filming it.

    python3 tools/make-screen-clip.py my-video.mp4 [--fps 15] [--seconds 60] [--out screen-clip.dvc]

The screen is 480x320 and has no video decoder, so the video is shrunk to fit (black bars if its shape differs), cut to 15
pictures a second and stored as pictures (onprinter/dvscreen/clip.py). It needs ffmpeg on this computer. The file for a
30 second clip is a few megabytes for flat graphics and tens of megabytes for filmed footage; the tool says which.

Put the file on the printer with the command the tool prints (the printer's Root Access password asks), then press Play
clip. A touch stops the clip. Standard library only; the printer never runs this.
"""

import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "onprinter"))
from dvscreen import clip   # noqa: E402

W, H = 480, 320


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("video")
    ap.add_argument(
        "--fps", type=int, default=15, help="pictures a second (the screen keeps up with about 15)"
    )
    ap.add_argument("--seconds", type=float, default=60.0, help="stop after this long")
    ap.add_argument("--out", default=clip.NAME)
    a = ap.parse_args()
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg is not installed here. Install it (ffmpeg.org) and run this again.")
    if not os.path.isfile(a.video):
        sys.exit("No such file: " + a.video)
    fps = max(1, min(30, a.fps))
    cmd = [
        "ffmpeg", "-loglevel", "error", "-i", a.video, "-t",
        "%g" % a.seconds, "-vf",
        "fps=%d,scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2:black"
        % (fps, W, H, W, H), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    packer, size = clip.Packer(W, H, fps), W * H * 3
    while True:
        raw = proc.stdout.read(size)
        while raw and len(raw) < size:
            more = proc.stdout.read(size - len(raw))
            if not more:
                break
            raw += more
        if len(raw) < size:
            break
        packer.add(raw)
    proc.wait()
    if not packer.blobs:
        sys.exit("ffmpeg gave no pictures from that file.")
    data = packer.data()
    with open(a.out, "wb") as fh:
        fh.write(data)
    print("%d pictures, %.1f seconds, %.1f MB -> %s" %
          (len(packer.blobs), len(packer.blobs) / float(fps), len(data) / 1e6, a.out))
    if len(data) > 60e6:
        print(
            "That is large for the printer's storage: lower --fps or --seconds, or use plainer "
            "footage."
        )
    print("Put it on the printer (replace PRINTER with its address):")
    print("  scp %s root@PRINTER:/home/lava/printer_data/config/dejavu1/%s" % (a.out, clip.NAME))


if __name__ == "__main__":
    main()
