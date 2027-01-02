# Covemind Privacy Policy

_Last updated: 2027-01-01 · Applies to the Covemind desktop app (beta)._

Covemind is designed to keep your information on your own computer. This page explains exactly what
is stored, what leaves your PC, and how to delete it.

## What stays on your computer

| Data | Where | Notes |
|---|---|---|
| Conversations (recent history) | `%LOCALAPPDATA%\Covemind\memory` | Passwords, keys, card numbers and similar are redacted before saving |
| Long-term memories (preferences, facts you share) | same | Only stored for meaningful messages; never credentials; "forget …" deletes them |
| Reminders, to-dos, settings, activity log | `%LOCALAPPDATA%\Covemind` | Activity entries have secrets masked |
| AI provider API keys | Windows Credential Manager ("Covemind/…") | Protected by your Windows login; never shown again in the app |
| Memory encryption key | `%LOCALAPPDATA%\Covemind\security` | Protected with Windows DPAPI (only your Windows account can unlock it) |
| Logs | `%LOCALAPPDATA%\Covemind\logs` | Used for troubleshooting; never uploaded automatically |

Nobody else — including the makers of Covemind — can access this data. There are no accounts and no
server of ours involved.

## What leaves your computer

1. **Your messages go to the AI provider you choose** (Google Gemini, Groq or OpenAI), together
   with relevant memories and recent conversation needed to answer, and descriptions of the tools
   Covemind can use. Everyday commands that Covemind understands by itself (such as "remind me in
   20 minutes to call Mom") are not sent for an answer, but they are part of the recent conversation
   that goes along with a later message. Adding an AI is optional; without one, nothing is sent to an
   AI provider. If you add more than one, the others answer when your main AI can't, so they get
   those messages. With **Local AI (Ollama)**, the AI runs on your PC. What the providers say they do
   with your messages (checked January 2027; their pages have the current rules):
   - **Google Gemini, free plan:** Google may use your messages and the answers to improve its
     products, and people may read some of them. Google says these are first disconnected from your
     account and key, and asks you not to send sensitive, confidential or personal information. Users
     must be 18 or older. [Google's terms](https://ai.google.dev/gemini-api/terms)
   - **Groq:** does not train AI on your messages; may keep some for up to 30 days to fix problems or
     stop misuse. [Groq: your data](https://console.groq.com/docs/your-data)
   - **OpenAI:** does not train AI on your messages unless you allow it; may keep them for up to
     30 days to check for misuse. [OpenAI: your data](https://developers.openai.com/api/docs/guides/your-data)
2. **Web tools** (search, reading pages, weather, news) contact the websites involved, like a
   browser would.
3. **Voice**: the default Windows voice works offline. The optional Microsoft Edge voice sends
   the reply text to Microsoft to generate audio. Speech recognition is offline when the voice
   add-on is installed; the optional Google speech recognition (off by default) sends your
   recorded audio to Google.
4. **Crash reports** are **off by default**. If you turn them on in Settings, error reports (with
   secrets, request data and local variables removed) are sent to the developers' error tracker.
5. **Updates**: the app checks the project's GitHub releases for new versions.

Covemind has **no analytics, advertising or tracking**.

## Exporting diagnostics

**Settings → Export diagnostics** creates a zip on your PC that you can choose to share for
support. It contains system information, settings, which providers are configured (yes/no only),
recent activity and log excerpts with credentials redacted. It does **not** contain your API
keys, memories, conversations or file contents.

## Deleting your data

- Say "forget …" to remove specific memories, or **Reset** to clear the current session.
- Uninstalling keeps your data so you can reinstall. To delete everything, remove
  `%LOCALAPPDATA%\Covemind` and the "Covemind/…" entries in Windows Credential Manager.

## Contact

Questions about privacy: open an issue on the project's GitHub page.
