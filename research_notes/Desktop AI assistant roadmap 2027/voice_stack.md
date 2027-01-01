# Voice stack for a free Windows desktop assistant (as of 1 January 2027)

**How to read this.** "Measured" = run by me on 1 Jan 2027 with sherpa-onnx 2.0.4, 2 threads, on a 4-vCPU Intel Xeon 2.1 GHz cloud VM. That chip has AVX-512/AMX, so an older 8 GB laptop will probably be slower. Test clips were *synthetic* speech: this proves the pipeline works, not its accuracy on real Indian speakers. Hugging Face, ai.google.dev and picovoice.ai were blocked here, so facts from them come from search extracts and are marked †.

## Speech-to-text: local or cloud?

### Takeaway
**Adopt sherpa-onnx + NVIDIA Nemotron 3.5 ASR Streaming 0.6B (int8).** It is the only local option I found with live partial text, Hindi and no torch. Use cloud only as opt-in, chiefly for Gujarati and weak PCs.

### Cited Findings

| Option | Download | Hindi / Gujarati | Licence, last release | Verdict |
|---|---|---|---|---|
| sherpa-onnx runtime | [2.8 MB](https://pypi.org/project/sherpa-onnx/) + [18 MB core](https://pypi.org/project/sherpa-onnx-core/) Windows wheels; cp310 wheel exists | depends on model | Apache-2.0, 9 Dec 2026 | **Adopt** |
| Nemotron 3.5 streaming, int8 | [475 MB archive](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemotron-3.5-asr-streaming-0.6b-560ms-int8-2026-06-11.tar.bz2), ~650 MB on disk | Hindi "transcription-ready"; Gujarati not in the [language list](https://github.com/k2-fsa/sherpa/blob/master/docs/source/onnx/nemo/nemotron-streaming.rst) | [OpenMDW-1.1 per press](https://www.marktechpost.com/2026/06/06/nvidia-releases-nemotron-3-5-asr-a-600m-parameter-cache-aware-streaming-model-transcribing-40-language-locales-in-real-time/)†; another label conflicts; June 2026 | **Adopt** after licence check |
| faster-whisper | [24 MB CTranslate2 wheel](https://pypi.org/project/ctranslate2/) + model | both nominally | MIT, [31 Oct 2025](https://pypi.org/project/faster-whisper/); its dependencies do not include torch | Fallback |
| whisper.cpp (pywhispercpp) | [1.4 MB wheel](https://pypi.org/project/pywhispercpp/) + model | same as Whisper | MIT, 26 Dec 2026 | Fallback |
| Moonshine | [16.6 MB wheel](https://pypi.org/project/moonshine-voice/) + model | [No Hindi STT](https://github.com/moonshine-ai/moonshine) | MIT, 6 Nov 2026 | English only |
| Parakeet v3 | not checked | [25 European languages](https://github.com/istupakov/onnx-asr) | not checked | Skip |
| Qwen3-ASR 0.6B int8 | [879 MB](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-qwen3-asr-0.6B-int8-2026-03-25.tar.bz2) | [Hindi listed](https://github.com/k2-fsa/sherpa/blob/master/docs/source/onnx/qwen3-asr/pretrained.rst) | not checked | Skip: larger |
| AI4Bharat IndicConformer 600M | not checked | [All 22 official Indian languages, incl. Gujarati](https://github.com/AI4Bharat/IndicConformerASR) | MIT | Later: needs its NeMo fork; I found no ready sherpa-onnx build |
| Vosk | small | not checked | [Last PyPI release Dec 2022](https://pypi.org/project/vosk/) | Skip: stale |

- Measured, Nemotron 560 ms: real-time factor 0.30–0.34 (2 threads), 0.37–0.42 (1 thread); peak RAM ~1.0 GB; load 1.5 s; first words 1.3–1.8 s into the clip; final flush 160–195 ms.
- Measured, text: one Hindi and one English sentence came back word-perfect. A Hinglish sentence came back right but **wholly in Devanagari** ("ऑर्गेनाइज", "क्रोम").
- Measured, Whisper small int8, same clips: English correct, 1.3–1.5 s after speech ends. Hindi took 3.3–3.6 s, misspelt words and was cut off by sherpa-onnx's default token limit.
- Hindi error rate 6.8% on FLEURS, INT4 community build, 1.12 s chunks — [onnx-community](https://huggingface.co/onnx-community/nemotron-3.5-asr-streaming-0.6b-onnx-int4)†. A Hinglish fine-tune reports [24.75% on clean Hindi](https://huggingface.co/addyo07/nemotron-3.5-0.6b-hinglish)†. Different test sets; not comparable.
- On the Vaani Hindi set, IndicConformer-600M scored 13.2% WER against 26.8% for Whisper large-v3 — [model card](https://huggingface.co/Abhay-Verma031/indic-conformer-600m)†.

**Cloud**
- **Sarvam Saaras**: [about ₹30/hour](https://docs.sarvam.ai/api/getting-started/pricing)†, ₹1,000 free credit; [22 Indian languages + English, incl. gu-IN](https://docs.sarvam.ai/api/getting-started/models/saaras)†. Its *codemix* mode keeps English words in English script. Marketing pages say API input is [never used for training](https://www.sarvam.ai/apis/speech-to-text.md)†; I did not find the contract terms.
- **Groq Whisper turbo**: [$0.04/hour](https://groq.com/pricing)†; rate page shows [20 requests/min, ~2,000/day](https://console.groq.com/docs/rate-limits)†. All customers can [turn on zero data retention](https://console.groq.com/docs/your-data)†.
- **OpenAI** GPT-Realtime-Whisper: [$0.017/min](https://openai.com/api/pricing/)†, about 25 times Groq's price.
- **Gemini free tier**: an official snapshot marks free-tier content [used to improve products: Yes; paid: No](https://ai.google.dev/pricing)†. The April 2025 terms said [human reviewers may read input](https://ai.google.dev/gemini-api/terms-archive/terms_04_03_25)†.

### Inferences
- Devanagari output will break English keyword command matching. Let the LLM interpret the transcript, or add a small transliteration step for app and file names (**build**).
- Do not send free-tier Gemini raw microphone audio by default. Send text.

### Gaps
- No trustworthy Hinglish or Indian-English figure for Nemotron. **Test 50–100 real recordings on a real 8 GB laptop before committing.**
- Groq's free daily audio-seconds cap and Gemini's audio free limits were not confirmed.

## Voice activity and turn detection without torch

### Takeaway
**Adopt Silero VAD (ONNX) through sherpa-onnx**, and trial Smart Turn v3.2 second. Avoid TEN VAD because of its licence.

### Cited Findings
- Silero: [MIT](https://github.com/snakers4/silero-vad/blob/master/LICENSE), v6.3 on [23 Nov 2026](https://pypi.org/project/silero-vad/). The pip package needs torch by default, but sherpa-onnx ships a [0.6 MB ONNX file](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/silero_vad.onnx). Measured: 0.15 ms per 32 ms frame.
- Smart Turn v3.2: [BSD-2, 8 MB int8, 23 languages including Hindi and Marathi](https://github.com/pipecat-ai/smart-turn). Gujarati is not listed. It judges whether the speaker has *finished*, and runs after the VAD hears silence. Release date not verified.
- TEN VAD: Apache-2.0 **plus** a ban on deployments that [compete with Agora](https://github.com/TEN-framework/ten-vad/blob/main/LICENSE). Not a standard open-source licence.

### Inferences
- Start with a fixed ~500 ms silence rule. Add Smart Turn if testers report being cut off.

### Gaps
- I could not download or run Smart Turn.

## Wake word without a user key

### Takeaway
**Replace Porcupine with LiveKit WakeWord.** It ships a ready "hey jarvis" model, needs no key to run, and has a browser build that fits Electron.

### Cited Findings
- Picovoice reportedly emailed that free-tier keys would [stop working after 30 June 2026](https://community.home-assistant.io/t/fyi-picovoice-confirmed-free-tier-accesskeys-will-stop-working-after-june-30-2026/1012744)†. A third party lists the entry plan at [$6,000/year](https://www.activepieces.com/blog/picovoice-pricing-2026-free-foundation-enterprise)†. Neither was confirmed on Picovoice's site.
- LiveKit WakeWord: [Apache-2.0, `hey_jarvis.onnx`, ~7 MB](https://github.com/livekit/livekit-wakeword). npm [`@livekit/wakeword` 2.2.0](https://www.npmjs.com/package/@livekit/wakeword), 16 Dec 2026.
- Its own benchmark: 89% detection at 0.5 false alarms/hour, against 46% for openWakeWord. LiveKit admits the test [may favour its models](https://github.com/livekit/livekit-wakeword#comparison).
- At the default threshold, its models gave [0.5–2.5 false alarms/hour](https://github.com/livekit/livekit-wakeword#models) on conversational speech.
- Measured: "Hey Jarvis" in 6 synthetic voices scored 0.94–0.97; Hindi "हे जार्विस" 0.69–0.97; an unrelated sentence below 0.002. CPU: 13 ms per second of audio.
- Custom phrases: a GPU (or free Colab) and a [LiveKit Cloud login](https://github.com/livekit/livekit-wakeword#train-a-wake-word). Only the developer needs this, not users.
- openWakeWord: code Apache-2.0, but pretrained models are [CC BY-NC-SA](https://github.com/dscripka/openWakeWord#license); last PyPI release [Feb 2024](https://pypi.org/project/openwakeword/).
- microWakeWord: its authors call training a good model ["still very difficult"](https://github.com/OHF-Voice/micro-wake-word).
- sherpa-onnx keyword spotting: [17.6 MB English model](https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01.tar.bz2). Untested backup.

### Inferences
- Keep the wake word **off by default**, with a visible "listening" light.
- LiveKit's Python client needs 3.11+, another reason to run it in the renderer.

### Gaps
- LiveKit states no separate licence for model weights; I read the repo licence as covering them.
- "Jarvis" as a product name may carry trademark risk. Not researched.

## Text-to-speech

### Takeaway
There is no perfect free Hindi voice. **Use Supertonic 3 through sherpa-onnx as an optional download, with the built-in Windows voice as the zero-download default.** Retire edge-tts as a default.

### Cited Findings

| Option | Size | Measured speed | Licence and status |
|---|---|---|---|
| Supertonic 3 int8 | [129 MB](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/sherpa-onnx-supertonic-3-tts-int8-2026-05-11.tar.bz2) | RTF ~0.14; short reply ready in 0.46 s (English), 0.55 s (Hindi) | Code MIT, model OpenRAIL-M. **[Archived, no support](https://github.com/supertone-inc/supertonic)**. 31 languages incl. Hindi; no Gujarati |
| Kokoro int8 | [132 MB](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2) | RTF ~1.0: too slow here; skipped the word "downloads" in my setup | [Model Apache-2.0; espeak-ng dependency GPL-3.0](https://github.com/thewh1teagle/kokoro-onnx) |
| Piper | [35 MB wheel](https://pypi.org/project/piper-tts/) + voice | not run (my setup failed) | **GPL-3.0**, 28 Dec 2026; seeking maintainers. The Hindi "pratham" voice's model card says **CC BY-NC-SA** |
| Moonshine TTS | not checked | not run | [MIT; Hindi TTS listed](https://github.com/moonshine-ai/moonshine). Worth a trial |
| edge-tts | tiny, online | – | [Client LGPL/MIT](https://pypi.org/project/edge-tts/), unofficial service. Microsoft staff say commercial use without Azure [could violate its terms](https://learn.microsoft.com/en-us/answers/questions/2088770/are-opensource-edge-tts-free-for-commercial-use)†; 403 breakages reported |
| Windows natural voices | – | – | Narrator has [Indian English Neerja and Prabhat](https://support.microsoft.com/en-us/help/22805)†, but third-party access is [not officially allowed](https://github.com/gexgd0419/NaturalVoiceSAPIAdapter)† |

- A Gujarati voice exists for sherpa-onnx ([mimic3 cmu-indic, 80 MB](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-mimic3-gu_IN-cmu-indic_low.tar.bz2)). Not tested; licence not checked.

### Inferences
- OpenRAIL-M has use restrictions, so it is not MIT-compatible in the strict sense. Download the model separately, show its licence, and mirror the files in case the archive vanishes.
- Avoid bundling Piper or espeak-ng inside an MIT app without legal advice.

### Gaps
- I did not listen for voice quality. Ask Hindi speakers to rate it.

## Microphone capture and interruption

### Takeaway
**Move both the microphone and speech playback into Electron** (extend). Python should receive clean 16 kHz audio over the existing local connection.

### Cited Findings
- Chrome's software echo canceller uses an [internal loopback of its own playout](https://developer.chrome.com/blog/more-native-echo-cancellation/)†. `getSettings().echoCancellationType` shows which canceller is active.
- One developer found cancellation worked only when sound went through an [unmuted audio element, not Web Audio](https://gist.github.com/alexciarlillo/4b9f75516f93c10d7b39282d10cd17bc)†. Anecdotal.
- [`@ricky0123/vad-web`](https://github.com/ricky0123/vad) runs Silero in the browser: ISC, 12 Sep 2026.

### Inferences
- If Python plays the reply, Chrome cannot cancel it and the assistant will hear itself. Return audio to the renderer instead.
- Interruption rule: VAD hears ~200 ms of speech during playback → stop sound at once, cancel the LLM and TTS jobs, keep what was actually spoken in history. **Build** this small controller. Esc and the mic button must also interrupt.

### Gaps
- No official Electron guidance found. Test with laptop speakers, not headphones.

## Full-duplex speech APIs: worth it?

### Takeaway
**Not as the default.** Offer later as an opt-in "live conversation" mode with the user's own key.

### Cited Findings
- OpenAI gpt-realtime-2: [$32 in / $64 out per 1M audio tokens](https://developers.openai.com/api/docs/models/gpt-realtime-2)†. The 2.1 mini: [$10 / $20](https://developers.openai.com/api/docs/models/gpt-realtime-2.1-mini)†.
- Gemini Live supports [function calling](https://firebase.google.com/docs/ai-logic/live-api/limits-and-specs)†, and its docs list Hindi. For gemini-3.1-flash-live-preview, aggregators give about [$0.005/min audio input](https://www.getmaxim.ai/bifrost/llm-cost-calculator/model/gemini-3.1-flash-live-preview)†. Sources conflict on whether it was deprecated in November 2026.

### Inferences

### Gaps
- Current official Gemini Live price and free limits: check before building.

## Latency targets

### Takeaway
Aim for first spoken sound within **1.5 s** (median) and **2.5 s** (95th percentile) after the user stops. Show visible feedback within 0.3 s.

### Cited Findings
- Human turn gaps average [around 200 ms](https://www.scientificamerican.com/article/universal-social-rules-underlie-languages/)†.
- One 2026 benchmark measured cloud phone agents at medians of [1,296 ms (Telnyx) to about 1,740 ms](https://github.com/openbenchmarks-labs/voice-agent-latency)†. Method not reviewed.

### Inferences
- Budget: silence wait 0.5 s + final text 0.2 s (measured) + LLM first sentence 0.5–1.0 s (assumed) + TTS 0.5 s (measured) = **1.7–2.2 s**. Reaching 1.5 s needs Smart Turn or sentence-by-sentence TTS.

### Gaps
- The targets are my judgement, not an industry standard.

## How to ship it

### Takeaway
Keep the installer small and **download voice files on first use**, with a progress bar, resume, a checksum and an offline import option.

### Cited Findings
- Installer additions: sherpa-onnx ~21 MB of wheels (43 MB unpacked on Linux), Silero 0.6 MB, wake word 7 MB.
- Downloads: STT 475 MB, TTS 129 MB, all on GitHub releases.
- Python 3.10 security support [ended October 2026](https://peps.python.org/pep-0619/). Current onnxruntime [needs 3.11+](https://pypi.org/project/onnxruntime/); sherpa-onnx carries its own runtime, so it still works on 3.10.

### Inferences
- Move the bundled backend to Python 3.12.
- PyInstaller will probably need `collect_dynamic_libs("sherpa_onnx")`; I found no dedicated hook.
- On PCs with little free RAM, unload STT when idle (it holds ~1 GB).

### Gaps
- No Windows or PyInstaller build was tested.

## Recommendation: default and fallback

### Takeaway

| Part | Default | Fallback | Approach |
|---|---|---|---|
| Mic + echo cancel | Electron `getUserMedia` | PyAudio (existing) | Extend |
| VAD | Silero ONNX | Push-to-talk release | Adopt |
| Wake word | LiveKit `hey_jarvis`, off by default | F9 / mic button | Adopt |
| STT | Nemotron 3.5 streaming via sherpa-onnx | Groq Whisper, or Sarvam for Gujarati, opt-in with user's key | Adopt |
| TTS | Windows voice at once; Supertonic 3 after download | Moonshine TTS (trial) | Adopt |
| Interruption controller | Own code | Esc / Stop button | Build |
| Speech-to-speech | None | Gemini Live, opt-in later | Defer |

### Inferences
- Order: (1) renderer audio path, (2) live transcript, (3) interruption, (4) wake word, (5) better voice.
- **Go/no-go test:** real 8 GB laptop, at least 10 Indian speakers, English/Hindi/Hinglish. If commands succeed less than 90% of the time or STT cannot keep up with speech, switch to the fallback column.

### Gaps
- NVIDIA model licence text, Supertonic licence text and Picovoice's current terms need a human to open the pages before release.
