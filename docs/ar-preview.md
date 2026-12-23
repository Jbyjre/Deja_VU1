# View on your desk (AR)

Open an STL or 3MF file in **Files** on a phone that supports it, and tap **View on your desk**. The phone's camera opens, you point it at
a table and tap to put the model there **at its real printed size**. That way you can see how big a print will be before you spend hours
on it.

## Where it works

It uses **WebXR**, the AR that's built into some browsers, and its "hit test" feature, which finds flat surfaces.

- **Android:** it works in Chrome and other WebXR browsers, on phones that support Google's AR (ARCore).
  [Google's list of phones](https://developers.google.com/ar/devices).
- **iPhone and iPad:** it doesn't work. Safari has no WebXR AR, and nothing else does the same without an extra app.
- **Computers:** it doesn't work, since there's no camera AR.

It also needs a secure address. The WebXR standard marks `navigator.xr` as `[SecureContext]`
([WebXR spec source](https://github.com/immersive-web/webxr/blob/main/index.bs)), so browsers only allow it on `https://` or on the
computer that runs Deja Vu1. At home your phone uses plain `http://`, and AR won't start there. Through the
[Cloudflare Tunnel](remote-access.md) the address is `https://`, so it can.

You don't have to switch anything on. The button shows up when the browser says it can do AR, and everywhere else the file page tells you
in one line why it isn't there.

## How it works

It uses the same shape the 3D viewer already read from the file (`DV3D.parseModel` in `frontend/viewer3d.js`), so nothing is uploaded or
converted. Printer files are in millimetres with Z pointing up, while AR uses metres with Y pointing up. `frontend/ar.js` converts between
them and stands the model on its base, centred where you tap.

It asks the browser for an `immersive-ar` session ([WebXR AR module](https://github.com/immersive-web/webxr-ar-module/blob/main/index.bs))
with the `hit-test` feature ([hit test module](https://github.com/immersive-web/hit-test/blob/main/index.bs)) and, if it can have it,
`dom-overlay` ([DOM overlays module](https://github.com/immersive-web/dom-overlays/blob/main/index.bs)) for the glass bar at the bottom with
the status and **Done**. A white ring shows where the model will land. Tap to place it, and tap again to move it. It's drawn with plain
WebGL, without a 3D library.

## What has been tested

In headless Chromium without AR, the button stays hidden and the explanation shows, with no page errors. The AR module can be switched
off.

For the AR itself I used a stand-in for a phone's WebXR inside the page. The session asks for `hit-test` and `dom-overlay`, the ring and
then the model are drawn (the pixels were checked), the placed size reads 3.0 × 4.0 × 2.5 cm for the 30 × 40 × 25 mm sample bracket, and
**Done** ends it cleanly. That ran at computer and phone sizes, with touch. I still want to record a run on a real Android phone.
