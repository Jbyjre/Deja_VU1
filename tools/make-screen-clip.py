"""Turn a video into a clip the printer's screen can play (Settings, This printer,
Play clip), for filming it.

    python3 tools/make-screen-clip.py my-video.mp4 [--fps 15] [--seconds 60] [--out screen-clip.dvc]

The 480x320 screen has no video decoder, so the clip is a run of still pictures
(onprinter/dvscreen/clip.py): shrunk to fit, with black bars if the shape
differs, at 15 a second. Thirty seconds take a few megabytes for flat graphics
and tens of megabytes for filmed footage. Needs ffmpeg on this computer.

Copy the file to the printer with the command this prints (it asks for the Root
Access password), then press Play clip. A touch stops it.
"""

import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "onprinter"))
from dvscreen import clip

W, H = 480, 320


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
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
