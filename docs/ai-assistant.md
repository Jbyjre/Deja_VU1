# The AI assistant

![A request for a phone stand with a cable slot, and the part the AI built for it](img/marketing/ai-design.jpg)

A chat inside Deja Vu1 that reads what the dashboard knows and works the printer inside fixed
safety limits. You bring the AI: a Claude or ChatGPT plan you already pay for, a model on your own
computer, or an API key. Open it with the **Ask** button at the bottom right, or Ctrl+J (Cmd+J on a
Mac). The **AI** screen in the sidebar holds everything about it in one place.

The helper calls itself Vu. While it answers, Esc stops the answer first; a second Esc closes the panel.

Deja Vu1 works the same without it. With no AI connected, the only signs of it are the Ask button
and the AI screen. Switch both off in Settings, Optional extras, AI assistant.

## Connect your AI

Listed from most private to least. You can connect several and switch between them at any time.

| Way | What you need | What Deja Vu1 stores |
|---|---|---|
| **Claude plan** (best choice) | [Claude Code](https://code.claude.com/docs/en/setup) installed on the computer that runs Deja Vu1; you sign in from Deja Vu1 | Nothing: Claude Code keeps its own sign-in |
| **ChatGPT plan** (best choice) | A ChatGPT account; you sign in from Deja Vu1. Nothing to install | The sign-in, in your computer's keyring where there is one |
| ChatGPT plan through Codex | [Codex](https://developers.openai.com/codex/cli) installed and signed in, if you already use it | Nothing |
| **A model on this computer** | Ollama or LM Studio running, or any address that accepts the chat-completions format | The address |
| **An API key** | A key from one of the 29 services below | The key, in your computer's keyring where there is one |

Plans and key services run on their makers' computers, so the computer that runs Deja Vu1 needs the
internet for them. A model on this computer works offline, and so does the rest of Deja Vu1.

### How a plan works

- **ChatGPT:** press **Continue with ChatGPT**. Deja Vu1 uses OpenAI's own Sign in with ChatGPT for
  open-source apps: the first time, your ChatGPT account registers Deja Vu1 as an app and you approve
  it in the browser. Requests then count toward your plan's limits through OpenAI's Responses API; you
  can see them, set a weekly cap or disconnect Deja Vu1 in ChatGPT, Settings, Usage. The browser comes
  back to this computer by itself. Signing in from a phone or another computer? Paste the address the
  browser ended on into the box under the button. The sign-in is refreshed before it runs out and
  revoked at OpenAI when you press Sign out. The ChatGPT desktop app itself can't be used by other
  apps, which is why this is the way in.
  When the sign-in or your plan says no, Deja Vu1 says which case it is: plan use not ticked on
  the approval page (press **Try again and allow plan use**), a plan, workspace or setting that
  doesn't let apps use it (signing in again won't help; an OpenAI API key works instead), the
  plan's allowance for apps used up (see ChatGPT, Settings, Usage), a sign-in code that ran out or
  was already used, ChatGPT's sign-in busy, or a network that blocks auth.openai.com. When port 1455
  is taken by another program, often another app's own ChatGPT sign-in, the sign-in comes back on
  a free port and the screen says which. Whether a free ChatGPT plan can be used this way isn't
  stated in OpenAI's pages and hasn't been tried here.
- **Claude:** the Claude desktop app keeps its own sign-in that other programs can't use, so Claude
  Code signs in once by itself. Press **Sign in with Claude**: Deja Vu1 runs Claude Code's own sign-in
  (`claude auth login`), the page opens in your browser, and if the page shows a code you paste it into
  Deja Vu1. Claude Code's "signed in?" check is sometimes wrong while requests still work, so **I'm
  already signed in** checks with one tiny request instead.

Deja Vu1 runs Claude Code (and Codex) with their own tools switched off, hands them your message and
reads the answer. It never sees your password.

### Choosing a model

Deja Vu1 keeps no list of models of its own. Each list is read from the service or program when you
connect, newest first, so a model released tomorrow shows up tomorrow. Codex reports its own models.
For a Claude plan you pick a family (`fable`, `opus`, `sonnet`, `haiku`) and Claude Code uses the
newest model of that family, or you leave it empty for your plan's usual model. Two services
(OpenRouter and Vercel AI Gateway) report prices, and the list shows them. Refresh the list
re-reads it. You can also type a model's exact name.

The chip at the top of the chat shows the AI in use and its model; press it to change either between
messages. The clock button lists your saved conversations, newest first, so you can pick one up where
you left off; they stay on this computer.

### How much it says

The AI screen's How much it says card sets the length of chat replies: Short
(one or two lines unless you ask for more), Normal (about five short lines) or Detailed (the reasons
and readings behind each answer). Shorter replies cost less on a key that charges per word.

### AI settings

The AI screen's **AI settings** card puts the choices that are about the AI itself in one place. Its two
parts:

- **Who does what.** Chat always uses the AI in use. Print watch (each look through the camera) and
  Making parts (a change you ask for from a part's card) can each have their own connected AI and
  their own model, such as a cheaper one for the camera. Leave a job on **Same as chat** and it follows
  the AI in use. Type the model's exact name, or leave it empty for that AI's usual model. Only an AI
  you have connected can be chosen, and a model name goes with its AI: changing the AI clears it. If
  the chosen AI is disconnected later, the job goes back to the AI in use. The cost limit for a
  request counts the price of the AI that will answer it, and asking again with another AI after an
  error uses the AI you pick there, not the job's.
- **Where hints show.** **All of them** (the default) keeps every hint: the Ask buttons on cards, help with
  warnings and Confirm Print checks, the rule writer in Automations, the first-answer glow and the
  suggestions in an empty chat. **Only when something is wrong** keeps the three that explain a
  problem (Explain these checks, What first? and Explain the replies, plus a suggestion to explain the
  last warning) and takes the rest away. **None** takes every hint away: the chat and the AI screen
  stay, nothing else on the dashboard mentions the AI.

Buttons under "The rest of the settings" jump to How much it may do, How much it says and Print watch's
Customize (how often it looks and what it does for each kind of problem). A saved value that is not one
of the choices reads as the default instead of stopping the screen.

### API keys

A key works, and it is the least private way: it is a password that spends your money. Use a plan or
a local model when you can. If you use a key, make one only for Deja Vu1 and set a spending limit at
the service.

Key services (30): Anthropic, OpenAI, Google AI Studio (Gemini), xAI (Grok), Mistral, DeepSeek, Groq,
OpenRouter, Together AI, Fireworks AI, Perplexity, Cerebras, SambaNova, DeepInfra, Hyperbolic, Novita
AI, Nebius, Hugging Face, Moonshot (Kimi), Alibaba Cloud (Qwen), Z.ai (GLM), Cohere,
AI21, NVIDIA NIM, Vercel AI Gateway, MiniMax, Venice, Chutes and Featherless.

**How a key is kept.** Deja Vu1 hands the key to the operating system and tells you which store is
in use:

| Computer | Where the key rests | Encrypted |
|---|---|---|
| Windows | Windows Data Protection (DPAPI): Windows encrypts it with a secret tied to your Windows account | Yes |
| macOS | Your login Keychain | Yes |
| Linux with a desktop keyring | The keyring (Secret Service: GNOME Keyring, KWallet), through `secret-tool` | Yes |
| Anywhere none of those answers | A file in your data folder that only your account can open | No, and the screen says so |

Every save is read back before it counts. If the keyring is locked or missing, the key goes to the
private file and the screen says why. You can also put the key in the computer's environment (each
service's variable name is shown in its form) and Deja Vu1 stores nothing.

**What protects it in use.**

- It is sent only to its own service, over https. An address that is neither https nor on this
  computer or your home network is refused.
- A redirect is never followed, so a key cannot be carried to another site.
- It never reaches the browser, a log, an error message or a backup.
- Deja Vu1 has no login. Anyone who can open it on your network can use the connected AI, but nobody
  can read the key back.

The service you choose receives what you type, the printer's readings, and the results of the steps
the assistant takes. The camera picture goes only when the assistant looks through the camera. A
model on your own computer keeps all of that at home.

## What it can do

- **Read:** the printer's state, temperatures and position, files and what each needs, the queue,
  care tasks, spools, print history, costs, the health score, the console, the logbook and a camera
  picture.
- **Work the printer:** home, move, fans, speed, lights, heat and cool, push or pull filament, change
  heads, feed filament, flow, pressure advance, speed limits, bed probing and saved meshes, runout
  sensors, the printer's own macros, pause and resume, Halt (the emergency stop).
- **Look after the rest:** add, move and remove queued jobs, record a care task as done or put it
  off, note a problem and its fix in the logbook, add a spool or record its weight, open a screen
  for you.
- **Models:** make a box (with rounded corners if you like), cylinder, cone, sphere, tube, prism,
  wedge (a ramp) or torus (a ring); push any outline up into a solid, with holes and rounded corners
  (draw a shape on paper, send a photo, and it traces the outline); spin a profile around into a
  round part (a cup, a vase, a knob); make a spur gear from its number of teeth and tooth size;
  build one part from several placed together, where each part is added, cut away or kept only where
  it overlaps the rest (a bracket with screw holes, a box with a slot, a pocket for a magnet); use a
  model from your library as one of the parts; drill round holes straight into a library model; make
  a scaled, turned or mirrored copy of an STL, 3MF or OBJ. The original stays as it was. Cutting
  works on a 0.4 mm grid (coarser for a large part, and the answer says the size): flat faces stay
  flat and exact, and edges come out rounded by about one grid step. A model with gaps in its
  surface gets a warning to check the result in the 3D view.
- **Parts and versions:** every model it makes, scales, turns, mirrors or drills is kept as a
  version of a part, and an earlier version is never replaced (a taken file name gets a number).
  The **Parts** card on the AI screen shows each part with its versions, newest first, a 3D view of
  the one you pick, its size, its volume and its weight if solid (volume times the density of the
  material you choose; a print uses less, and the figure says so), and whether the shell is closed
  (the number of gaps, faces turned inside out, or separate pieces; models over 450,000 triangles
  are measured for size and volume only). From there: **Open in Slicer**, **Download**, **Build on
  this version** (the next change starts from an earlier version, and nothing is deleted),
  **Measure again** (when the file was edited outside the app), **Rename**, **Forget this part**
  (only the list goes; the files stay) and **Ask for a change**, which sends your words with the
  part and version named. **Start a part** takes any STL, 3MF or OBJ in your library as version 1, or **Add a model from this computer**: the file goes into your library under a name no file has (a taken name becomes `name-2.stl`, so nothing is replaced) and starts a part.
  The assistant reads the same figures (`parts`, `part_check`, `part_use`) and quotes them rather
  than guessing. Parts need an AI connected; the online demo shows one it made, a headphone hook in two versions.
- **Draft a plugin:** ask for a check before a print ("warn me when a PLA print runs over 6 hours",
  "refuse a print over 300 g") and it writes a plugin card that lists each check in words. The draft
  goes through the same rules as a plugin you install by hand: checks only (material, bed type, cost,
  grams, heads, hours), no buttons, no printer commands and no pane. **Add this plugin** installs it
  switched off; turn it on in Settings, Plugins. Nothing is installed until you press the button.
- **Work the Slicer:** ask for a plate and it sends one **plan**, a card in the chat listing its
  steps in plain words: put models on the plate (a file, or a part's current version, up to 20
  copies), start with an empty plate, arrange, turn for the least support, change slicing settings,
  slice, and then open Confirm Print or add the G-code to the queue. Nothing happens until you press
  **Run this in the Slicer**. The steps run in your browser through the Slicer's own functions, so
  every check the Slicer makes still applies; each step ticks as it is done, a step that fails
  stops the plan with its reason, and **Stop** cancels a running slice. Ctrl Z in the Slicer undoes
  plate changes. A plan has at most 24 steps, nothing comes after the send step, and the send step
  can only open Confirm Print (where only your tap starts a print) or add the file to the queue.
  While the Slicer is on screen, a message you send carries what is on the plate (the objects, the
  settings changed from the preset, the last slice) so "why can't I slice this" is about this plate.
- **Slice:** it slices a model from your library with a saved slicing profile
  and reports the time and filament the slicer worked out. To print the result it opens Confirm
  Print, which checks the file first; it cannot start a print itself.
- **Print watch:** on the AI screen, switch on **Print watch** and your AI looks at the camera every
  2 to 60 minutes while a real printer prints, with an extra look at the first layers and one near
  the end. Each look rates what it sees as nothing wrong, a cosmetic flaw, a fixable problem, a
  failing print or a crash risk, and says why in two or three sentences with how sure it is. Under
  **Customize**, **What it does about each kind of problem** sets one rule per kind: note it, send
  an alert, pause and ask you, or let the AI decide. When the AI decides, it says why it chose
  what it did. A pause goes through the same checks as the Pause button (watch-only mode still
  blocks it), happens only while the printer prints and, with **Look twice before pausing**, only
  once a second picture agrees. Print watch can pause a print but never cancels or starts one.
  An alert carries the picture the AI studied (ntfy.sh, Discord and Telegram), unless you turn off
  **Add the picture to alerts**. ntfy.sh keeps a picture for 3 hours, and anyone who knows your
  topic name can open it. An alert held back for quiet hours goes later with its words only.
- **Which AI looks:** with two or more AIs connected, Customize lets another connected AI do the
  looking than the one you chat with, such as a cheaper one for a long print's many looks. If that
  AI is removed, the watch goes back to the one in use. The AI settings card sets the same choice and
  also takes a model name for the watch.
- **Recent looks:** each look is kept on your computer with the picture it studied (the newest
  30). Mark a look **Correct** or **Wrong**, or **Ignore things like this**; your last ten marks go
  with the next looks as examples, so it learns what is normal on your printer. They are sent as
  examples, never as instructions.
- **Try it on a recorded time-lapse:** pick a time-lapse video and your browser takes 6, 12 or 24
  frames from it; your AI judges each one with your rules, as if the print were running. Nothing
  is paused or sent, and the looks show under Recent looks as rehearsals. Each frame costs the
  same as one look while printing. Demo printers have a drawn camera, so print watch only runs on
  real printers; the card counts the looks and their cost.
- **Print settings:** it suggests settings as a list with the reason. One press puts them in the
  profile editor, and nothing changes until you save the profile.
- **Explain:** while an AI is connected, cards such as Needs you, Confirm Print, the console and a
  file's details carry an Ask shortcut that sends what is on the card with your question.

- **Your language:** write in any language and it answers in that language. Screen and button
  names, setting names, file names and G-code stay as they appear in the app.

Each step shows in the chat as it happens, with the printer's answer.

### What a message costs

Under the message box, before you send, the assistant shows about how many tokens the next answer
will read and what that costs. Before the service has answered in a conversation, Deja Vu1 counts
the text at about 4 characters a token and says so; after that it starts from the service's own
count. The price comes from the service's model list where it reports one (OpenRouter and Vercel AI
Gateway), or from a price you type on the AI screen under **Cost and limit**, from the service's
pricing page. With no price known, it shows the tokens and no cost. A plan shows no charge per
message, and a model on your computer costs nothing.

On the same card you can set a limit for one request. A message whose first answer would cost more
is not sent, and a request with several rounds of steps stops before the round that would pass the
limit, and says so. Below the chat, the tokens the service reported for the conversation are added
up, with the cost the service reported or, where it reports none, the cost at the known price.

## The limits

The assistant never talks to the printer. It asks Deja Vu1 for a named step, and Deja Vu1 checks the
step with the same code as the Printer page's buttons. These hold in every setting:

- Nozzle targets stop at 300 °C and bed targets at 120 °C. A request for 500 °C is refused.
- Moves stay inside the size the printer reports, and wait until the axis is homed.
- The assistant keeps the nozzle at least 2 mm above the bed.
- Nothing moves the head while a print runs.
- It cannot start a print. It opens Confirm Print for a file, and your tap starts it.
- Typed G-code is read-only (M105, M114, M115, M119 and a few status commands).
- One request carries out at most 12 steps.
- Watch-only mode, the hold during a restart and the Printer control switch stop the assistant like
  any other sender. Halt (the emergency stop) always goes through.

You choose how much it does without asking, on the AI screen or under Connections:

| Setting | What it does by itself |
|---|---|
| Advice only | Reads, explains, suggests settings and opens screens. Sends the printer nothing |
| Ask every time | Nothing. Every change waits for Approve |
| Balanced | Moves, homes, cools and adjusts. Asks before heat, filament, macros and calibration changes |
| Hands-on (the start setting) | Everything inside the limits. Asks only before it ends a print early (cancel, or skip an object) |
| No approvals | Everything inside the limits, without asking |

A step that waits also offers **Approve, and don't ask about this again**. The steps you have
released are listed beside the settings, and one press makes each ask again.

## What has been tested

- **On a real U1, and with a paid API key** (confirmed 13 November 2026): the assistant has run
  with a real Snapmaker U1 connected, and through a paid API key.
- **A Claude plan, for real** (Claude Code 2.1.322, Linux, 12 November 2026, demo printer): finding
  the program and its sign-in, connecting, the one-minute glow, a conversation that cancelled a
  print after one Approve, then homed and heated with no approvals, a camera picture sent through
  the plan, a settings suggestion, an Ask shortcut, and the token count.
- **Codex 0.167.2, for real:** its options, its model list and its "not signed in" answer were
  read from the program itself. Sign in with ChatGPT runs against a stand-in for OpenAI's sign-in in
  the suite.
- **Every key service's address** answered a request without a key on 12 November 2026
  (`python3 tools/check-ai-services.py`), which shows the address is right. Hyperbolic had moved and
  was corrected. GitHub Models was taken off the list on 12 November 2026: GitHub's documentation
  says GitHub retired it on 30 July 2026.
- **Holes, cost and language, 12 November 2026:** a stand-in chat service on the test computer, set
  up as "Another address", drove the real app in Chromium: the cost line before sending (about 2,100
  tokens, counted from the text), a price and a limit entered on the AI screen, and a conversation
  that built a 60 x 40 x 5 mm plate with four 4 mm holes and a pocket. The saved STL was closed and
  within 0.2% of the exact volume. Through the Claude plan, the assistant answered a question asked
  in Spanish in Spanish, with the demo printer's bed reading, and `tools/translate.py` translated five
  strings into Simplified Chinese with the placeholder, link and `M112` unchanged.
- **Key storage:** the suite runs the Linux keyring and macOS Keychain paths against stand-in
  programs, and the fallback to the private file. Windows Data Protection and the macOS Keychain
  follow Microsoft's and Apple's documentation. If either one fails on your computer, the read-back
  check sends the key to the private file and says so.
- **Parts and the Slicer plan, 10 December 2026:** a real browser (Chromium) drove the Parts card
  against a real server with a stand-in local AI marked as connected: three versions of a bracket
  made by the assistant's own shape, scale and hole functions, a box with a missing face, the 3D
  view drawing each version, the weight following the material, going back a version, the chat
  card's See it in 3D and Open in Slicer, rename, forget, start from the library, add a model from the computer under a free name, a file that is not a
  model refused, 390 px, light and dark (53 checks, `tools/parts-check.js`). A plan made by the real `slicer_plan` tool ran in the
  Slicer against the stand-in engine: three models arranged, settings changed, sliced, Confirm
  Print opened and no print started; a queued plan; a missing file stopping the plan; no engine;
  Stop cancelling a slice; undo bringing back what the empty-the-plate step removed; the plate going to the AI with a message (35 checks,
  `tools/plan-check.js`). A scripted model sending a plan through the real chat loop gives a card and
  changes nothing else, a bad step is refused with its number, and slicing switched off refuses the
  tool (`tests/test_part_versions.py`). **Not run:** a real AI choosing these tools (the tests feed the tools
  the calls an AI would write), the real slicing engine on a plan.
- **AI settings, 11 December 2026:** a job's own AI and model, the three hint levels and a damaged saved value,
  against a scripted model and a second stand-in connection (`tests/test_ai_settings.py`: the chat is answered
  by the AI chosen for parts, an ordinary request is not, asking again uses the AI you pick, the cost limit
  uses the answering AI's price), and the card in Chromium with two stand-in local AIs at 1366 light, 1366
  dark and 390 px (`tools/ai-settings-check.js`, 27 checks). **Not run:** a real second AI answering for a
  job, or a real service's price for a job's model.
- **The suite** covers both wire formats, error messages, redirects, every safety limit and every
  setting with stand-in services and stand-in `claude` and `codex` programs.

An outline, a profile or a gear is built exactly from its points, with flat faces and sharp
corners where you drew them. Only joining, cutting and keeping parts uses the grid described above.

## Translating Deja Vu1

`tools/translate.py` is a tool for whoever translates the app ([how a round works](translating.md)). It sends the words through the AI you
connected in Deja Vu1 and checks every answer before writing it:

```bash
python3 tools/translate.py catalogue frontend/strings/en.json --to zh-CN   # fills frontend/strings/zh-CN.json
python3 tools/translate.py doc docs/getting-started.md --to ja    # writes docs/ja/getting-started.md
python3 tools/translate.py doc docs/getting-started.md --to de --dry-run   # counts only
```

A catalogue run sends only the keys the translation doesn't have yet. Code blocks, inline code,
placeholders such as `{file}`, HTML tags and link addresses never reach the AI: each is swapped for a
numbered mark and put back afterwards, and an answer that loses a mark is refused. Names in
`tools/translation-glossary.json` under "keep" (Deja Vu1, Klipper, G-code, PLA and others) must come
back as written. Screen names under "fixed" (Confirm Print, Needs you) are translated once, saved
in the glossary and reused. A text that fails the checks twice stays in English and the tool lists
it.

## In the online demo

No AI runs on the public demo page. A scripted helper answers a few requests (home, warm up, cool
down, pause, resume, cancel, fan, how the print is going) on the simulated printer, and says what
it is.
