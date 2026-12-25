# Connecting providers

Quorum calls each provider directly, using your own credentials. This page covers two things:

1. **How it works today:** API keys, plus local models that need no key.
2. **Where it's going:** signing in with your account instead of pasting a key. This covers what each provider allows, what Quorum would build, and the decision still open.

The app has the same steps for every provider: open the **?** button next to Settings, or the *How to get keys* link in Settings → Providers.

---

## 1. Today: keys

| Provider | Get a key | Key looks like | Paste it in | Or set (environment or `.env`) | Model ids |
|---|---|---|---|---|---|
| Claude (Anthropic) | [Claude Console → API keys](https://console.anthropic.com/settings/keys) | `sk-ant-…` | Settings → Providers → Anthropic | `ANTHROPIC_API_KEY` | `anthropic/claude-opus-5-5` |
| GPT (OpenAI) | [OpenAI Platform → API keys](https://platform.openai.com/api-keys) | `sk-…` | Settings → Providers → OpenAI | `OPENAI_API_KEY` | `openai/gpt-6.2-sol` |
| Gemini (Google) | [Google AI Studio → API keys](https://aistudio.google.com/apikey) | `AIza…` | Settings → Providers → Google | `GEMINI_API_KEY` or `GOOGLE_API_KEY` | `google/gemini-4-neon` |
| Local models (Ollama) | [Install Ollama](https://ollama.com/download), then `ollama pull <model>` | no key | found on its own; set the address in Settings if it runs elsewhere | — | `ollama/deepseek-r1` |
| Other servers (LM Studio, vLLM, llama.cpp, any OpenAI-compatible API) | from that server | optional | Settings → Providers → OpenAI-compatible servers: name, address, and the name of the environment variable that holds the key | the variable you named | `<name>/<model>` |

Things to know:

- **Billing.** Claude and GPT bill API use separately from a claude.ai or ChatGPT chat plan, so add credit on the developer platform first. Gemini has a free tier.
- **Claude without a key.** If you're signed in with Anthropic's command-line tool (`ant auth login`, a Claude Console account), Quorum can use that sign-in instead of a key.
- **Voice messages.** These are transcribed by OpenAI Whisper when an OpenAI key is set. Without one, a Gemini member does it.
- **Where keys live.** Keys saved in the app go to `~/.quorum/keys.json`, a file only your user account can read (or the folder `QUORUM_HOME` points to). They are never sent back to the browser. A key saved in the app wins over one in the environment.
- **Checking.** Run `quorum check` to see every provider's state and try a live call.

---

## 2. Next: sign in with your account

The goal is a **Connect** button per provider. You approve Quorum in your browser once, and Quorum uses your account from then on, with no key to copy. Each provider allows this to a different degree:

| Provider | Account sign-in allowed? | What Quorum would do |
|---|---|---|
| **OpenAI (GPT)** | **Yes.** "Sign in with ChatGPT" is an OAuth 2.0 / OpenID Connect sign-in, widened in late 2026. Requests count against the user's Plus or Pro plan allowance instead of an API bill, and users can cap each app's weekly use. Reportedly, open-source apps can enable it themselves; hosted or commercial apps go through a limited trial. | **Connect ChatGPT**: a browser sign-in, then Quorum stores the token and keeps it refreshed. These tokens work with OpenAI's Responses API, so the router gets a Responses path next to the current one. |
| **Anthropic (Claude)** | **Only with a developer account.** Anthropic's terms (updated early 2026) don't let third-party apps use Free, Pro or Max subscription sign-ins, or offer "log in with Claude.ai". The allowed route is a browser sign-in to a **Claude Console** account, billed at API rates. | **Connect Claude**: runs Anthropic's own browser sign-in (`ant auth login`). The Anthropic SDK picks that sign-in up by itself. A pasted key stays as the fallback. |
| **Google (Gemini)** | **Possible, but not smooth.** The Gemini API supports OAuth. Each user would need their own Google Cloud project, consent screen and OAuth client. A public app needs a reviewed OAuth client registered by its owner. | Keep the AI Studio key (one click opens the page; the key is checked when saved). Use `gcloud` application-default credentials if they're already on the machine. Full Google OAuth later, if wanted. |
| **Ollama** | Nothing to sign in to for local models. | Already detected automatically. |

### How it would be built

- **Settings:** each provider is a card showing *Connected*, *Expires soon* or *Not connected*, with Connect and Disconnect buttons.
- **Sign-in flow:** OAuth with PKCE, redirecting back to Quorum's own loopback address (`127.0.0.1`), so no client secret is built into the app.
- **Token storage:** tokens are kept like keys are today (a private file, never sent to the browser), refreshed quietly, and deleted on Disconnect.
- **Status:** the `/api/providers` endpoint and `quorum check` report the sign-in method and when it expires.

### Open decision: who signs in?

- **One person, on their own computer** (how Quorum runs today). Everything above is straightforward, and it fits OpenAI's self-serve route for open-source apps. **This is the recommended first step.**
- **Many people sharing one hosted Quorum**, each with their own accounts. This is a much larger change:
  - Quorum needs its own user accounts.
  - Each person's tokens must be stored separately and encrypted.
  - Sign-ins must redirect to a public HTTPS address.
  - OpenAI puts such apps in its hosted-app trial.
  - Anthropic still requires each user to bring a Console account.

### Before building

The OpenAI details above come from secondary write-ups, and sources disagree on the dates of Anthropic's policy changes. Confirm the endpoints, scopes and eligibility rules against each provider's own documentation before writing code.

Sources:
- [Sign in with ChatGPT for developers (DEV Community)](https://dev.to/hassann/sign-in-with-chatgpt-for-developers-the-oauth-flow-plan-usage-and-what-it-means-for-your-api-bill-48f7)
- [Sign in with ChatGPT (apidog)](https://apidog.com/blog/sign-in-with-chatgpt/)
- [ChatGPT Plus/Pro limits in third-party apps (xenospectrum)](https://xenospectrum.com/en/chatgpt-sign-in-subscription-apps/)
- [Anthropic bans subscription OAuth in third-party apps (WinBuzzer)](https://winbuzzer.com/2026/02/19/anthropic-bans-claude-subscription-oauth-in-third-party-apps-xcxwbn/)
- [Anthropic officially bans subscription auth for third-party use (AlternativeTo)](https://alternativeto.net/news/2026/2/anthropic-officially-bans-using-subscription-authentication-for-third-party-claude-use)
- [Gemini API: Authentication with OAuth quickstart (Google)](https://ai.google.dev/gemini-api/docs/oauth)
