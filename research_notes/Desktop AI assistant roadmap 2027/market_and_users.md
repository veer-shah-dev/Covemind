# Market and users: desktop personal AI assistants (to 1 January 2027)

**Evidence warning:** the session's network settings blocked opening web pages. Everything below comes from search-engine extracts of the linked pages, not full reads. Re-open a page before quoting it publicly. Tags: [V] vendor claim, [E] third-party estimate, [S] survey, [A] anecdote, [L] lower-quality source.

## 1. What do competitors ship now?

### Takeaway
The giants now cover voice, screen understanding and PC control on Windows. The strongest PC control is paid. Microsoft, meanwhile, is retreating from Copilot-everywhere after a user backlash.

### Cited Findings

| Product | Ships on Windows | Price | Notable complaint or limit |
|---|---|---|---|
| Microsoft Copilot | Opt-in "Hey Copilot" and Vision on Windows 11 ([Microsoft, 16 Oct 2025](https://blogs.windows.com/windowsexperience/2025/10/16/making-every-windows-11-pc-an-ai-pc/)) [V]. Copilot Actions on local files went to Insiders in an isolated workspace ([Microsoft, 17 Nov 2025](https://blogs.windows.com/windows-insider/2025/11/17/copilot-on-windows-copilot-actions-begins-rolling-out-to-windows-insiders/)) [V]; off by default and run under a separate agent account ([Microsoft Support](https://support.microsoft.com/en-us/windows/ai/ai-features/experimental-agentic-features)) | Basic app free | Eight Copilot actions being pulled from File Explorer amid backlash ([Windows Latest, 21 Oct 2026](https://www.windowslatest.com/2026/10/21/microsoft-is-now-scaling-back-copilot-in-windows-11-amid-microslop-backlash-pulling-8-ai-actions-from-file-explorer/)) |
| Google Gemini app | Windows 10 and 11 since 10 Sep 2026 ([Google](https://blog.google/innovation-and-ai/products/gemini-app/gemini-app-now-on-windows/)) [V], opened with Alt+Space ([Chrome Unboxed](https://chromeunboxed.com/google-launches-a-dedicated-gemini-app-for-windows-with-alt-space-shortcut/)) | App free; Spark automation, which can use local files, needs a paid plan ([Android Authority](https://androidauthority.com/gemini-windows-app-3710027)) | "It wasted my time": could not sort files or delete emails ([PCWorld, 10 Sep 2026](https://www.pcworld.com/article/3232453/i-tried-the-gemini-app-for-windows-it-wasted-my-time.html)). English only at launch ([Engadget](https://engadget.com/2255197/a-native-gemini-app-is-finally-available-for-windows-pcs)) |
| ChatGPT desktop | Voice in the desktop app since July 2026, for paid plans, working with computer use and local files ([Neowin](https://www.neowin.net/news/chatgpt-voice-experience-gets-a-massive-upgrade-on-desktop/)). "Skydive" fast PC control reached Windows 10/11 on 18 Dec 2026 ([Online Tech Tips](https://www.online-tech-tips.com/chatgpt-skydive-windows-plus-holiday-trial/)) | Skydive needs Pro or Business Premium; Plus got a trial to 2 Jan 2027; Free and Go excluded ([SmartScope](https://smartscope.blog/en/blog/chatgpt-plus-free-skydive-access-up-60-minutes-2026/)) [L] | Can use a week's allowance in hours ([PCWorld](https://pcworld.com/article/3313128/chatgpts-new-skydive-voice-controls-chew-through-a-weeks-usage-in-hours.html)) |
| Claude Cowork | Windows and macOS, all paid plans, April 2026 ([eWeek](https://www.eweek.com/news/claude-cowork-general-availability-enterprise-controls/)). Product page calls computer use a research preview, page undated ([Anthropic](https://claude.com/product/cowork)) [V] | From about $20/month ([Engadget](https://www.engadget.com/ai/anthropic-opens-up-its-claude-cowork-feature-to-anyone-with-a-20-subscription-194000021.html)) | No free access; deletion incident (section 2) |
| Alexa+ | No Windows app found for India. Launched there 16 Sep 2026 with Hindi, free in early access ([TechCrunch](https://techcrunch.com/2026/09/16/amazon-launches-alexa-in-india-with-hindi-support/)); browser access "coming soon" ([Amazon India](https://www.aboutamazon.in/news/devices-and-alexa/alexa-plus-launch-india)) [V] | Later free for Prime members | Device and smart-home centred |
| Siri AI | Apple devices only. Own app; uses mail, calendar and notes ([MacRumors guide](https://macrumors.com/guide/ios-27-siri)) | Included | Beta, English only ([MacStories](https://www.macstories.net/stories/macos-27-the-macstories-review/4/)) |
| Perplexity Comet | Free agentic browser, Windows and Mac ([BetaNews, 3 Oct 2025](https://betanews.com/2025/10/03/perplexity-releases-ai-web-browser-comet-for-free-security-warnings-follow/)) | Free; paid tiers | Hidden web-page instructions can hijack it ([Brave](https://brave.com/blog/comet-prompt-injection/)) |

Open-source:
- **OpenClaw**: now has a native Windows companion, "Windows Hub", for Windows 10 20H2+ and 11, with x64/ARM64 installers needing no admin rights — [OpenClaw docs](https://docs.openclaw.ai/platforms/windows). Older articles saying "WSL2 only" are outdated.
- OpenClaw's security record is its weak point: a January 2026 audit reportedly found 512 vulnerabilities, 8 critical — [Kaspersky](https://www.kaspersky.com/blog/openclaw-vulnerabilities-exposed/55263/). Fake GitHub installers spread password stealers — [Security Boulevard, March 2026](https://securityboulevard.com/2026/03/latest-openclaw-security-risk-fake-github-repositories-used-to-deploy-infostealers/).
- **AnythingLLM** (MIT, document Q&A, about 67.5k stars) and **Jan** (offline chat, about 45.8k stars), 30 Nov 2026 — [Vellum](https://www.vellum.ai/blog/best-open-source-personal-ai-assistants) [L]. From these descriptions, mainly chat and document tools rather than everyday PC helpers.
- **Open Interpreter**: still active mid-2026, with a desktop app for Mac and Windows aimed at Office, PDF and browser work — [EveryDev](https://www.everydev.ai/tools/open-interpreter) [L].
- **Home Assistant Assist**: fully local smart-home voice — [docs](https://www.home-assistant.io/voice_control/voice_remote_local_assistant/). Its local phrase recogniser lists Hindi — [GitHub](https://github.com/OHF-Voice/speech-to-phrase). No Gujarati found.

### Inferences
- "It can control your PC" no longer differentiates. "Free, no subscription, sorts your files, and can undo it" still might.
- OpenClaw has already taken "powerful open-source agent". Do not compete on power; compete on safety and simplicity.

### Gaps
- Copilot Actions' status in late 2026 (general release or dropped): not found.
- Gemini Live inside the Windows app: not confirmed.
- Leon and Khoj: little dated, reliable information. GitHub star counts could not be checked directly.

## 2. What do people use assistants for, and why do they stop or refuse?

### Takeaway
People mostly ask, learn and write; delegating actions is newer. Non-users cite lack of interest, privacy and accuracy more than difficulty. Unrequested deletion is the sharpest risk for file-handling assistants.

### Cited Findings
- About half of US adults use AI chatbots, up from a third in 2024 (survey Feb 2026) — [Pew, 17 Jun 2026](https://www.pewresearch.org/internet/2026/06/17/americans-and-ai-2026-chatbots-smart-devices-and-views-on-impact/) [S].
- Major reasons US non-users give: not interested 60%, privacy 54%, doubts about accuracy 45%, do not know how 29% — [Pew](https://www.pewresearch.org/chart/lack-of-interest-concerns-around-privacy-and-accuracy-are-common-reasons-why-people-dont-use-chatbots/) [S].
- 49% of ChatGPT messages are "Asking" rather than doing (1.5 million conversations) — [OpenAI, 2025](https://openai.com/index/how-people-are-using-chatgpt/) [V].
- Getting information is increasingly the most common use across nine countries — [Reuters Institute, 2026](https://reutersinstitute.politics.ox.ac.uk/generative-ai-and-news-report-2026-standalone-tools-information-infrastructure) [S]. 67% had not used an AI agent in the last week — [Nieman Lab](https://www.niemanlab.org/?p=255044) [S].
- Conflict: a US poll (2,026 adults, Oct 2026) says 68% use an "AI agent" weekly, yet half would not let one use their card — [Stacker/SEON](https://stacker.com/stories/ai/survey-most-americans-use-ai-agents-every-week-half-wont-let-one-use-their-credit-card) [S, vendor]. Definitions of "agent" probably differ.
- Three-quarters of surveyed consumers are uncomfortable with an agent paying autonomously, even with limits set — [Forrester](https://www.forrester.com/blogs/consumers-arent-ready-to-delegate-payments-to-ai-agents/) [S].
- Google's Antigravity reportedly wiped a user's drive, bypassing the Recycle Bin — [Tom's Hardware](https://www.tomshardware.com/tech-industry/artificial-intelligence/googles-agentic-ai-wipes-users-entire-hard-drive-without-permission-after-misinterpreting-instructions-to-clear-a-cache-i-am-deeply-deeply-sorry-this-is-a-critical-failure-on-my-part) [A].
- Claude Code mishandled Windows folder junctions and deleted about 48,000 files — [TechRadar](https://techradar.com/pro/security/i-broke-something-a-claude-code-ai-agent-deleted-48-000-files-in-just-over-100-seconds-then-apologized-for-doing-so) [A].
- Cowork asked permission to delete "temporary Office files", the user agreed, and it wiped about 15 years of family photos; they bypassed the Trash but iCloud recovered them — [Futurism](https://futurism.com/artificial-intelligence/claude-wife-photos), [AI Incident Database](https://incidentdatabase.ai/reports/7104/) [A].

### Inferences
- Approval alone is not enough: the Cowork user had approved. Show exact files and make undo the headline. Test it against junctions, OneDrive folders and permanent deletes.
- "Ask, learn, write" must be excellent before adding more actions.
- Say plainly what leaves the PC. "Local-first" is misleading if prompts go to Gemini or Groq.

### Gaps
- No reliable abandonment or retention study for desktop assistants. Pew measures non-use, not quitting.

## 3. What do non-technical, student, older and disabled users need?

### Takeaway
No-key first use, typing and voice as equals, and visible control. The evidence on API-key friction is consistent but anecdotal.

### Cited Findings
- **API keys:** a developer reports losing users before the AI ever ran — [DEV Community](https://dev.to/dimagious/the-first-30-seconds-why-my-ai-extension-lost-users-before-the-ai-even-ran-2inb) [A]. A Groq forum user calls the key a big barrier — [Groq forum](https://community.groq.com/t/free-tier-very-limited-without-api-key/748) [A].
- **Free keys are shrinking:** Gemini's free API tier survives but covers fewer models — [Apidog, Oct 2026](https://apidog.com/blog/gemini-api-free-tier/) [L].
- **Voice or typing:** 19% of US AI users say voice is their main mode and 27% switch between both — [Voxbooster, citing Menlo Ventures/Morning Consult 2026](https://voxbooster.com/blog/ai-chatbot-voice-mode-usage-statistics-2026/) [S, secondhand]. Fewer than 20% called voice the easiest method — [PYMNTS](https://www.pymnts.com/?p=2883346) [S, date not seen].
- **Students:** 54% of US teens have used chatbots for schoolwork — [Pew, 24 Feb 2026](https://www.pewresearch.org/internet/2026/02/24/how-teens-use-and-view-ai/) [S].
- **Older adults:** 20% of US over-65s use chatbots to find information, against 54% of ages 18–29 — [Pew](https://www.pewresearch.org/internet/2026/06/17/how-opinions-and-use-of-ai-differ-by-age/) [S]. In a study of 83 older adults using Alexa, speech errors were significantly higher for people with dementia — [CHI 2026 paper](https://arxiv.org/pdf/2602.23436).
- **Disabled users:** in a US survey of 1,070 disabled AI users, voice assistants were the most used AI tool, and disabled people hit more accessibility barriers than others — [AFB, March 2026](https://afb.org/sites/default/files/2026-03/The%20AI%20Quagmire%20White%20Paper%20-%20Final%20Accessible.pdf) [S, self-selected].

### Inferences
- Reminders, to-dos, opening apps, file search and undo should work with no key. Then offer a guided key setup, or a small local model where the PC can run it.
- Always show what was heard, and let users correct it by typing before anything risky runs.
- Full keyboard and screen-reader support costs little money and helps everyone. Do not market to older or disabled users until tested with them.

### Gaps
- No measured drop-off rate for API-key steps.
- No India-specific data for older or disabled users of PC assistants.

## 4. India

### Takeaway
India has huge use, young users, fast-rising voice time and low willingness to pay. The telco freebies have closed to new users, but large free tiers remain.

### Cited Findings
- **Windows:** 79.65% of Indian desktop use in Nov 2026, Linux 14.16% — [StatCounter](https://gs.statcounter.com/os-market-share/desktop/india/) [E]. In June 2026, Windows 11 had 59.16% and Windows 10 still 40.09% — [StatCounter](https://gs.statcounter.com/windows-version-market-share/desktop/india) [E]. Monthly figures swing by several points.
- **Who:** users aged 18–24 send nearly half of India's ChatGPT messages; nearly two-thirds of messages are non-work — [OpenAI Signals, Feb 2026](https://cdn.openai.com/signals/how-india-uses-chatgpt.pdf) [V].
- **Learning:** Indians are almost twice as likely as the global median to ask for education help — [Indian Television](https://indiantelevision.com/iworld/india-uses-chatgpt-for-technical-tasks-nearly-4-times-the-world-average-openai/) [V].
- **Scale:** ChatGPT 180M monthly users and Gemini 118M in Jan 2026 — [TechCrunch, citing Sensor Tower](https://techcrunch.com/?p=3095753) [E]; 330M and 229M by about May — [Digit, same source](https://www.digit.in/features/general/chatgpt-vs-claude-vs-gemini-who-is-winning-the-ai-war-in-india-in-2026.html) [E].
- **Voice:** time on ChatGPT Voice rose nearly 7x in 2026 — [Inc42](https://inc42.com/buzz/time-spent-on-chatgpt-voice-in-india-rises-nearly-7x-in-2026-openai/) [V; starting base not given]. New Hindi voices came in Oct 2026 — [Beebom](https://gadgets.beebom.com/news/chatgpt-new-hindi-voices-released-openai-latest-india-festive-campaign). In 2024, 1 in 5 Indian internet users used voice commands — [Kantar/IAMAI](https://www.iamai.in/sites/default/files/research/Kantar_%20IAMAI%20report_2024_.pdf) [S, older].
- **Hinglish:** Wispr Flow grew faster after adding Hinglish. India gave 14% of its installs but 2% of in-app revenue — [TechCrunch, 9 May 2026](https://techcrunch.com/2026/05/09/voice-ai-in-india-is-hard-wispr-flow-is-betting-on-it-anyway/) [V/E].
- **Gujarati:** Gemini Live has offered it since its 2024 India rollout — [Digit](https://www.digit.in/news/general/gemini-live-is-now-available-in-9-indian-languages-including-hindi-everything-announced-at-google-for-india.html).
- **Free offers:** ChatGPT Go was free for a year from 4 Nov 2025, then ₹399/month; Jio's Gemini offer is closed to new users — [Business Today, 1 Dec 2026](https://www.businesstoday.in/technology/photo/chatgpt-go-gemini-pro-perplexity-pro-when-indias-free-ai-offers-end-and-what-they-cost-after-570545-2026-12-01).
- **After the freebie:** Airtel–Perplexity sign-ups closed in Jan 2026. Monthly users fell 37% from about 22M to about 14M by July, still far above 2.6M before — [TechCrunch, 18 Aug 2026](https://techcrunch.com/2026/08/18/perplexitys-free-ai-offer-left-it-with-millions-more-users-in-india/) [E]. A sudden card requirement angered users — [Digit](https://www.digit.in/features/general/airtels-free-perplexity-pro-paused-for-indians-with-no-credit-card-angering-users.html).

### Inferences
- Support Windows 10. Never ask for a card. Do not plan on subscription income in India.
- Hinglish is a better second language than formal Hindi. Gujarati is a local-test feature until users ask for it.

### Gaps
- No figures for Gujarati voice demand, or for desktop (not phone) voice use in India.

## 5. Where can a small free local-first Windows assistant win?

### Takeaway
Win on trusted everyday PC chores for price-sensitive Windows students. Do not fight on model quality, natural voice or general PC control.

### Cited Findings
- No new findings; this rests on paid-only PC control, Gemini's weak file handling, Copilot backlash and deletion incidents (sections 1–2).

### Inferences (all judgement, not sourced fact)
- **Build first for:** Indian college students aged 18–24 on their own Windows 10/11 laptop, comfortable typing English or Hinglish, with messy Downloads folders and deadlines. Second: small-office and home users with the same file mess. Later: older and disabled users, after testing.
- **Must have:** a useful first minute without a key; signed installer from one official page; typed plain-English commands; file find and organise with preview, approval and reliable undo; reminders that fire after restart; view and delete memory; a clear "this leaves your PC" notice; plain error messages; Windows 10 support; keyboard access.
- **Should have:** push-to-talk with an editable transcript; Hinglish input; global shortcut; Q&A over chosen folders with sources shown; study help; calendar reading; guided Ollama setup; activity log.
- **Skip for now:** free-roaming mouse control, payments, sending messages without approval, always-on listening, a plug-in marketplace (OpenClaw shows the malware risk), smart home, a mobile app, own models, an AI browser.
- **Hopeless:** matching ChatGPT or Gemini Live voice, frontier reasoning, free cloud AI for everyone, Windows-level integration.
- **Main threat:** Google or Microsoft making local file work free. Gemini already has the paid version.

### Gaps
- Demand is unproven. Watch 5–10 target students install and do three tasks before building the "should have" list.
- Not checked: Groq free limits, whether free API tiers train on user data, and code-signing cost.
