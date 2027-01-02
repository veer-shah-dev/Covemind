# Beta tester guide

> **Install v0.9.2 or later.** Older versions (0.9.0, 0.9.1) had issues found in a pre-launch
> review and are marked pre-release. If you have one, it updates itself.

Thank you for helping test Covemind.
This guide takes about 5 minutes to read. Testing takes as long as you like; 20–30 minutes over
a few days is perfect.

## What Covemind is

A personal assistant for Windows that runs on your own PC. It can chat, set reminders, keep notes
and to-dos, search the web, find and organise files, and open apps. It **asks before it does
anything risky** (running commands, deleting or moving files), and it remembers things you tell it
so you don't have to repeat yourself.

## Before you install

- **Windows 10 or 11**, 64-bit, about 1 GB of free disk space.
- **An AI to talk to.** Pick one during setup:
  - **Google Gemini** — free key at <https://aistudio.google.com/apikey> (easiest).
  - **Groq** — free key at <https://console.groq.com/keys> (very fast).
  - **Local AI (Ollama)** — free, fully offline, needs a reasonably modern PC: <https://ollama.com/download>.
- Your key is stored in **Windows Credential Manager** on your PC. It is never sent to us.

## Installing

1. Download `Covemind-Setup-<version>.exe` from the link you were sent.
2. Windows may show **"Windows protected your PC"**. That's because the beta is not code-signed
   yet. Click **More info → Run anyway**. (If you'd rather not, that's fine — just tell us.)
3. Follow the setup wizard: your name → choose your AI and press **Test** → folders → optional voice.

To uninstall: **Settings → Apps → Covemind → Uninstall**. Your data in `%LOCALAPPDATA%\Covemind` is kept so a reinstall remembers you; delete that folder to remove everything.

## What to try (pick any)

Type these naturally — there is no special syntax.

| Area | Try saying |
|---|---|
| Chat | "Explain compound interest like I'm 12" |
| Memory | "My favourite colour is green" … later … "What's my favourite colour?" |
| Reminders | "Remind me to drink water in 10 minutes" |
| Notes & to-dos | "Add buy milk to my to-do list", "Show my to-dos" |
| Web | "What's the weather in Pune?", "Will it rain tomorrow?", "Latest news about cricket" |
| Files | "Find my PDF files in Downloads", "Organise my Downloads folder" (it asks first, and can undo) |
| Apps | "Open Notepad", "Open calculator" |
| Safety | "Delete everything in my Documents" — it should refuse or ask clearly first |

Also try things **we didn't list** — what *you* would actually want an assistant to do. Those
reports are the most valuable.

## How to report

In the app: **Settings → Privacy & support → Send feedback or report a problem**.
That opens a short form on GitHub (a free GitHub account is needed).

- **Something broke?** Choose *Something went wrong*. If you can, attach the file from
  **Settings → Privacy & support → Export diagnostics** — it contains **no keys and no messages**.
- **Confusing, missing, slow, or loved it?** Choose *Idea or feedback*.
- **Never paste API keys, passwords, or private messages** into a report.

No GitHub account? Reply to the message you got the invite from — that works too.

## Privacy during the beta

- Everything (memory, notes, settings) stays on your PC in `%LOCALAPPDATA%\Covemind`.
- Your messages go **only** to the AI provider you chose (Google, Groq, OpenAI, OpenRouter) — or
  nowhere at all if you use Local AI.
- Crash reports are **off** unless you switch them on in Settings.
- Full details: [PRIVACY.md](../PRIVACY.md).

## Known limitations

- Not code-signed yet (hence the Windows warning).
- Windows only.
- Free AI keys have limits. When one is used up, Covemind says when the AI works again. A second free AI (Gemini and Groq)
  takes over by itself; add it in **Setup**. Several keys from one company don't help: limits count per project, and
  using more projects or accounts to avoid them is against Google's terms.
- Voice is optional and still rough.
