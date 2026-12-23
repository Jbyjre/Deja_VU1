# Low-latency camera (optional, needs go2rtc)

The camera normally uses **MJPEG**, which is a stream of still pictures that Deja Vu1 passes on. It works everywhere and needs nothing
installed, but over Wi-Fi the picture can slowly fall behind.

**WebRTC** is what video calls use, and it has almost no delay. Every browser can play it, but the printer's camera can't send it, so
something has to translate. **[go2rtc](https://github.com/AlexxIT/go2rtc)** does that, and it's free and open source.

It's a separate program that you download and keep running yourself. Deja Vu1 never installs or downloads it, and works the same
without it. If go2rtc isn't running or can't connect, the camera goes back to MJPEG by itself and says so on the picture.

## What you'll see

A small label on the picture tells you which feed is on:

| Label | Meaning |
|---|---|
| **Low latency · WebRTC** | The video comes from go2rtc, with almost no delay. |
| **MJPEG** | The normal feed. If WebRTC was tried and didn't work, a line under the picture says why, for example *"go2rtc has no stream called "u1""*. |
| **Connecting…** | It's trying WebRTC, and gives up after a few seconds. |

If the WebRTC connection drops later, it switches to MJPEG on its own, and **Reconnect** tries again.

## Setting it up

1. **Install go2rtc** on a computer on the same network as the printer. A Raspberry Pi is fine. Its own instructions have a download for
   each system, a Docker image and a Home Assistant add-on: [go2rtc: Binary](https://github.com/AlexxIT/go2rtc#go2rtc-binary).
2. **Tell go2rtc about the camera.** Printer cameras send MJPEG and WebRTC can't carry that, so go2rtc turns it into H.264 with FFmpeg.
   Add a stream in its `go2rtc.yaml`, or on its web page at `http://<that computer>:1984`. You can choose the name, which is `u1` here:

   ```yaml
   streams:
     u1: ffmpeg:http://192.168.1.50/webcam/?action=stream#video=h264
   ```

   Use your camera's own MJPEG address, the same one you gave Deja Vu1. You need **FFmpeg** for this. It's already in go2rtc's Docker image
   and Home Assistant add-on, but if you took the plain download you have to install it as well.
3. **Check it in go2rtc first.** Open `http://<that computer>:1984`, find `u1` and play it. If it doesn't play there, it won't play in
   Deja Vu1.
4. **Turn it on in Deja Vu1.** Under **Settings › Advanced › Optional extras**, switch on **Low-latency camera**. Then open **Low-latency
   camera** under the camera picture, enter go2rtc's address (like `http://192.168.1.60:1984`) and the stream name (`u1`), and save.

## How it works, if you're curious

The browser makes a WebRTC "offer" with its own `RTCPeerConnection`, so no extra code is loaded. It sends that to Deja Vu1, which passes
it on to go2rtc and returns the answer. I took the call from go2rtc's source
([`internal/webrtc/server.go`](https://github.com/AlexxIT/go2rtc/blob/master/internal/webrtc/server.go), `outputWebRTC`):

  ```
  POST http://<go2rtc>:1984/api/webrtc?src=u1
  Content-Type: application/json
  {"type": "offer", "sdp": "v=0…"}   →   {"type": "answer", "sdp": "v=0…"}
  ```

Because Deja Vu1 makes this call, go2rtc needs no special cross-site ("CORS") setting.

After that the video goes **straight from go2rtc to the browser**, over go2rtc's WebRTC port **8555** (TCP and UDP, see
[its WebRTC notes](https://github.com/AlexxIT/go2rtc/blob/master/internal/webrtc/README.md)). So it works on your home network. When
you're away and come in through the [Cloudflare Tunnel](remote-access.md), the offer still gets through but the video usually can't, and
you get MJPEG instead.

## Security

go2rtc's own README warns that its ports (1984, 8554 and 8555) are open to your whole home network without a password. Anyone on your
Wi-Fi can watch the camera through it, so only run it on a network you trust, and see its README for the password options. If you give its
API a username and password (go2rtc's `api:` `username` / `password`), put them in the address you enter here, like
`http://user:password@192.168.1.50:1984`. Deja Vu1 sends them as HTTP Basic auth, which is what go2rtc's `internal/api/api.go` checks, and
hides the password afterwards.

## What has been tested

I've used it with a real go2rtc install, but didn't write down any figures.

The automated tests run Deja Vu1's side against a small fake go2rtc that behaves like the call above (`tests/test_webrtc_camera.py`). It
also refuses, goes offline, doesn't have the stream and answers nonsense. The browser side ran in headless Chromium with a second page
playing go2rtc's part. Real WebRTC video played, the label said "Low latency · WebRTC", and when the other page went away the picture
switched to MJPEG by itself.
