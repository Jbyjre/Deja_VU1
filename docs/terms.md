# Terms of use

Deja Vu1 is free software that you run on your own computer. You can use it, change it and share it under the MIT licence. It comes without a warranty, your printer stays your responsibility, and any outside service you connect has its own terms.

## The licence

Deja Vu1 is released under the [MIT licence](../LICENSE). You may use, copy, change and share it for any purpose, as long as the licence and copyright notice go with it. The licence also says that the software comes "as is", without warranty of any kind, and that the authors are not liable for any claim or damage that comes from using it.

The OrcaSlicer plugin in `orca-plugin/` runs inside OrcaSlicer, so that folder alone has OrcaSlicer's licence, the GNU AGPL 3.0.

## Your printer

A 3D printer has heaters, motors and moving parts. Deja Vu1 checks what it sends: heater limits, the printer's own size, no moves before homing, and Confirm Print's checks before a start. Those catch mistakes, but they don't guarantee a good print or a safe machine.

- Watch your first prints with Deja Vu1, like you would with any new tool.
- Halt stops the printer at once. It works in Watch-only mode too.
- In Watch-only mode, Deja Vu1 sends the printer nothing but Halt. Turn it on in **Settings › Printers & connection** if you only want to look.
- Don't leave a print alone any longer than you would without Deja Vu1.

## Your data

Deja Vu1 keeps your settings, files and history in its data folder on your computer. It has no account, sends no usage counts and collects nothing. [What leaves this computer](privacy.md) lists every connection it can make and what each one sends.

## Services you connect

Some features use a service you choose and sign in to yourself: an AI (a Claude or ChatGPT plan, an API key or a model on your computer), ntfy, Discord or Telegram for alerts, Home Assistant, WLED, Spoolman, Tailscale or a Cloudflare Tunnel. Deja Vu1 talks to them with your own account or key. Their terms, limits and prices apply, and what an API key costs is between you and the provider.

## Models and files

Models you download, from MakerWorld or anywhere else, keep the licence their authors gave them. Converting or slicing one in Deja Vu1 doesn't change who owns it or what you may do with it. The sample 3DBenchy is public domain (CC0).

## The online demo

The online demo runs three made-up printers in your browser. Its figures are demo data, and nothing you do there reaches a printer.

## Translations

English is the original. The nine other languages are first drafts made with an AI, and a native speaker hasn't read them yet. If a translation says something else than the English, the English is right, and I'd be glad to get a correction.

## Names

Snapmaker and U1 are trademarks of Snapmaker. Deja Vu1 is an independent project, not made or endorsed by Snapmaker. Snapmaker sponsored a U1 for the project through its Innovation Fund. Other names belong to their owners, and [CREDITS.md](../CREDITS.md) lists the projects Deja Vu1 builds on with their licences.

## How it is made

Deja Vu1 is written with the help of AI coding assistants, and every change is in the public history on GitHub.

## Questions and problems

Open an issue on [GitHub](https://github.com/Jbyjre/Deja_VU1/issues). If it's a security problem, please report it privately, as [SECURITY.md](../SECURITY.md) explains.
