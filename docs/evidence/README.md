# Evidence

Deja Vu1 runs on a real Snapmaker U1. These pictures come from that printer, and the print totals below come
from its own history. What has run where is written up in [What has been tested](../testing.md). The 3D viewer's timings are in [the native Slicer's validation](../native-studio-validation.md).

## The printer

![The Snapmaker U1, with a tool head over the bed](../img/u1/printer.jpg)

![The four tool heads of the same U1, seen from above](../img/u1/heads.jpg)

## Deja Vu1 talking to it

![Deja Vu1's Printer page connected to the U1: live head position, temperatures and the printer's own camera](../img/u1/app-connected.jpg)

![A head on the U1 moving while the laptop beside it runs Deja Vu1](../img/u1/moving.jpg)

![A print on the U1, seen through the printer's own camera](../img/u1/camera.jpg)

The print in this frame is a two-colour duck from The Duck Vault on MakerWorld.

## The new screen on the printer

![Deja Vu1's screen on the U1: a live drawing of the printer, the time, the four heads and Start a print](../img/u1/screen.jpg)

![Snapmaker's Toolhead Swapping Anomaly video playing on the U1's own screen, with Pause, 10 seconds back and forward, and Close](../img/u1/screen-video.jpg)

## What the AI looked at

![A frame from the U1's camera of the same duck: a thin loose strand of filament hangs down its front](../img/u1/strand.jpg)

An AI connected to Deja Vu1 read this frame and wrote: "A thin loose strand of filament arcs across the top of the duck
print." It called it a cosmetic flaw, and the print finished fine. The frame comes from the print's own time-lapse, checked afterwards.

## The colour checker

A Raspberry Pi Pico W and an AS7341 colour sensor in a printed holder that hangs on the U1.
[How to build it](../colour-checker.md).

![Wiring the sensor into its printed case](../img/u1/checker-build.jpg)

![Hooking the holder onto the side of the U1](../img/u1/checker-on-printer.jpg)

![The sensor lit inside the printed case](../img/u1/checker-lit.jpg)

![Deja Vu1 on the laptop showing the colour the sensor reads: red](../img/u1/checker-reading.jpg)

## The printer's own print history

Between 31 October and 5 December 2026 the history on this U1 holds 21 print jobs.

| What happened | Jobs |
| --- | --- |
| Finished | 10 (72 hours of printing, about 1 kg of filament) |
| Cancelled | 10 |
| Stopped when the printer's software shut down | 1 |

16 of the 21 used more than one colour, and 8 of those finished.

## The files beside this page

The `.json` files in this folder are saved results from engine runs and browser checks. They are
described where they are used: [the Slicer's validation](../slicer-workspace-validation.md) and
[What has been tested](../testing.md). The 3D viewer's timings are in [the native Slicer's validation](../native-studio-validation.md).
