# Agent capabilities and reliability for a small Windows assistant (as of 1 Jan 2027)

Evidence tags: **[F]** page opened. **[S]** read only as a search-result excerpt, because the site was blocked in this session (arXiv, Microsoft Learn, Google, Groq, OpenRouter docs). Re-check [S] numbers before publishing. **(vendor)** = the maker's own claim.

## Tools and integrations: MCP, Windows agent support, calendar and email

### Takeaway
MCP is mature enough to adopt as a *client* with a short curated list of servers. Move to Python 3.12 first. Start calendar with a read-only ICS link, and leave Gmail OAuth until last.

### Cited Findings
**MCP**
- Spec `2026-07-28` is final. It is stateless: the `initialize` handshake and session IDs are gone. Do not build on Roots, Sampling, Logging or HTTP+SSE: all deprecated. Python is a Tier 1 SDK. [F] — [MCP blog, 28 Jul 2026](https://blog.modelcontextprotocol.io/posts/2026-07-28/)
- Python SDK `mcp` 2.4.1 (23 Dec 2026, MIT) needs Python 3.11+. Release history shows 2.3.0 (2 Oct 2026) was the last to accept 3.10. [F] — [PyPI](https://pypi.org/project/mcp/)
- `google-genai` also dropped 3.10, from 2.34.0 (29 Oct 2026). [F] — [PyPI](https://pypi.org/project/google-genai/)
- Python 3.10 reached end of life on 1 Oct 2026, so it gets no more security fixes. [S] — [python.org](https://www.python.org/downloads/release/python-31022/)
- The official registry's docs still say "preview". [S] — [MCP registry docs](https://modelcontextprotocol.io/registry/about.md) It listed 86,956 servers on 9 Dec 2026, but anyone can publish. [S] — [Stingrai](https://www.stingrai.io/blog/mcp-server-registry-census-2026)

**MCP security**
- Papers: hosts do not verify servers ([arXiv 2510.16558](https://arxiv.org/html/2510.16558v1)). Clients generally do not warn when a tool's definition changes after approval, a "rug pull" ([MCP-38, Mar 2026](https://arxiv.org/pdf/2603.18063)). [S]

**Windows**
- The On-device Registry, agent workspace and File Explorer/Settings connectors entered public preview in Nov 2025. [S] — [Windows blog](https://blogs.windows.com/windowsdeveloper/2025/11/18/ignite-2025-furthering-windows-as-the-premier-platform-for-developers-governed-by-security)
- A secondary source says the registry reached Release Preview in Apr 2026. No general-availability notice found. [S] — [beri.net](https://www.beri.net/article/windows-11-taskbar-agentic-mcp-enterprise-2026)
- Registering an App Action requires package identity (MSIX or external-location packaging). [S] — [Microsoft Learn](https://learn.microsoft.com/windows/ai/app-actions)

**Calendar and email**

| Route | Facts | Effort |
|---|---|---|
| Google secret iCal link | View-only; user can reset it if leaked [S] ([Google](https://support.google.com/calendar/answer/37648)). Changes may lag by hours [S] ([third party](https://nocal.app/help/google-calendar/find-public-ics-url)) | Lowest |
| CalDAV | `caldav` 3.7.0, Oct 2026, GPL **or** Apache-2.0; `icalendar` 7.3.3, BSD [F] ([PyPI](https://pypi.org/project/caldav/), [PyPI](https://pypi.org/project/icalendar/)) | Low |
| Microsoft Graph | Ordinary users can consent to `Calendars.Read` / `Mail.Read` for their own mailbox [S] ([Nylas](https://developer.nylas.com/docs/cookbook/use-cases/build/microsoft-oauth-scopes/)). `msal` 1.40.0, MIT, Dec 2026 [F] ([PyPI](https://pypi.org/project/msal/)) | Medium |
| Classic Outlook COM | *New* Outlook has no COM add-in support [S] ([Microsoft](https://learn.microsoft.com/office/dev/add-ins/outlook/one-outlook)); a Q&A reply says no COM automation at all [S] ([Q&A](https://learn.microsoft.com/en-in/answers/questions/5951650/need-a-support-in-new-outlook-automation)) | Low, shrinking base |
| Gmail IMAP + app password | Works with 2-Step Verification, but Google says "not recommended" [S] ([Google](https://support.google.com/mail/answer/7126229?hl=en)) | Low, poor UX |
| Gmail API | Restricted scopes: assessment needed if data is stored or sent **on servers**, repeated yearly [S] ([Google](https://developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification)) | High |

- Unverified Google apps using sensitive or restricted scopes are capped at 100 new users. [S] — [Google FAQ](https://support.google.com/cloud/answer/13463817)
- Whether a device-only desktop app escapes the assessment is **unresolved**: Google's blog encourages client-side storage ([Google](https://developers.googleblog.com/en/get-smart-about-preparing-your-app-for-oauth-verification/)), but developers asking about exactly this case have no clear official answer ([forum](https://discuss.google.dev/t/gmail-api-restricted-scope-verification-and-casa-applicability-for-a-device-only-desktop-application/423253)). [S]

### Inferences
- This project declares `>=3.10,<3.13` and its CI uses 3.10, so 3.12 is the natural target.
- Every MCP tool should pass through the existing permission router. Pin server versions, hash tool definitions, and ask again when they change.

### Gaps
- No official assessment price found. A "$10k+" figure is one forum poster's claim ([source](https://security.googlecloudcommunity.com/google-security-operations-2/what-happened-to-local-app-gmail-api-access-7138)).
- Not confirmed: Calendar scope class, and test-mode token expiry.

## Computer use: is it ready for ordinary users?

### Takeaway
Not for unattended use. Scores on older, short tasks look good; scores on long or multi-app tasks are about 20%. Use APIs first, UI Automation second, screenshots last.

### Cited Findings
- OSWorld 2.0 (2026; 108 long tasks): best model 20.6% full completion, next about 13%, per the authors' announcement. [S] — [paper](https://arxiv.org/abs/2606.29537), [relay of figures](https://digg.com/tech/q094kjrt)
- WindowsWorld (ACL Findings 2026): best model only about 20%, weakest on multi-application tasks. [S] — [paper](https://aclanthology.org/2026.findings-acl.750.pdf)
- In contrast, Microsoft's Hybrid Computer Use (Oct 2026) reports 80.86% on the older Windows Agent Arena by mixing accessibility tree, screenshots and code, at less than half the cost (vendor). [S] — [project](https://microsoft.github.io/Hybrid-Computer-Use/)
- OpenAI says prompt injection is "unlikely to ever be fully solved" (Dec 2025). [S] — [TechCrunch](https://techcrunch.com/2025/12/22/openai-says-ai-browsers-may-always-be-vulnerable-to-prompt-injection-attacks/)
- Anthropic's browser agent still fell to 1.4% of adaptive attacks after new safeguards, and it calls even 1% meaningful risk (vendor, Nov 2025). [F] — [Anthropic](https://www.anthropic.com/research/prompt-injection-defenses)

### Inferences
- The assistant's off-by-default choice for these features is right. Short, named recipes ("turn on dark mode") are far safer than free-form control.
- A browser agent should use a separate, signed-out profile and stop before pay, send, delete or sign-in.

## Agent harness design

### Takeaway
Primary sources agree: one simple loop, few well-described tools, checked results. Multi-agent designs hurt step-by-step work.

### Cited Findings
- Recommends "finding the simplest solution possible"; give tool definitions as much care as prompts. [F] — [Anthropic, Dec 2024](https://www.anthropic.com/engineering/building-effective-agents)
- OpenAI suggests fewer than 20 functions per turn (a "soft suggestion") and always using strict mode. [S] — [OpenAI](https://developers.openai.com/api/docs/guides/function-calling?strict-mode=enabled)
- Loading tools on demand raised accuracy from 79.5% to 88.1% on Opus 4.5; call examples raised complex-parameter accuracy from 72% to 90% (vendor). [F] — [Anthropic, Nov 2025](https://www.anthropic.com/engineering/advanced-tool-use)
- Controlled study (Google/MIT): multi-agent variants were 39–70% **worse** on sequential tasks and about 81% better on one parallel finance task. [S] — [arXiv 2512.08296](https://arxiv.org/abs/2512.08296v2)
- Skills (a `SKILL.md` folder loaded only when needed): curated ones added 16.2 points on average; **self-generated ones gave negligible or negative benefit**. [S] — [SkillsBench, 2026](https://arxiv.org/html/2602.12670v1)
- Users accepted 93% of permission prompts (vendor). [S] — [Anthropic](https://www.anthropic.com/research/claude-code-auto-mode)

### Inferences
- The project's `RefinerAgent`, which writes and loads its own tools, runs against the SkillsBench evidence and adds risk. Replace it with human-reviewed recipes.
- Too many confirmations train people to click yes. Auto-run reversible actions with Undo; save prompts for send, delete, pay and install.
- "Done" should mean a check passed (file exists, window open, event saved), not that the model said so.

## Should LLM tool calling replace regex routing?

### Takeaway
No: use a hybrid. Keep exact rules for stop, cancel, volume and similar; let the model handle everything else.

### Cited Findings
- Typos and paraphrases cost **under 5%** accuracy across 21 models (1.5B–32B), while the benchmark's reward-related and transition (execution-side) disturbances cost about 40% and 30%. [S] — [RobustBench-TC, 2026](https://arxiv.org/pdf/2605.11928)

### Inferences
- Models tolerate messy wording; hand-written regexes do not.
- Suggested order: (1) exact match for a handful of safety/instant commands; (2) model tool call with 10–20 relevant tools; (3) one short question if a required detail is missing. Offline, fall back to rules plus a local model.

### Gaps
- No head-to-head of regex vs embeddings vs tool calling for desktop commands was found.

## Memory

### Takeaway
Plain, visible, editable memory is good enough. No independent evidence justifies switching to a memory framework.

### Cited Findings
- Letta's plain-file agent scored 74.0% on LoCoMo against Mem0's reported 68.5% (Aug 2025; Letta is a competitor). [S] — [Letta](https://www.letta.com/blog/benchmarking-ai-agent-memory)
- Mem0 now claims 92.5% (vendor). [S] — [Mem0](https://mem0.ai/blog/locomo-benchmark)
- HEAMS (Nov 2026) tested six systems on erasing and editing: Mem0 erased 0%; the best system managed 47%. [S] — [arXiv 2611.20144](https://arxiv.org/pdf/2611.20144)

### Inferences
- With ChromaDB plus a JSON mirror, test that "forget that" deletes from **both** stores and survives a restart.
- Make the readable list the source of truth and ChromaDB a rebuildable index.

## Proactive features

### Takeaway
Keep it opt-in and scheduled; avoid mid-task interruptions.

### Cited Findings
- OpenAI retired ChatGPT Pulse and points users to scheduled tasks for daily briefings. [S] — [OpenAI Help](https://help-lb.openai.com/en/articles/12293630-chatgpt-pulse)
- Five-day field study, 15 developers, 5,732 interactions: suggestions after a code commit were accepted more readily than mid-task ones. [S] — [IUI 2026](https://arxiv.org/pdf/2601.10253)

### Inferences
- Build one user-scheduled morning brief (calendar, reminders, weather) and plain reminders. `APScheduler` is maintained (3.11.4, MIT, Dec 2026). [F] — [PyPI](https://pypi.org/project/APScheduler/)

### Gaps
- These studies cover developers, not home users.

## Models: local and free tiers

### Takeaway
A roughly 4B local model is a usable offline fallback, not the main brain. Free cloud tiers are small, change often, and differ sharply on privacy.

### Cited Findings
- CPU-only test, 35 tool-call cases: Gemma 4 E4B 94.3% at 8.6 tokens/s; Qwen3.5 4B 91.4% at 9.8 tokens/s. Shared Xeon server, one author, small sample. [S] — [deemwar](https://deemwar-products.github.io/llama-cpu-benchmarks/article)
- Ollama sizes: Qwen3.5 4B 3.3 GB, Gemma 4 E4B 6.6 GB. Qwen's own BFCL-V4 scores: 50.3 (4B), 66.1 (9B). [S] — [comparison](https://www.betterclaw.io/blog/gemma-4-e4b-vs-qwen-3-5-4b)

| Free tier | Limits | Data use |
|---|---|---|
| Gemini | Google shows live limits in AI Studio; published numbers conflict (20 to 1,500/day) [S] ([docs](https://ai.google.dev/gemini-api/docs/rate-limits), [forum](https://discuss.ai.google.dev/t/do-they-really-think-we-wouldnt-notice-a-92-free-tier-quota/111262)) | **Used to improve products** when unpaid; not when paid [S] ([terms, 23 Mar 2026](https://ai.google.dev/gemini-api/terms)) |
| Groq | gpt-oss-20b: official page excerpt reads 10/min, 100/day, 200K tokens/day [S] ([Groq](https://console.groq.com/docs/rate-limits?tab=free)); trackers say 30/min, 1,000/day | No training without permission [S] ([secondary](https://www.activepieces.com/blog/groq-free-tier-daily-request-limits-2026-guide)); 30-day retention, zero-retention switch [S] ([Groq](https://console.groq.com/docs/your-data)) |
| OpenRouter | 50/day; 1,000/day after buying 10 credits [S] ([FAQ](https://openrouter.ai/docs/faq)) | Depends on provider; separate free-model training setting [S] ([docs](https://openrouter.ai/docs/guides/features/privacy-and-logging)) |

### Inferences
- On 8 GB RAM choose Qwen3.5 4B with thinking off; 16 GB can try Gemma 4 E4B.
- Onboarding must say plainly that free Gemini may use what you type. Do not send email or calendar text there by default.

### Gaps
- No trustworthy benchmark on an 8–16 GB laptop without a GPU. Test on a real one.

## Evaluation with real human input

### Takeaway
Simulated users mislead. Collect real phrases from real people, grade the final state of the PC, and repeat each test.

### Cited Findings
- 451 real people against 31 simulators on 165 tasks: simulators were an "easy mode" that inflated success; best simulator 76.0 vs humans 92.9 on a realism index. [S] — [arXiv 2603.11245](https://arxiv.org/abs/2603.11245)
- Start with 20–50 tasks from real failures; grade outcomes, not paths; measure consistency (75% per try is about 42% for three in a row). [F] — [Anthropic, Jan 2026](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- A second study (US, India, Kenya, Nigeria) found simulator bias worst for AAVE and **Indian English** speakers. [S] — [arXiv 2601.17087](https://arxiv.org/html/2601.17087v2)
- Five users suffice to *find* problems; about 40 to *measure* rates. [S] — [NN/g](https://www.nngroup.com/articles/5-test-users-qual-quant/), [NN/g](https://www.nngroup.com/articles/summary-quant-sample-sizes/)
- VoiceAgentBench (6,000+ synthetic spoken queries, English, Hindi and five other Indian languages) finds significant gaps in Indic generalisation. [S] — [arXiv 2510.07978](https://arxiv.org/abs/2510.07978v2)

### Inferences — practical plan
1. Give 10–15 non-developers **goals or pictures, never wording** ("make the screen easier on your eyes"). Record typed and spoken versions, with consent.
2. Aim for about 30 tasks × 10 phrasings. Lock 30% away, and never write rules from it.
3. Add typo, raw speech-to-text, Hinglish and mid-sentence-correction variants. Mark synthetic ones separately.
4. Run with the real model, three times each. Report: completed correctly, completed all three times, **wrong action taken**, needless questions, time.
5. Each release: five people, real laptops, no help. Fix, then repeat with five new people.

### Gaps
- No public benchmark combining Hinglish, speech errors and desktop tool calls was found.

## Ranked recommendation

### Takeaway
Fix understanding, verification and real-user proof before adding autonomy. This ranking is judgement, not measurement.

### Inferences
**Adopt now**
1. Real-phrase test set and five-person usability rounds.
2. Model tool calling as the main path, with a tiny exact-match fast lane.
3. Python 3.12 upgrade (security, and current MCP and Gemini SDKs).
4. Strict schemas, 10–20 tools per turn, examples, outcome checks, Undo.
5. Visible memory with tested deletion.
6. Calendar via ICS link; email as "draft and open".
7. Reminders and an opt-in morning brief.

**Try behind a flag**
8. MCP client with a few pinned servers.
9. Microsoft Graph, then CalDAV.
10. UI Automation recipes; Playwright in a separate profile.
11. Local Qwen3.5 4B offline mode.
12. Human-written skills in `SKILL.md` format.

**Skip for now**
13. Free-form screenshot control as a headline feature.
14. Gmail read access through the API.
15. More agents, or self-written tools.
16. Swapping in Mem0, Zep or Letta.
17. Open MCP marketplace browsing; Windows agent registry and App Actions until GA and packaging are settled.

