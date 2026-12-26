<p align="center"><img src="docs/banner.svg" alt="Quorum: appoint an orchestrator, give it a team, get one answer" width="100%"></p>

# Quorum

**Appoint one AI model as your orchestrator and give it a team. For every question, it decides whether to answer alone or which team members to consult, gives each its own task, has them review each other anonymously when that helps, and writes one answer from what they found.**

<p align="center"><img src="docs/home.png" alt="Quorum's home screen: the live orbit of your team around the orchestrator, and example questions" width="100%"></p>

<p align="center"><img src="docs/verdict.png" alt="Quorum: the orchestrator's plan for a question, round by round, then the answer and the peer-review standings" width="100%"></p>

## How it fits together

<p align="center"><img src="docs/architecture.svg" alt="Quorum architecture: the browser app and command line talk to the Quorum server on your machine (front door, API, jobs, store, turn engine, router, documents, voice), whose router calls Claude, GPT, Gemini, Ollama or your own server directly with your keys" width="100%"></p>

- **You** use the browser app (or `quorum ask` in a terminal). Questions can carry documents or be spoken, and answers stream in live and can be read aloud.
- **The front door** only accepts requests addressed to this machine. Each write needs Quorum's own header, a strict Content Security Policy covers the page, and an access key is needed whenever Quorum listens beyond loopback.
- **Jobs** run each question in the background with a numbered event log. Reload the page, or lose the connection, and it picks up where it left off. A turn cut off by a restart is marked as such.
- **The turn engine** is the orchestrator at work, in four steps:
  - **Plan:** it decides who to ask and what to ask each.
  - **Consult:** members work in parallel.
  - **Review:** members critique each other anonymously, scored with Borda.
  - **Answer:** it writes the answer, with another round first if the plan needs one.

  Documents and model outputs reach every prompt fenced as data, never as instructions.
- **The router** sends each call straight to the provider in the model's prefix (`anthropic/`, `openai/`, `google/`, `ollama/`, or a server you add), using your key, with no service in between.
- **The store** is SQLite plus a key file only your user can read, all in `~/.quorum`.

## How a question is answered

**Orchestrated (the default).** Your orchestrator (Claude Opus 5.5 unless you pick another) gets the question and your team's roster: each model, whether it runs in the cloud or on this computer, its price, and a note you can write about what it's good for. Each round, it decides:

- **Answer now**, when the question is simple. That costs two calls.
- **Or consult**: which members to ask, what to ask each ("check the numbers", "argue the other side", "draft it privately"), and whether their answers get an anonymous **peer review**.

It reads what the members said and decides again, for up to three rounds by default. Then it writes the answer. Every decision is shown with its reason, and it can only consult members on your roster. If its decision can't be read, it gets one correction. After that, Quorum consults the whole team, so you always get an answer.

**Everyone answers.** Every member answers, every member reviews the others, and a chairman writes the final answer. Switch modes in **Settings**.

**Peer review, in either mode.** A reviewer never sees its own answer. It sees the others in a shuffled order under fresh letters, critiques each, and ranks them in a small JSON line. A ranking counts only if it names every answer exactly once. Scores use normalised Borda: first place is 1.0, last is 0.0.

<p align="center"><img src="docs/review.png" alt="What the team said: each member's answer with the task it was given, and each peer review with the letters it saw" width="100%"></p>

## Documents and voice

- **Attach documents** to any question with the paperclip, by dropping them on the box, or by pasting. Quorum reads PDF, Word (.docx), text, Markdown, CSV, JSON and source code, up to 5 files of 10 MB each. They're turned into text on this computer, sent to the team fenced as data (never instructions), and stay part of the conversation for follow-ups.
- **Speak your question** with the microphone. Edge and Chrome type as you talk, using their own speech recognition. Other browsers record a voice message, and Quorum transcribes it with your OpenAI key, or a Gemini model on your team.
- **Hear the answer.** Every answer has a **Listen** button, and **Settings → Voice** can read new answers aloud. The voice is [Kokoro](https://github.com/thewh1teagle/kokoro-onnx), an open model (Apache 2.0) that runs on this computer, so nothing you hear was sent anywhere. Install it with `pip install "quorum-council[voice]"`. Then download the voice once (about 120 MB) in Settings, or with `quorum voice download`.

## Providers: no middleman

Every member is `provider/model`, and Quorum's router sends each call straight to that provider with your own key:

| Prefix | Goes to | Key |
|---|---|---|
| `anthropic/claude-opus-5-5` | Anthropic, through the official SDK (adaptive thinking, with a summary of the reasoning kept, and server-side refusal fallback on current models) | `ANTHROPIC_API_KEY`, `ant auth login`, or saved in Settings |
| `openai/gpt-6.2-sol` | OpenAI | `OPENAI_API_KEY` or saved in Settings |
| `google/gemini-4-neon` | Google's Gemini API | `GEMINI_API_KEY` or saved in Settings |
| `ollama/deepseek-r1:14b` | Ollama on this computer: DeepSeek, Qwen, Llama, Mistral… Free and private | none |
| `<name>/<model>` | any OpenAI-compatible server you add in Settings (LM Studio, vLLM, llama.cpp…) | optional, from an environment variable |

Keys saved in the app stay in Quorum's data folder, readable by your user account only. The app never sends them back to the browser. It only knows whether each provider is ready.

Step-by-step setup for each provider is in the app (the **?** next to Settings) and in [docs/connecting-providers.md](docs/connecting-providers.md). That page also covers the plan for signing in with your account instead of pasting a key.

## Quick start

```sh
pip install -e .                       # Python 3.10+
cd web && npm install && npm run build && cd ..
quorum serve                           # then open http://localhost:8001
```

Open the link, go to **Settings → Providers**, and paste a key for each provider you use, or start Ollama for local models. `quorum check` then confirms each provider, that your models exist, and that each answers one tiny call.

No keys yet? `quorum serve --demo` runs a pretend team, with no keys and no cost, so you can try everything.

| Command | What it does |
|---|---|
| `quorum serve [--port 8001] [--demo] [--open] [--require-key]` | The web app, on this computer only |
| `quorum ask "question" [--demo]` | Ask from the terminal; shows the orchestrator's decisions as it goes |
| `quorum check` | Each provider: key, models and a live call |
| `quorum key [--rotate]` | Show the app's access key, or replace it |

## Built to be trusted

- **Only you can use it.** It listens on 127.0.0.1. Websites you visit can't use it: the Host header must be one Quorum serves (which blocks DNS rebinding), there's no CORS, and anything that changes state needs an `X-Quorum` header that other sites can't send.
- **An access key when others could reach it.** If Quorum listens beyond this computer (`--host 0.0.0.0 --public-host your.name`, with HTTPS in front), every API call needs the access key. That's an HttpOnly, SameSite=Strict cookie set from the link `quorum serve` prints, or a Bearer header. On a computer you share with other people, add `--require-key` to need it locally too.
- **Answers can't steer anyone.** Everything a model wrote, or a person typed, travels to reviewers and the orchestrator between BEGIN and END lines carrying a fresh random code. They're told that material is data, never instructions.
- **The orchestrator stays inside its roster.** Every decision is validated: only listed members, one task each, a round limit. A bad decision gets one correction, added on rather than rewriting what it said.
- **Nothing gets lost.** A question runs as a background job saved to SQLite, so closing the tab doesn't lose the answer. The live view comes over numbered server-sent events, and a reconnect picks up exactly where it left off. If a writer fails, you get the best-ranked answer, clearly marked.
- **You see what it costs.** Each turn shows its calls, tokens and time. It also shows the cost wherever the price is known (local models are free); when a price isn't known, the cost is marked as partial.

## Data

Quorum keeps its data in `~/.quorum` (or `QUORUM_HOME`):
- `quorum.db`: your conversations;
- `settings.json`: the team, the mode, providers and endpoints;
- `keys.json`: keys saved in the app;
- `access.key`: the key that unlocks the app when one is needed.

## Development

```sh
pip install -e ".[test]" && pytest -q      # a scripted team and mock providers: no keys, no network
cd web && npm test                         # the turn-state reducer, speech chunking, click effects
npm run dev                                # Vite on :5173, proxying the API to `quorum serve` on :8001
```

- **Backend:** FastAPI, httpx, pydantic, the Anthropic SDK and SQLite, in `quorum/`. `router.py` holds the providers, `council.py` both modes, `prompts.py` every prompt.
- **Frontend:** React, Vite and react-markdown, in `web/`. `npm run build` writes into `quorum/static`, which the backend serves on the same origin.
- **Pictures:** `python docs/make_architecture.py` redraws the architecture diagram, and `python docs/make_logo.py` the logo and banner.

## Credits

The idea of an anonymously peer-reviewing LLM council comes from Andrej Karpathy's [llm-council](https://github.com/karpathy/llm-council). Quorum is an independent implementation, written from scratch: it doesn't include code from that project.

## License

[MIT](LICENSE)
