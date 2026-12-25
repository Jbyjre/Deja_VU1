# Deja Vu1 on a Mac

For a MacBook, Mac mini, iMac, Mac Studio or Mac Pro, with an Apple chip or an Intel one, on macOS 11 Big Sur or newer. Installing
takes about two minutes and needs no password.

## Before you start

1. **Turn the printer on.** It can keep its normal firmware, and nothing gets installed on it.
2. **Put the Mac and the printer on the same home network.** Deja Vu1 talks to the U1 directly, so both have to be on the same
   router. On the printer's screen, **Settings › Wi-Fi** shows the network it's on and its address, such as `192.168.1.50`. On the
   Mac, click the Wi-Fi symbol at the top of the screen.
   - The U1 only joins 2.4 GHz Wi-Fi. The Mac may use the 5 GHz name of the same router (`Home` and `Home-5G`, say) or a cable.
   - A guest network doesn't work, because routers keep guests away from the other devices.
3. **Pause a VPN** if you use one. You can switch it on again once the printer is connected and see whether it still works.

## Install it

1. Press **Command + Space**, type `Terminal` and press **Return**. A window for typing commands opens.
2. Copy this line, click in that window, press **Command + V** and then **Return**:

   ```bash
   curl -fsSL https://deja-vu1.pages.dev/install.sh | sh
   ```

   If macOS says **Possible malware, Paste blocked**, press **Paste Anyway**. It says that about any command copied from a web page
   when you rarely use Terminal. You can [read the script](../frontend/install.sh) first.
3. Wait for **Deja Vu1 is ready and fully working**. Your browser opens with the setup, and you can quit Terminal.

It makes a `Deja_VU1` folder in your home folder and puts **Deja Vu1** in Applications. If the Mac has no Python 3.8 or newer, it
downloads a copy (30 MB) that only Deja Vu1 uses.

## Connect the printer

1. In setup, press **Continue** until it says **Connect your U1**.
2. macOS 15 and newer ask: **Allow "Deja Vu1" to find devices on local networks?** Press **Allow**. Without it, macOS keeps Deja Vu1
   away from the printer.

   ![Setup in Safari on the Connect your U1 step, with the question from macOS over it](img/mac-allow.jpg)

3. Your U1 appears in the list within a few seconds. Press **Connect**. The bed temperature next to it comes from your printer, so
   once you see it, the connection works.

If the list stays empty, open **Type the address instead** and type the address from the printer's screen.

## Using it

- **Open it** from Applications, or press Command + Space and type `Deja Vu1`. It's in the Dock while it runs, and a click on that
  icon brings the page back.
- **It stops** five minutes after you close its last page, or when you right-click the icon and choose **Quit**. It doesn't start
  with the Mac. During a print it keeps running, and the printer carries on in any case.
- **Sleep:** while a print runs and the Mac is plugged in, Deja Vu1 keeps it awake. Closing the lid of a MacBook still puts it to
  sleep. The print goes on, but the time-lapse and the camera check have a gap.
- **Your phone:** scan the code in setup or in **Settings**. The phone has to be on the same Wi-Fi. If the Mac asks whether Deja Vu1
  or Python may accept incoming connections, press **Allow**.
- **Updates** come through **Settings › Updates**. The install line updates and repairs it too, and keeps your settings.
- **Browser:** Safari, Chrome, Edge and Firefox all work. Reading the [colour checker](colour-checker.md) over USB needs Chrome or
  Edge, because Safari and Firefox can't talk to USB devices.

## If something gets in the way

| What you see | What to do |
|---|---|
| "macOS keeps Deja Vu1 off your home network" | Open **System Settings › Privacy & Security › Local Network** and switch on **Deja Vu1**. If it's on already, switch it off and on again. |
| The printer isn't found | Compare the two networks as described above. If the network settings on the printer's screen have a LAN switch, turn it on. Then press **Search again** or type the address. |
| It worked yesterday, but not today | The router may have given the printer another address. Deja Vu1 looks for it by itself. Otherwise, type the new one under **Settings › Printers & connection**. |
| "Deja Vu1 couldn't start" | Paste the install line again. It puts fresh files in place and keeps your settings. |
| Terminal says the address can't be reached | Check the internet connection. On a school or work network, use the line with the [copy on GitHub](getting-started.md#install-it-with-one-line). |
| Safari can't open the page because it isn't secure | In Safari, open **Settings › Security** and switch off **Warn before connecting to a website over HTTP**, or type `http://localhost:8000` with the `http://` in front. The page comes from your own Mac. |
| Terminal asks to install the command line developer tools | Press **Cancel**. Deja Vu1 doesn't need them. |
| The phone can't open the page | Check the phone's Wi-Fi. If the Mac's firewall is on, open **System Settings › Network › Firewall › Options** and allow Deja Vu1 and Python. "Block all incoming connections" has to be off. |

## With the ZIP instead

Download [Deja_VU1.zip](https://github.com/Jbyjre/Deja_VU1/releases/latest/download/Deja_VU1.zip) and move the `Deja_VU1` folder it
holds into your home folder. Double-click `start-mac.command` in it. macOS blocks it the first time, since it came from the internet:
press **Done**, open **System Settings › Privacy & Security**, scroll down and press **Open Anyway**. macOS asks for your password
or Touch ID there. The install line skips all of this.

## Testing it for me

Switch on **Settings › Tester mode** right after setup and use Deja Vu1 as you would anyway. It writes a report on your Mac with your
macOS version, what was slow and which errors came up. Nothing is sent. When you're ready, press **Save tester report** there and
attach the file to a [bug report](https://github.com/Jbyjre/Deja_VU1/issues/new/choose). [What the report holds and what it leaves
out](beta-testing.md).

## Remove it

Quit Deja Vu1. Then move **Deja Vu1** in Applications and the `Deja_VU1` folder in your home folder to the Trash; your settings and
history are in that folder. In Finder, choose **Go › Go to Folder**, type `~/Library/Application Support` and move `Deja Vu1` to the
Trash as well.
