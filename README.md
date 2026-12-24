# Quorum

**Ask a council of AI models. They answer on their own, review each other's answers without knowing whose they are, and a chairman writes one answer from the best of them.**

<p align="center"><img src="docs/verdict.png" alt="Quorum: the council's answer, with standings from the peer review" width="100%"></p>

## How a question is answered

1. **Answers.** Every member of the council gets the whole conversation and answers independently. Each answer shows up the moment its model finishes.
2. **Peer review.** Every member reviews the *other* members' answers. It never sees its own answer. It sees them in a shuffled order under fresh letters, so it can't tell whose is whose. It writes a short critique of each, then ranks them in a small JSON line.
3. **Verdict.** The chairman reads every answer under its real name and every review with its letter key ("in this review, A = grok-4.7…"), plus the standings, and writes the answer you get. If the chairman fails, you still get the answer the reviews ranked highest, clearly marked.

Everything stays inspectable. "How the council got here" opens every answer (and its reasoning, when a model gives one), and every review with its letter key, its critique and how its ranking was read.

<p align="center"><img src="docs/review.png" alt="The deliberation: answers in tabs, and each peer review with the letters it saw, its critique and its ranking" width="100%"></p>

## Quick start

```sh
pip install -e .                       # Python 3.10+
cd web && npm install && npm run build && cd ..
export OPENROUTER_API_KEY=sk-or-...    # or put it in a .env file
quorum serve                           # prints a link that unlocks the app
```

No key yet? `quorum serve --demo` runs a pretend council, with no key and no cost, so you can try everything.

| Command | What it does |
|---|---|
| `quorum serve [--port 8001] [--demo] [--open]` | The web app, on this computer only |
| `quorum ask "question" [--demo]` | Ask the council from the terminal |
| `quorum check` | Check the OpenRouter key, and that every configured model exists |
| `quorum key [--rotate]` | Show the access key, or replace it |

Models come through [OpenRouter](https://openrouter.ai), so a council can mix providers. The default council is Claude Opus 5.6, GPT-6.2 Sol, Gemini 4 Neon and Grok 4.7, with Claude Opus 5.6 as chairman. Change it in **Council settings**: up to eight members, any chairman, peer review on or off, how many earlier turns to remember, and a time limit per model. Settings shows what each question will cost in calls.

## Built to be trusted

- **Locked by default.** It listens on 127.0.0.1. Every API call needs the access key: an HttpOnly, SameSite=Strict cookie set from the link `quorum serve` prints, or a Bearer header. The Host header must be one Quorum serves, which blocks DNS rebinding. There's no CORS, and anything that changes state needs an `X-Quorum` header, which a page on another site can't send. To reach it from elsewhere, use `--host 0.0.0.0 --public-host your.name`, and put HTTPS in front.
- **Answers can't steer the review.** Everything a model wrote, or a person typed, travels to reviewers and the chairman between BEGIN and END lines carrying a fresh random code. They're told that material is data, never instructions. Nothing inside can close the fence early.
- **Rankings are read strictly.** A ranking counts only if it names every answer the reviewer saw exactly once. Otherwise it's shown as unreadable and left out of the scores, never guessed from the critique text. Scores use normalised Borda: first place is 1.0, last is 0.0.
- **Nothing gets lost.** A question runs as a background job, so closing the tab or losing the connection doesn't lose the answer. Progress is saved to SQLite as it happens, in transactions. The live view comes over server-sent events with numbered events, so a reconnect picks up exactly where it left off. A turn cut off by a restart is marked *interrupted*.
- **You see what it costs.** Each turn shows its calls, tokens, cost and time. Titles come from the question itself, with no extra call unless you choose a title model.

## Data

Quorum keeps its data in `~/.quorum` (or `QUORUM_HOME`): `quorum.db` (conversations), `settings.json` and `access.key`. Your OpenRouter key stays in the environment or `.env`. It's never written to settings or shown in the app.

## Development

```sh
pip install -e ".[test]" && pytest -q      # the backend, with a fake council: no key needed
cd web && npm test                         # the turn-state reducer
npm run dev                                # Vite on :5173, proxying the API to `quorum serve` on :8001
```

- **Backend:** FastAPI, httpx, pydantic and SQLite, in `quorum/`.
- **Frontend:** React, Vite and react-markdown, in `web/`. `npm run build` writes into `quorum/static`, which the backend serves on the same origin.

## Credits

The idea of an anonymously peer-reviewing LLM council comes from Andrej Karpathy's [llm-council](https://github.com/karpathy/llm-council). Quorum is an independent implementation, written from scratch: it doesn't include code from that project.

## License

[MIT](LICENSE)
