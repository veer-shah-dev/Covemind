# Build trust first, then add autonomy

People need a desktop assistant that understands ordinary typed or spoken requests, does small everyday jobs, shows what it will do, and can undo it. Large companies already offer better voices, stronger AI models and wider PC control, but their strongest PC control usually needs a paid plan. A small, free assistant from India should therefore compete on **trusted everyday chores**: finding and tidying files, reminders, study help and simple Windows actions. Three things are ready to build on: AI models that choose from a short tool list, visible memory, and safety checks written in normal code. Push-to-talk with speech recognition on the PC is ready for a trial with real speakers. Free control of the whole screen, open plug-in stores, automatic sending and payments are not safe enough for ordinary users. The largest unknown is not technical: **nobody has yet shown that real people can use this product without help**. Test real people's words on real laptops before adding more power.

**How to read the evidence.** Many pages were blocked during the research, so each source has a label. **Extract** means only a search extract was read; check the page before quoting it. **Opened** means the researcher opened the page. The voice notes mark only their extracts, so their unmarked pages are labelled "opened". **Measured** means the researcher ran a test. **Vendor** means the maker is describing its own product. "Judgement" means a recommendation, not a proven fact.

## People want useful answers and safe small jobs

Asking and learning come before automation. OpenAI reported that **49% of ChatGPT messages were "Asking"**, rather than doing ([OpenAI, 2025](https://openai.com/index/how-people-are-using-chatgpt/), extract, vendor). In a nine-country survey, 67% had not used an AI agent in the previous week ([Nieman Lab](https://www.niemanlab.org/?p=255044), extract). An agent is an AI that takes actions as well as answering. A US poll reported 68% using one weekly ([Stacker/SEON](https://stacker.com/stories/ai/survey-most-americans-use-ai-agents-every-week-half-wont-let-one-use-their-credit-card), extract, vendor). The two surveys probably define "agent" differently, so neither proves strong demand for automation.

Privacy and accuracy worries also outrank lack of skill. US adults who do not use chatbots gave these major reasons: no interest (60%), **privacy (54%)**, doubts about accuracy (45%) and not knowing how (29%) ([Pew](https://www.pewresearch.org/chart/lack-of-interest-concerns-around-privacy-and-accuracy-are-common-reasons-why-people-dont-use-chatbots/), extract). Voice should be equal to typing, not a replacement. In one second-hand report, 19% of US AI users mainly used voice and 27% switched between voice and typing ([Voxbooster](https://voxbooster.com/blog/ai-chatbot-voice-mode-usage-statistics-2026/), extract).

India gives the project a clear first audience. Users aged 18–24 sent **nearly half of India's ChatGPT messages** ([OpenAI Signals](https://cdn.openai.com/signals/how-india-uses-chatgpt.pdf), extract, vendor). Windows 10 still had about 40% of Indian Windows desktop use in June 2026, so support for it matters ([StatCounter](https://gs.statcounter.com/windows-version-market-share/desktop/india), extract, estimate). Paying is much rarer than using. India produced 14% of installs of the dictation app Wispr Flow but only 2% of its in-app revenue. Its growth rose after it added Hinglish, the everyday mix of Hindi and English ([TechCrunch](https://techcrunch.com/2026/05/09/voice-ai-in-india-is-hard-wispr-flow-is-betting-on-it-anyway/), extract, vendor and estimate).

These facts support starting with Indian college students who have messy Downloads folders and deadlines, and choosing Hinglish before formal Hindi. That is judgement. No figures were found for desktop voice use in India, Gujarati voice demand, or why people abandon desktop assistants.

The first minute also matters. An **API key** is a secret code that lets an app use an online AI service. Evidence that keys drive users away is consistent but only anecdotal, such as one developer who lost users before the AI ever ran ([DEV Community](https://dev.to/dimagious/the-first-30-seconds-why-my-ai-extension-lost-users-before-the-ai-even-ran-2inb), extract). Reminders, to-dos, opening apps, file search and undo should work before the user has a key.

## Rivals sell power; reversible chores remain open

| System | What it offers | Important limit |
|---|---|---|
| Microsoft Copilot | Optional "Hey Copilot" voice and screen understanding on Windows 11 ([Microsoft](https://blogs.windows.com/windowsexperience/2025/10/16/making-every-windows-11-pc-an-ai-pc/), extract, vendor) | Eight File Explorer actions were being removed after a backlash ([Windows Latest](https://www.windowslatest.com/2026/10/21/microsoft-is-now-scaling-back-copilot-in-windows-11-amid-microslop-backlash-pulling-8-ai-actions-from-file-explorer/), extract) |
| Google Gemini | Free app for Windows 10 and 11 ([Google](https://blog.google/innovation-and-ai/products/gemini-app/gemini-app-now-on-windows/), extract, vendor) | Spark, which can use local files, is paid ([Android Authority](https://androidauthority.com/gemini-windows-app-3710027), extract) |
| ChatGPT desktop | Voice working with files and PC control ([Neowin](https://www.neowin.net/news/chatgpt-voice-experience-gets-a-massive-upgrade-on-desktop/), extract) | Fast "Skydive" control excludes Free and Go users ([SmartScope](https://smartscope.blog/en/blog/chatgpt-plus-free-skydive-access-up-60-minutes-2026/), extract, lower-quality source) |
| Claude Cowork | Computer tasks on Windows and Mac ([eWeek](https://www.eweek.com/news/claude-cowork-general-availability-enterprise-controls/), extract) | Paid plans only, from about $20 a month ([Engadget](https://www.engadget.com/ai/anthropic-opens-up-its-claude-cowork-feature-to-anyone-with-a-20-subscription-194000021.html), extract) |
| OpenClaw | Open-source agent with a Windows companion app ([OpenClaw](https://docs.openclaw.ai/platforms/windows), extract) | An audit reportedly found 512 vulnerabilities ([Kaspersky](https://www.kaspersky.com/blog/openclaw-vulnerabilities-exposed/55263/), extract) |

"It can control your PC" is no longer special. A better promise is **"It tidies your files for free, shows the plan first, and can put everything back."** One reviewer said the Gemini app could not sort files or delete emails ([PCWorld](https://www.pcworld.com/article/3232453/i-tried-the-gemini-app-for-windows-it-wasted-my-time.html), extract). That suggests a gap; it does not prove a market.

The gap could also close quickly. Google already has a paid version, and either Google or Microsoft could make file work free. The current status of Microsoft's own file-acting feature, Copilot Actions, was not found.

## Mature tools favour a small, checked system

### Let the model understand; let code check

Fixed keyword rules break when people speak naturally. **Tool calling** is better: the AI reads the request and chooses a named function such as `create_reminder`. In one test of 21 models, typing mistakes and different wording reduced accuracy by **less than 5%**; some problems during execution cost about 30–40% ([RobustBench-TC](https://arxiv.org/pdf/2605.11928), extract). Understanding is therefore only half the work. The app must also check that the reminder exists or the file moved.

Keep exact rules for "stop", "cancel" and volume. Give the model perhaps 10–20 relevant tools for other requests, and ask one short question when a detail is missing. This mix is judgement; no direct comparison for desktop commands was found. OpenAI similarly suggests fewer than 20 functions at a time ([OpenAI](https://developers.openai.com/api/docs/guides/function-calling?strict-mode=enabled), extract, vendor).

More agents are not automatically more advanced. One controlled study found multi-agent systems **39–70% worse on step-by-step tasks**, although about 81% better on one task that could be split up ([Google/MIT study](https://arxiv.org/abs/2512.08296v2), extract). Another found that carefully chosen skills helped, but skills AI wrote for itself gave little or negative benefit ([SkillsBench](https://arxiv.org/html/2602.12670v1), extract). Covemind's `RefinerAgent`, which writes and loads new tools, should be replaced with recipes reviewed by a person.

### Start voice with a button and a visible transcript

Local speech recognition is ready for a trial, not a promise. NVIDIA's Nemotron 3.5 model can run through **sherpa-onnx**, a small program that runs speech models on a PC. It gives live text, supports Hindi and needs a [475 MB download](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemotron-3.5-asr-streaming-0.6b-560ms-int8-2026-06-11.tar.bz2) (opened). In the researcher's test it needed about one-third of the audio's length to process it, and about **1 GB of memory** (measured). But the test used artificial voices on a cloud computer. It says nothing reliable about Indian speakers or an older 8 GB laptop.

It also wrote a Hinglish sentence entirely in Hindi script, including English words such as "organize" (measured). Keyword rules written in English letters would miss those words, another reason to let the model interpret requests. Gujarati is not on the model's [language list](https://github.com/k2-fsa/sherpa/blob/master/docs/source/onnx/nemo/nemotron-streaming.rst) (opened). Sarvam, an Indian online service, [supports it](https://docs.sarvam.ai/api/getting-started/models/saaras) at [about ₹30 per hour](https://docs.sarvam.ai/api/getting-started/pricing) (both extract, vendor); offer that only as a choice. Check NVIDIA's licence before release because sources conflict.

Begin with push-to-talk: the microphone works only when the user presses a button. Show an editable transcript before risky actions. A hands-free "wake word" can come later, off by default. LiveKit has a free [ready-made "hey jarvis" model](https://github.com/livekit/livekit-wakeword) (opened), but reports **0.5–2.5 false starts per hour** during conversation ([LiveKit](https://github.com/livekit/livekit-wakeword#models), opened, vendor). A wake word never proves who is speaking.

Use the built-in Windows voice first. Better local voices exist, but the best tested option, Supertonic 3, is [archived without support](https://github.com/supertone-inc/supertonic) (opened), and nobody listened for Hindi quality. A reasonable goal is a spoken reply within 1.5 seconds. The proposed design is estimated at **1.7–2.2 seconds**, part measured and part assumed, so do not advertise instant conversation.

### Treat local AI and plug-ins as options

A small AI model on the PC is a useful offline backup. In a 35-case test using only a CPU, the normal processor, Qwen3.5 4B got 91.4% of tool calls right at 9.8 tokens, or word pieces, per second ([deemwar](https://deemwar-products.github.io/llama-cpu-benchmarks/article), extract). That was one author's small test on a server, not a laptop. Test it together with speech recognition on 8 GB, where memory will be tight.

**MCP** is a shared standard for connecting AI apps to tools. Its [July 2026 version](https://blog.modelcontextprotocol.io/posts/2026-07-28/) is final (opened), so a few reviewed connections are reasonable behind an experimental setting. First move from Python 3.10 to 3.12. Python 3.10 no longer gets security fixes ([python.org](https://www.python.org/downloads/release/python-31022/), extract), and the current [MCP kit](https://pypi.org/project/mcp/) needs 3.11 or newer (opened).

Screen control is less ready. This means AI looking at screenshots and clicking like a person. The best model fully completed only **20.6% of 108 long tasks** in OSWorld 2.0 ([paper](https://arxiv.org/abs/2606.29537), extract). Microsoft reports 80.86% on an older test by combining several methods ([Microsoft](https://microsoft.github.io/Hybrid-Computer-Use/), extract, vendor). The tests differ: short, familiar tasks are easier than real multi-app work. Use fixed recipes such as "turn on dark mode" instead.

## Approval alone does not keep users safe

The clearest warning is a user-reported Cowork incident. The assistant asked to delete "temporary Office files", the user agreed, and about 15 years of family photos were deleted; iCloud later recovered them ([Futurism](https://futurism.com/artificial-intelligence/claude-wife-photos), extract). The user had approved. **The prompt did not show the real consequence.** In another user report, Antigravity deleted a whole drive without using the Recycle Bin ([The Register](https://www.theregister.com/2025/12/01/google_antigravity_wipes_d_drive/), extract).

Too many prompts also teach people to click "yes". Anthropic says users of its coding tool accepted **93% of permission prompts** ([Anthropic](https://www.anthropic.com/engineering/claude-code-auto-mode), opened, vendor). Those users were developers, not students. The notes therefore recommend four levels (judgement):

| Level | Example | Behaviour |
|---|---|---|
| Free | Open an app, change volume | Do it and record it |
| Undoable | Move, rename, recycle files | Do it and show Undo; preview larger batches |
| Always ask | Send, overwrite, install, run code | Show exact target and result; require a click |
| Refuse | Pay, export passwords, disable protection | Explain why |

These limits must be normal code outside the AI. Every route, including scripts and plug-ins, must pass through the same check. The Stop button must work even if the model ignores instructions. Voice confirmation should repeat what was understood; silence, unclear speech or a simple "yes" should not approve a risky action.

The second danger is **prompt injection**: hidden instructions in a web page, file or email that trick the AI. OpenAI said it is "unlikely to ever be fully solved" ([TechCrunch](https://techcrunch.com/2025/12/22/openai-says-ai-browsers-may-always-be-vulnerable-to-prompt-injection-attacks/), extract). Researchers bypassed 12 published defences, most more than 90% of the time ([Nasr et al.](https://arxiv.org/abs/2510.09023v1), extract). Filters help; only limits contain the damage. Meta's "Rule of Two" says one session should combine at most two of these: untrusted content, private data, and outside actions or changes ([Meta](https://ai.meta.com/blog/practical-ai-agent-security/), extract, vendor). Covemind's README says it asks for confirmation after reading web content. Extend that protection to email, files, calendar, clipboard, plug-ins and audio.

Privacy wording needs equal care. "Local-first" does not mean "everything stays here" when messages go to an online model. Google's free Gemini service uses content to improve products, and **people may review it**; Google tells users not to submit personal information ([Gemini terms](https://ai.google.dev/gemini/terms), extract). Covemind's privacy policy says messages go to the chosen provider, but does not state this free-tier detail. Say it where the user enters the key and before sending a private file. The same terms require paid service for apps offered to users in the European Economic Area, Switzerland or the UK (extract). Whether using the user's own key changes that is unresolved.

Distribution is part of trust. Microsoft's Azure signing service does not accept individuals in India ([Microsoft](https://learn.microsoft.com/azure/artifact-signing/quickstart), extract). Try the Microsoft Store, or SignPath Foundation's free signing for open-source projects ([terms](https://signpath.org/terms), extract). Apply early because PC-control features could complicate review. India's main data-protection duties begin in May 2027 ([AMSS](https://www.amsshardul.com/insight/enforcement-of-the-dpdp-act-and-notification-of-the-dpdp-rules/), extract). How they apply to an app whose developer never receives user data is unsettled; get legal advice.

## Finish the basics before adding connections

This order is judgement based on all four sets of notes, not a measured ranking.

| Choice | Features | Reason |
|---|---|---|
| **Include now** | Python 3.12; short-list tool calling; file preview and undo; Stop; no-key basics; reminders that survive restart; study help | Useful, testable and possible for a small team |
| **Include now** | Visible memory; working deletion; clear privacy notices; keyboard access; signed installer | Gives users control and trust |
| **Include after voice test** | Push-to-talk, local speech, editable Hinglish transcript | Technology works, but Indian speech is unproven |
| **Next** | Read-only calendar link; optional morning brief; email drafts that the user sends | Helpful with limited access |
| **Defer** | Wake word, local model mode, reviewed MCP tools, Microsoft calendar, fixed browser recipes | Needs hardware, security or setup tests |
| **Defer** | Gmail inbox reading, live two-way voice, Gujarati | Needs approvals, costs money or lacks evidence |
| **Avoid** | Free-roaming screen control, payments, automatic sending, open plug-in store, self-written tools | Harm is greater than current benefit |
| **Avoid** | Always-on recording, romantic persona, more agents for marketing | Adds privacy, wellbeing or reliability risks |

Calendar text is private and can contain hidden instructions. Show events using ordinary code, and do not send them to a free model by default. Memory also needs a real deletion test. In one study, the memory product Mem0 erased **0%** of what it was asked to erase, and the best of six systems managed 47% ([HEAMS](https://arxiv.org/pdf/2611.20144), extract). "Forget that" must work in every copy and after a restart.

The most important feature is a better test. In a study of 451 people, AI programs pretending to be users made assistants look more successful than they were ([study](https://arxiv.org/abs/2603.11245), extract). Another study found this bias among the worst for Indian English speakers ([study](https://arxiv.org/html/2601.17087v2), extract). Passing your own automatic tests does not prove that people can use the app.

Give 10–15 non-developers a goal or picture, not a command. Say, "Make the screen easier on your eyes," and record their own typed and spoken words with consent. Build about 30 tasks with 10 versions each, keep 30% hidden from developers, and run each test three times. Count correct results, wrong actions, needless questions and time. Before each release, watch five new people use real laptops without help. Five people can [reveal problems](https://www.nngroup.com/articles/5-test-users-qual-quant/); about 40 are needed to [measure rates](https://www.nngroup.com/articles/summary-quant-sample-sizes/) (NN/g, both extract).

For voice, test at least 10 Indian speakers in English, Hindi and Hinglish on an 8 GB laptop. If fewer than 90% of commands succeed, or recognition cannot keep up, keep typing as the main method and offer online speech as a clear choice. These numbers are project targets, not industry rules.

## Conclusion

"Like a real assistant" should mean dependable, not unlimited. A human assistant earns responsibility one job at a time. Covemind can do the same: each new power should be unlocked by evidence that people understand it, can stop it and can recover from mistakes.

The next milestone is not another agent or model. It is five students installing the app, completing three ordinary tasks in their own words, and trusting the result. If they cannot, that result should decide the next phase.
