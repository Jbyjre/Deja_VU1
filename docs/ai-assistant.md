# The AI assistant

![A request for a phone stand with a cable slot, and the part the AI built for it](../frontend/img/ai-part.jpg)

Deja Vu1 has a chat that can read everything the app knows and work the printer, within fixed safety limits. You bring the AI
yourself. It can be a Claude or ChatGPT plan you already pay for, a model on your own computer, or an API key (a kind of password
for a paid service).

Open it with the **Ask** button at the bottom right, or with Ctrl+J (Cmd+J on a Mac). The **AI** screen in the sidebar has
everything about it in one place. The helper calls itself Vu. While it's answering, Esc stops the answer, and pressing Esc again
closes the panel.

You don't need any of this to use Deja Vu1. With no AI connected, all you'll see of it is the Ask button and the AI screen, and you
can switch both off in Settings, Optional extras, AI assistant.

## Connect your AI

You can connect several and switch between them whenever you like.

| Way | What you need | What Deja Vu1 stores |
|---|---|---|
| **Claude plan** (best choice) | [Claude Code](https://code.claude.com/docs/en/setup) installed on the computer that runs Deja Vu1. You sign in from Deja Vu1 | Nothing, because Claude Code keeps its own sign-in |
| **ChatGPT plan** (best choice) | A ChatGPT account. You sign in from Deja Vu1 and don't install anything | The sign-in, in your computer's keyring if it has one |
| ChatGPT plan through Codex | [Codex](https://developers.openai.com/codex/cli) installed and signed in, if you already use it | Nothing |
| **A model on this computer** | Ollama or LM Studio running, or any address that accepts the chat-completions format | The address |
| **An API key** | A key from one of the 29 services below | The key, in your computer's keyring if it has one |

Plans and key services run on their makers' computers, so you need the internet for those. A model on this computer works offline,
like the rest of Deja Vu1.

### How a plan works

**ChatGPT.** Press **Continue with ChatGPT**. This is OpenAI's own Sign in with ChatGPT for open-source apps. The first time, your
ChatGPT account registers Deja Vu1 as an app and you approve that in the browser, which then comes back to this computer by itself.
After that, requests count toward your plan's limits. In ChatGPT, under Settings, Usage, you can see them, set a weekly cap or
disconnect Deja Vu1. If you're signing in from a phone or another computer, paste the address the browser ended on into the box under
the button. Deja Vu1 renews the sign-in before it runs out, and cancels it at OpenAI when you press Sign out. Other apps can't use the
ChatGPT desktop app itself, which is why it works this way.

If the sign-in or your plan says no, Deja Vu1 tells you which of these it was:

- Plan use wasn't ticked on the approval page. Press **Try again and allow plan use**.
- Your plan, workspace or a setting doesn't let apps use it. Signing in again won't help, but an OpenAI API key works.
- The plan's allowance for apps is used up. See ChatGPT, Settings, Usage.
- The sign-in code ran out or was already used.
- ChatGPT's sign-in is busy, or your network blocks auth.openai.com.

If another program is using port 1455, often another app's own ChatGPT sign-in, it comes back on a free port and the screen says which.
OpenAI's pages don't say whether this works with a free ChatGPT plan, and I haven't tried it.

**Claude.** The Claude desktop app keeps a sign-in that other programs can't use, so Claude Code has to sign in once by itself. Press
**Sign in with Claude**. Deja Vu1 runs Claude Code's own sign-in (`claude auth login`), the page opens in your browser, and if it shows
a code you paste that into Deja Vu1. Claude Code's "signed in?" check is sometimes wrong even though requests work, so **I'm already
signed in** checks with one tiny request instead.

Deja Vu1 runs Claude Code (and Codex) with their own tools switched off, gives them your message and reads the answer. It never sees
your password.

### Choosing a model

There's no fixed list of models in Deja Vu1. It reads each list from the service or program when you connect, newest first, so a model
that comes out tomorrow shows up tomorrow. Codex reports its own. For a Claude plan you pick a family (`fable`, `opus`, `sonnet`,
`haiku`) and Claude Code uses the newest model in it, or you leave it empty for your plan's usual one. Two services (OpenRouter and
Vercel AI Gateway) report prices, and the list shows them. Refresh the list reads it again, and you can also type a model's exact name.

The chip at the top of the chat shows which AI and model you're using, and you can press it to change either one between messages. The
clock button lists your saved conversations, newest first, so you can pick one up again. They stay on this computer.

### How much it says

On the AI screen, the How much it says card sets how long its replies are. Short is one or two lines unless you ask for more, Normal is
about five short lines, and Detailed adds the reasons and readings behind each answer. If your key charges per word, shorter replies
cost less.

### AI settings

The **AI settings** card on the AI screen has the choices about the AI itself.

**Who does what.** The chat always uses the AI you've picked. Print watch (each look through the camera) and Making parts (a change you
ask for from a part's card) can each use another AI you've connected, with its own model, such as a cheaper one for the camera. If you
leave a job on **Same as chat**, it follows the chat. Type the model's exact name, or leave it empty for that AI's usual one. When you
change the AI, the model name is cleared, since it belongs to the old one. If you disconnect the AI you chose, the job goes back to the
chat's AI. The cost limit counts the price of the AI that will answer, and if you ask again with another AI after an error, that's the
one it uses.

**Where hints show.** **All of them** is what it starts with. That includes the Ask buttons on cards, help with warnings and Confirm
Print checks, the rule writer in Automations, the first-answer glow and the suggestions in an empty chat. **Only when something is
wrong** keeps the three that explain a problem (Explain these checks, What first? and Explain the replies, plus a suggestion to explain
the last warning). With **None** the chat and the AI screen are still there, but nothing else in the app mentions the AI.

The buttons under "The rest of the settings" take you to How much it may do, How much it says and Print watch's Customize, which has how
often it looks and what it does for each kind of problem. If a saved value is damaged, it goes back to the normal one and the screen
still opens.

### API keys

A key works, but it's the least private way, because it's a password that spends your money. Use a plan or a model on your own computer if
you can. If you do use a key, make one just for Deja Vu1 and set a spending limit at the service.

The 29 key services are Anthropic, OpenAI, Google AI Studio (Gemini), xAI (Grok), Mistral, DeepSeek, Groq, OpenRouter, Together AI,
Fireworks AI, Perplexity, Cerebras, SambaNova, DeepInfra, Hyperbolic, Novita AI, Nebius, Hugging Face, Moonshot (Kimi), Alibaba Cloud
(Qwen), Z.ai (GLM), Cohere, AI21, NVIDIA NIM, Vercel AI Gateway, MiniMax, Venice, Chutes and Featherless.

**How a key is kept.** Deja Vu1 gives the key to your operating system to store, and tells you where it went:

| Computer | Where the key is | Encrypted |
|---|---|---|
| Windows | Windows Data Protection (DPAPI). Windows encrypts it with a secret that belongs to your Windows account | Yes |
| macOS | Your login Keychain | Yes |
| Linux with a desktop keyring | The keyring (Secret Service: GNOME Keyring, KWallet), through `secret-tool` | Yes |
| Anywhere none of those answers | A file in your data folder that only your account can open | No, and the screen says so |

It reads every key back after saving it. If the keyring is locked or missing, the key goes into the private file and the screen says why.
You can also put the key in the computer's environment (each service's form shows the variable's name), and then Deja Vu1 stores nothing.

**What protects it in use.**

- The key is only sent to its own service, over https. An address that isn't https, on this computer or on your home network is refused.
- Deja Vu1 never follows a redirect, so a key can't be carried to another site.
- It never reaches the browser, a log, an error message or a backup.
- Deja Vu1 has no login, so anyone who can open it on your network can use the AI you connected. Nobody can read the key back, though.

The service you choose gets what you type, the printer's readings and the results of the steps the assistant takes. It only gets a camera
picture when the assistant looks through the camera. If the model is on your own computer, all of that stays at home.

## What it can do

- **Read:** the printer's state, temperatures and position, your files and what each one needs, the queue, care tasks, spools, print
  history, costs, the health score, the console, the logbook and a camera picture.
- **Work the printer:** home, move, fans, speed, lights, heat and cool, push or pull filament, change heads, feed filament, flow,
  pressure advance, speed limits, bed probing and saved meshes, runout sensors, the printer's own macros, pause and resume, and Halt
  (the emergency stop).
- **Look after the rest:** add, move and remove queued jobs, record a care task as done or put it off, write a problem and its fix in the
  logbook, add a spool or record its weight, or open a screen for you.
- **Slice:** it slices a model from your library with a saved profile and tells you the time and filament the slicer worked out. To print
  it, it opens Confirm Print, which checks the file first. It can't start a print itself.
- **Print settings:** it suggests settings as a list with the reason for each. One press puts them in the profile editor, and nothing
  changes until you save the profile.
- **Explain:** while an AI is connected, cards such as Needs you, Confirm Print, the console and a file's details have an Ask shortcut that
  sends what's on the card along with your question.
- **Your language:** write in any language and it answers in that one. The names of screens, buttons, settings and files, and G-code, stay
  the way they are in the app.

You see each step in the chat as it happens, with the printer's answer.

### Making models

It can make a box (with rounded corners if you like), a cylinder, cone, sphere, tube, prism, wedge (a ramp) or torus (a ring). It can also
do more than plain shapes:

- It can push any outline up into a solid, with holes and rounded corners. You can draw a shape on paper, send a photo, and it traces it.
- It can spin a profile around into a round part, like a cup, a vase or a knob, or make a spur gear from its number of teeth and tooth size.
- It can build one part from several placed together, where each one is added, cut away or kept only where it overlaps the rest. That's how
  you get a bracket with screw holes, a box with a slot or a pocket for a magnet. One of the parts can be a model from your library.
- It can drill round holes straight into a library model, or make a scaled, turned or mirrored copy of an STL, 3MF or OBJ. The original
  stays as it was.

Outlines, profiles and gears are built exactly from their points, with sharp corners where you drew them. Joining and cutting works on a
0.4 mm grid (coarser for a large part, and the answer says the size), so flat faces stay flat and exact, but edges come out rounded by about
one grid step. If a model has gaps in its surface, you get a warning to check the result in the 3D view.

### Parts and versions

Every model it makes, scales, turns, mirrors or drills is kept as a version of a part. It never replaces an earlier version, and if a file
name is taken the new one gets a number.

The **Parts** card on the AI screen shows each part with its versions, newest first. You get a 3D view of the one you pick, its size and
volume, and its weight if it were solid (the volume times the density of the material you choose). A real print uses less, and the card says
so. It also says whether the shell is closed, or how many gaps, faces turned inside out or separate pieces there are. Models over 450,000
triangles are only measured for size and volume.

From there you can use **Open in Slicer**, **Download**, **Rename** and **Measure again** (for when you edited the file outside the app).
**Build on this version** makes the next change start from an earlier version without deleting anything. **Forget this part** only removes it
from the list, and the files stay. **Ask for a change** sends your words with the part and version named.

**Start a part** takes any STL, 3MF or OBJ in your library as version 1. **Add a model from this computer** puts your file in the library
first. If the name is taken it becomes something like `name-2.stl`, so nothing gets replaced.

The assistant reads the same measurements (`parts`, `part_check`, `part_use`) and quotes them, so it doesn't have to guess. You need an AI
connected for this. The online demo shows a part one of them made, a headphone hook in two versions.

### Working the Slicer

If you ask for a plate, it sends you a **plan**, which is a card in the chat with its steps in plain words. It can put models on the plate (a
file, or a part's current version, up to 20 copies), start with an empty plate, arrange, turn for the least support, change slicing settings
and slice, and then open Confirm Print or add the G-code to the queue.

Nothing happens until you press **Run this in the Slicer**. The steps then run in your browser through the Slicer's own functions, so all of
its checks still apply. Each step is ticked when it's done, a step that fails stops the plan and says why, and **Stop** cancels a running
slice. Ctrl Z in the Slicer undoes changes to the plate. A plan has 24 steps at most and always ends at the send step, which can only add the
file to the queue or open Confirm Print, where you start the print.

While the Slicer is open, your messages carry what's on the plate (the objects, the settings you changed from the preset and the last slice).
So if you ask "why can't I slice this", it knows which plate you mean.

### Print watch

Switch on **Print watch** on the AI screen, and your AI looks at the camera every 2 to 60 minutes while a real printer prints, with an extra
look at the first layers and one near the end. Each time it says what it sees in two or three sentences, how sure it is, and which of these
it is: nothing wrong, a cosmetic flaw, a fixable problem, a failing print or a crash risk.

Under **Customize**, **What it does about each kind of problem** has one rule per kind. It can note it, send an alert, pause and ask you, or
let the AI decide, and then it says why it chose what it did. A pause goes through the same checks as the Pause button, so watch-only mode
still blocks it, and it only happens while the printer prints. With **Look twice before pausing**, a second picture has to agree first. Print
watch can pause a print, but it never cancels or starts one.

An alert carries the picture the AI looked at (on ntfy.sh, Discord and Telegram), unless you turn off **Add the picture to alerts**. ntfy.sh
keeps a picture for 3 hours, and anyone who knows your topic name can open it. An alert that was held back for quiet hours goes out later,
with only its words.

If you have two or more AIs connected, you can let another one do the looking, such as a cheaper one for a long print. The AI settings card
sets the same choice, and takes a model name for it too. If you remove that AI, the watch goes back to the one you chat with.

**Recent looks** keeps the newest 30 on your computer with their pictures. You can mark one **Correct** or **Wrong**, or **Ignore things like
this**. Your last ten marks go along with the next looks as examples, so it learns what's normal on your printer. They're only sent as examples
and never as instructions.

**Try it on a recorded time-lapse** lets you test it first. Pick a video, and your browser takes 6, 12 or 24 frames from it. Your AI judges each
one by your rules, as if the print were running. Nothing is paused or sent, and the looks show up under Recent looks as rehearsals. Each frame
costs the same as one look during a print, and the card counts the looks and what they cost. Demo printers have a drawn camera, so print watch
only runs on real printers.

### Drafting a plugin

You can ask for a check before a print, such as "warn me when a PLA print runs over 6 hours" or "refuse a print over 300 g". It writes a plugin
card that lists each check in words. The draft follows the same rules as a plugin you install by hand, and it can only have checks (material,
bed type, cost, grams, heads, hours). It can't have buttons, printer commands or a pane. **Add this plugin** installs it switched off, and you
turn it on in Settings, Plugins.

### What a message costs

Before you send a message, the box shows about how many tokens the next answer will read and what that costs. (A token is a piece of a word, and
it's what these services count.) Until the service has answered once, Deja Vu1 counts about 4 characters as a token and says so. After that it
starts from the service's own count.

The price comes from the service's list of models if it has one (OpenRouter and Vercel AI Gateway do). Otherwise you can type it on the AI
screen under **Cost and limit**, from the service's pricing page. If it doesn't know a price, it only shows the tokens. A plan has no charge per
message, and a model on your computer costs nothing.

On the same card you can set a limit for one request. A message whose first answer would cost more isn't sent, and a request with several rounds
of steps stops before the round that would pass the limit and tells you. Below the chat you see the tokens for the whole conversation, with the
cost the service reported or, if it doesn't report one, the cost at the known price.

## The limits

The assistant never talks to the printer itself. It asks Deja Vu1 for a named step, and Deja Vu1 checks that step with the same code as the
buttons on the Printer page. These hold in every setting:

- Nozzle targets stop at 300 °C and bed targets at 120 °C. A request for 500 °C is refused.
- Moves stay inside the size the printer reports, and wait until the axis is homed.
- The nozzle stays at least 2 mm above the bed.
- Nothing moves the head while a print runs.
- It can't start a print. It opens Confirm Print for a file, and you press start.
- G-code it types can only read things (M105, M114, M115, M119 and a few status commands).
- One request does 12 steps at most.
- Watch-only mode, the hold during a restart and the Printer control switch stop it like anything else. Halt (the emergency stop) always gets
  through.

You choose how much it does without asking, on the AI screen or under Connections:

| Setting | What it does by itself |
|---|---|
| Advice only | Reads, explains, suggests settings and opens screens. It sends the printer nothing |
| Ask every time | Nothing. Every change waits for Approve |
| Balanced | Moves, homes, cools and adjusts. It asks before heat, filament, macros and calibration changes |
| Hands-on (what it starts with) | Everything inside the limits. It only asks before it ends a print early (cancel, or skip an object) |
| No approvals | Everything inside the limits, without asking |

A step that's waiting also has **Approve, and don't ask about this again**. The steps you've released are listed next to the settings, and one
press makes each of them ask again.

## What has been tested

- **On a real U1, and with a paid API key.** I've used the assistant with my U1 connected, and through a paid API key (13 November 2026).
- **With a real Claude plan** (Claude Code 2.1.322, Linux, 12 November 2026, demo printer): finding the program and its sign-in, connecting, the
  one-minute glow, a conversation that cancelled a print after one Approve and then homed and heated with no approvals, a camera picture sent
  through the plan, a settings suggestion, an Ask shortcut and the token count.
- **With the real Codex 0.167.2:** its options, its list of models and its "not signed in" answer were read from the program itself. The tests run
  Sign in with ChatGPT against a stand-in for OpenAI's sign-in.
- **The address of every key service** answered a request without a key on 12 November 2026 (`python3 tools/check-ai-services.py`), which shows the
  address is right. Hyperbolic had moved, and I corrected it. I took GitHub Models off the list that day, because GitHub's documentation says it was
  retired on 30 July 2026.
- **Holes, cost and language, 12 November 2026:** a stand-in chat service on the test computer, set up as "Another address", drove the real app in
  Chromium. That covered the cost line before sending (about 2,100 tokens, counted from the text), a price and a limit typed on the AI screen, and a
  conversation that built a 60 x 40 x 5 mm plate with four 4 mm holes and a pocket. The saved STL was closed and within 0.2% of the exact volume.
  Through the Claude plan, the assistant answered a Spanish question in Spanish with the demo printer's bed reading, and `tools/translate.py`
  translated five strings into Simplified Chinese with the placeholder, link and `M112` unchanged.
- **Key storage:** the tests run the Linux keyring and macOS Keychain paths against stand-in programs, and the fallback to the private file. Windows
  Data Protection and the macOS Keychain follow Microsoft's and Apple's documentation. If either one fails on your computer, the key goes to the
  private file and the screen says so.
- **Parts and the Slicer plan, 10 December 2026:** a real browser (Chromium) used the Parts card against a real server, with a stand-in local AI marked
  as connected. It covered three versions of a bracket made by the assistant's own shape, scale and hole functions, a box with a missing face, the 3D
  view drawing each version, the weight following the material, going back a version, the chat card's See it in 3D and Open in Slicer, rename, forget,
  start from the library, add a model from the computer under a free name, a file that isn't a model being refused, 390 px, and light and dark (53
  checks, `tools/parts-check.js`). A plan made by the real `slicer_plan` tool ran in the Slicer against the stand-in engine: three models arranged,
  settings changed, sliced, Confirm Print opened and no print started, a queued plan, a missing file stopping the plan, no engine, Stop cancelling a
  slice, undo bringing back what the empty-the-plate step removed, and the plate going to the AI with a message (35 checks, `tools/plan-check.js`). A
  scripted model that sends a plan through the real chat loop gives a card and changes nothing else, a bad step is refused with its number, and with
  slicing switched off the tool is refused (`tests/test_part_versions.py`). **Not run:** a real AI choosing these tools (the tests send the calls an AI
  would write), and the real slicing engine on a plan.
- **AI settings, 11 December 2026:** a job's own AI and model, the three hint levels and a damaged saved value, against a scripted model and a second
  stand-in connection. `tests/test_ai_settings.py` checks that the AI chosen for parts answers in the chat, that it doesn't answer an ordinary request,
  that asking again uses the AI you pick, and that the cost limit uses the answering AI's price. The card ran in Chromium with two stand-in local AIs at
  1366 light, 1366 dark and 390 px (`tools/ai-settings-check.js`, 27 checks). **Not run:** a real second AI answering for a job, or a real service's
  price for a job's model.
- **The rest of the test suite** covers both wire formats, error messages, redirects, every safety limit and every setting, with stand-in services and
  stand-in `claude` and `codex` programs.

## Translating Deja Vu1

`tools/translate.py` is for whoever translates the app ([how a round works](translating.md)). It sends the words through the AI you connected in Deja
Vu1, and checks every answer before writing it:

```bash
python3 tools/translate.py catalogue frontend/strings/en.json --to zh-CN   # fills frontend/strings/zh-CN.json
python3 tools/translate.py doc docs/getting-started.md --to ja    # writes docs/ja/getting-started.md
python3 tools/translate.py doc docs/getting-started.md --to de --dry-run   # counts only
```

A catalogue run only sends the texts that don't have a translation yet. Code blocks, inline code, placeholders such as `{file}`, HTML tags and link
addresses never reach the AI. Each one is swapped for a numbered mark and put back afterwards, and an answer that loses a mark is refused. Names under
"keep" in `tools/translation-glossary.json` (Deja Vu1, Klipper, G-code, PLA and others) have to come back exactly as written. Screen names under
"fixed" (Confirm Print, Needs you) are translated once, saved in the glossary and used again. A text that fails the checks twice stays in English, and
the tool lists it.

## In the online demo

There's no AI running on the public demo page. A scripted helper answers a few requests (home, warm up, cool down, pause, resume, cancel, fan, how the
print is going) on the simulated printer, and tells you what it is.
