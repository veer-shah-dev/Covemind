# Covemind User Guide

Covemind is a personal assistant that lives on your Windows PC. You talk to it (by typing or
voice), and it can chat, remember things you tell it, set reminders, keep your to-do list, find
and organize files, look things up on the web and open apps for you.

It **always asks before doing anything risky**, and you can see everything it did.

---

## 1. Install

1. Download **Covemind-Setup-<version>.exe** from the releases page and run it.
   - If Windows SmartScreen says "Windows protected your PC", choose **More info → Run anyway**.
     (This appears until the installer is code-signed.)
2. Start **Covemind** from the Start menu or the desktop shortcut.
3. The first start can take up to a minute.

Covemind keeps running in the **system tray** (bottom-right, near the clock) when you close the
window. Press **Ctrl + Shift + J** to show or hide it. To exit completely, right-click the tray
icon → **Quit Covemind**.

## 2. First-run setup (2 minutes)

The setup wizard opens automatically:

1. **About you** — your name and city (for greetings and weather).
2. **Add AI (optional)** — reminders, to-dos, weather, finding files and opening apps work without
   it. You need it to chat, and to use Hinglish or your own words. Press **Next** to do it later, or
   pick one:
   - **Google Gemini** (recommended, free tier): click **Get a key**, sign in with Google, create a
     key, paste it and press **Save key**. Covemind tests it first and tells you if something is wrong.
     On the free plan Google may use your messages to improve its products, and people may read some
     of them, so don't share private things. Google requires users to be 18 or older.
   - **Groq** (fast, free tier) or **OpenAI** (paid) work the same way.
   - **Local AI (Ollama)**: fully private and offline. Install Ollama, run `ollama pull llama3.2`,
     then choose **Use local AI**. Needs a reasonably powerful PC.
3. **Privacy & permissions** — what stays on your PC and what is sent to the AI.
4. **Ready check** — shows what works on your PC. Everything in this list is optional.

You can reopen the wizard any time with **Setup**, and change everything in **Settings**.

## 3. Things to try

| Say or type | What happens |
|---|---|
| "Remind me in 20 minutes to call Mom" | Sets a reminder (Windows notification when it's time) |
| "Remind me to call Mom at 6" / "Wake me up tomorrow at 7 am" | Sets it for that time. If the time is unclear, Covemind asks instead of guessing |
| "Remind me to take my medicine every day at 9 pm" | Repeats until you cancel it. Also works with weekdays ("every Monday and Friday at 5 pm") and "every 2 hours" |
| "Show my reminders" | Lists them. Cancel one with the **✕** next to it at the top |
| "Add buy milk to my to-do list" / "Show my to-do list" | Manages your to-dos (also in the bar at the top) |
| "kal subah 7 baje utha dena" / "volme ful kro" / "remnd me in 10 min" | Casual words, typos and Hinglish work too (this needs the AI from setup). The AI answers in your language; the app's own short questions are in English |
| "Will it rain tomorrow?" | Weather now and for the next two days |
| "WhatsApp Priya that I'm not coming tomorrow" | Opens WhatsApp with the message ready. **You** choose the chat and press send; Covemind never sends by itself |
| "The screen is too bright" / "turn on dark mode" | Opens the right page of Windows Settings; you change it there |
| "How much battery is left?" / "Why is my laptop slow?" | Battery level, memory use and the heaviest apps |
| "Give me my daily briefing" | Weather, your tasks and PC status |
| "Summarize https://…" | Reads and summarizes a web page |
| "Find PDF files in my Downloads" | Searches your files |
| "Preview organizing my Downloads folder" | Shows what would be moved, without changing anything |
| "Clean up my Downloads folder" | Asks your permission, then sorts files into folders (can be undone) |
| "My favourite colour is teal" … later "What's my favourite colour?" | Covemind remembers |
| "Forget my favourite colour" | Removes it from memory |
| "What time is it?" | Instant answer, no AI needed |

The **1-Click Daily Routines** at the top run common requests for you.

**Simple view** (default) shows routines, your to-dos and reminders and the chat. **Advanced
view** (top bar) adds a timeline of each step Covemind takes and live system metrics.

## 4. Permissions — Covemind asks first

When a request would change something (write or delete a file, run code, type into another app,
change a setting), a **permission card** shows exactly what will run:

- **Allow** — do it once. **Don't allow** — nothing happens.
- **Always allow this action** — only offered for low-risk actions. High-risk actions always ask.
- Remove saved permissions any time in **Settings → Saved permissions**.

Covemind never reads password files, SSH keys or browser data, and after it reads something from
the web it asks again before taking actions (a web page can't trick it into acting on its own).

## 5. Activity

**Activity** (top bar) lists everything Covemind did on your PC — every tool it ran, anything that
was blocked, and every permission you gave. Click an entry for details.

## 6. Voice (optional)

- Click the **microphone** to speak, or hold **F9** when Covemind is listening.
- **Voice on/off** (top bar) makes Covemind read replies aloud.
- By default Covemind uses the offline Windows voice. You can choose the online Microsoft Edge
  voice in **Settings → Voice**.
- Speech recognition works offline when the voice add-on is installed. Using Google's free online
  recognition is off by default (it sends your audio to Google) and can be enabled in Settings.

## 7. Settings

- **AI providers** — add or replace keys (they are stored in Windows Credential Manager and never
  shown again), choose the main AI. If one provider is down, Covemind automatically uses another.
- **Reminders** — Covemind starts with Windows, hidden in the tray, because reminders can only ring
  while it is running. Turn that off here if you prefer; missed reminders then show the next time
  you open it. They also can't ring while the PC is off or asleep: those show once it is back.
- **Saved permissions**, **Voice**, **App lock PIN** (protects the browser version),
  **crash reports** (off by default) and **Export diagnostics**.

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| "Covemind could not start" | Click **Try again**. If it keeps failing, use **Open logs folder** and send the logs. |
| Replies say every AI provider is unavailable | Check your internet, then **Settings → AI providers → Test**. Your key may be expired or over quota. |
| A reminder didn't ring | Check that Covemind was running (tray icon), that **Settings → Reminders → Start Covemind with Windows** is on, and that Windows "Do not disturb" is off. |
| A reply is wrong or Covemind did the wrong thing | Check **Activity** to see what it did; most actions can be undone (e.g. folder organization). |
| Need help | **Settings → Export diagnostics** creates a zip without your keys, memories or conversations. |

## 9. Uninstall

Turn off **Settings → Reminders → Start Covemind with Windows** in Covemind first, so no start-up
entry is left behind. Then **Windows Settings → Apps → Covemind → Uninstall.** Your data is kept in
`%LOCALAPPDATA%\Covemind` in case you reinstall; delete that folder to remove it completely, and
remove the "Covemind/…" entries in **Credential Manager → Windows Credentials**.
