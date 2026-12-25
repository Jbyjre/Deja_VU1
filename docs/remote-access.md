# On your phone away from home

Deja Vu1 has **no login**, so anyone who can reach it can use its controls. Pairing a device doesn't change that. Please don't forward
port 8000 from your router to the internet. This page shows two safe ways to do it.

Either way, the computer that runs Deja Vu1 has to stay awake at home, on the same network as the printer. What you're setting up is
only the part between your phone and that computer.

## Recommended: a private Tailscale connection

Tailscale is a VPN, which means it gives the devices you approve a private network across the internet. It's free for personal use.
You install it yourself, because it doesn't come with Deja Vu1.

1. Install [Tailscale](https://tailscale.com/download) on the computer that runs Deja Vu1 and on your phone. Sign both in to **the
   same** Tailscale account and connect.
2. On that computer, open Deja Vu1 at `http://localhost:8000`, go to **Settings › Phone & away** and press **Turn on Away from
   home**.
3. The first time, Tailscale may want you to switch on HTTPS for your account. The card then shows a **Switch on HTTPS in Tailscale**
   button. Sign in, press Enable and come back, and the card notices.
4. The card now shows a private `https://<computer>.<tailnet>.ts.net` address and a code. With Tailscale connected on the phone,
   point its camera at the code. Deja Vu1 opens and pairs. **More → Install app** puts it on the home screen, and because this is an
   https address, Chrome installs it without any extra setting.
5. To test it, turn the phone's Wi-Fi off, leave Tailscale connected and open the app on mobile data.

Before you go out, leave the computer awake with a page of Deja Vu1 open on it. Deja Vu1 stops 5 minutes after its last page closes,
unless something is printing, and a phone can't start it again from outside. On a computer that should always have it running, start it
with `DEJAVU_IDLE_MINUTES=0` ([as on a Raspberry Pi](getting-started.md#on-a-raspberry-pi-without-a-screen)).

The button runs Tailscale's own command, `tailscale serve --bg --yes http://127.0.0.1:8000`, which shares Deja Vu1 with your Tailscale
devices and nobody else (**Serve**). It doesn't use **Funnel**, Tailscale's public sharing, because that would put an app without a login
on the internet. You can only switch sharing on or off from the computer itself (`localhost`), not from a phone or through the shared
address. **Stop sharing** runs `tailscale serve --https=443 off`.

Only devices your Tailscale access policy allows can reach the address, so limit that policy to people who may control your printers.
A phone that comes in through Tailscale doesn't count as "this computer", because Tailscale passes on the address the phone asked for.
That means the optional device lock still works.

If you'd rather do it by hand, run `tailscale serve --bg http://127.0.0.1:8000` in Terminal (Mac or Linux) or PowerShell (Windows),
follow the HTTPS link if it prints one, and open the `https://…ts.net` address it shows. `tailscale serve status` checks it and
`tailscale serve --https=443 off` stops it. [Tailscale's reference for Serve](https://tailscale.com/docs/reference/tailscale-cli/serve).

On Linux, Tailscale may refuse a normal user. It then tells you to run `sudo tailscale set --operator=$USER` once, and the card shows
that message.

A phone with Tailscale connected can also open `http://<the computer's 100.x.y.z address>:8000` without https. The card lists that
address under "Without https". It works, but Chrome can't install a plain http address as an app.

Deja Vu1 already allows `.ts.net` names. HTTPS certificates can put the device's name in public certificate records, so give the
computer a neutral name if that bothers you. [Tailscale's page about HTTPS](https://tailscale.com/docs/how-to/set-up-https-certificates).

## Your printer on another network

Snapmaker's own app and Snapmaker Orca connect to a U1 in one of two ways
([Snapmaker Orca quick start](https://wiki.snapmaker.com/en/snapmaker_orca/qsg), checked 2 November 2026). In **Cloud mode** "the
printer and computer are not required to be on the same local area network". The printer keeps a connection open to Snapmaker's servers
(MQTTS, port 8883), and the app reaches it through them with your Snapmaker account. You can see the same design in the printer's
software, where Moonraker talks to a local MQTT broker and a separate Snapmaker program handles the cloud and the link mode
(u1-moonraker `components/client_manager.py`, "cloud" or "lan"). In **LAN mode** the app and the printer have to share a network.

Deja Vu1 has no cloud and no account. Snapmaker's cloud protocol isn't published, so it doesn't use that either. It reaches the printer
over networks you control, and there are three ways to do that:

1. **Keep Deja Vu1 at home with the printer** and open it from anywhere with Tailscale, as above. It's the same idea as Snapmaker's
   cloud, because the side at home connects out and nothing at home is opened to the internet.
2. With a second router, a mesh system or an extender at home, use **Printer › All printers**. After a first search it offers
   **Look further**, which tries the address ranges home routers often use, as well as every network this computer is on. You can also
   type the printer's address, as long as your routers pass traffic between their networks.
3. With Deja Vu1 somewhere else, install Tailscale on any computer that stays at home and let it share its home network with your
   tailnet (your private Tailscale network). That's called a subnet router: run `tailscale set --advertise-routes=192.168.1.0/24` with
   your own range, then approve the route in Tailscale's admin console. **Look further** reads your tailnet
   (`tailscale status --json`) and tries the shared ranges and every Tailscale device that's online. Windows, phones and the Mac app use
   shared routes by themselves. On Linux, run `tailscale set --accept-routes` on the computer with Deja Vu1. It finds a printer that's on
   Tailscale itself (the Extended Firmware, below) the same way.

Home routers sometimes give a device a new address. Deja Vu1 remembers the serial number a U1 reports (from Moonraker's
`machine.system_info`, and also in its mDNS announcement). If a saved printer hasn't answered for 90 seconds, the app looks for that
serial number in the same places as Look further, at most once every 10 minutes. When the same printer answers somewhere else, it
switches to the new address and tells you. If a printer has no serial number, it doesn't guess.

## The printer from anywhere (Extended Firmware)

Usually the printer and the computer stay at home and only the phone travels. If you'd rather run Deja Vu1 on a computer somewhere else,
the community Extended Firmware can put the **printer itself** on your Tailscale network. It's under firmware-config → Remote Access →
VPN Provider → Tailscale (see its own
[VPN guide](https://github.com/paxx12-snapmaker-u1/SnapmakerU1-Extended-Firmware/blob/main/docs/vpn.md)). Its Moonraker trusts Tailscale
addresses (`100.64.0.0/10`), so you add the printer in Deja Vu1 by its Tailscale address, for example `100.95.6.132`, and the app adds
`:7125`. That firmware calls its VPN experimental and warns that it uses extra processor time and memory, which may affect prints, so
follow its advice.

## Alternative: Cloudflare Tunnel with Access

A tunnel carries browser traffic to your computer without opening a port on your router. **A tunnel alone is not a login**, so set up
Cloudflare Access before anyone can reach the address. You need your own domain and a Cloudflare setup for this, and it's worth checking
what those cost first.

1. In Cloudflare Zero Trust, create a **self-hosted Access application** for the address you want, such as `printer.example.com`. Add an
   Allow policy for only your own email or the people you approve, and pick a login method. Don't use a Bypass policy.
   [Cloudflare's steps for Access](https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/self-hosted-public-app/).
2. Follow [Cloudflare's Tunnel setup](https://developers.cloudflare.com/tunnel/get-started/) to install its connector on the computer
   that runs Deja Vu1. Set the service for that address to `http://localhost:8000`, leave the HTTP Host Header override empty, and use
   **Protect with Access** if you see it.
3. Restart Deja Vu1 with your address in its list of allowed names. On a Mac or Linux, run this from the Deja Vu1 folder:

   ```sh
   DEJAVU_ALLOWED_HOSTS=printer.example.com python3 start.py
   ```

   On Windows, open **Command Prompt** in the folder:

   ```bat
   set "DEJAVU_ALLOWED_HOSTS=printer.example.com"
   py -3 start.py
   ```

   Put your own address there. `DEJAVU_ALLOWED_HOSTS` only allows the address. It isn't a password and doesn't check who's visiting. You
   can list several with commas between them.
4. Start the tunnel. Then, in a private window on another network, check that Cloudflare asks for a login **before any of Deja Vu1
   appears**, and that an account you didn't approve can't get in. If either check fails, stop using the tunnel.
5. Open your address on the phone, sign in and add it to the home screen. The computer, Deja Vu1 and the connector all have to keep
   running.

The app also checks where browser requests come from and won't open inside another website. Those checks stay on behind a tunnel, but they
don't replace Access.

## If it doesn't connect

- If it doesn't work at home yet, sort that out first with [getting started](getting-started.md).
- "Refused" or 421 means the address isn't on the allowed list. Check the spelling, and restart after you change it.
- If live updates can't open a WebSocket (a connection that stays open for new readings), the app asks for updates again and again
  instead.
- Snapshots from the printer's own camera go through Deja Vu1. If you've set up a separate camera stream by hand, the computer at home
  has to be able to reach that one too.
- I can't promise how fast it will be. That depends on your connection, sleep settings, the provider and the printer.

I checked these steps against the app and the official documentation. I haven't run either setup from start to end with a real phone and a
U1 for this page.
