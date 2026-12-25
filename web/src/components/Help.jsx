import { useEffect, useState } from 'react';
import { api } from '../api.js';
import { Icon } from './Bits.jsx';

// How to connect each provider. Plain steps, a link straight to the right page, and whether it's connected already.
const GUIDES = [
  {
    id: 'anthropic',
    name: 'Claude',
    by: 'Anthropic',
    prefix: 'anthropic/',
    example: 'anthropic/claude-opus-5-5',
    link: ['https://console.anthropic.com/settings/keys', 'Open the Claude Console keys page'],
    steps: [
      'Sign in to the Claude Console (a developer account, separate from a claude.ai chat plan).',
      'Add credit under Billing. API use is billed per token; a Pro or Max chat plan doesn’t cover it.',
      'Create a key. It starts with `sk-ant-`.',
      'Paste it in Settings → Providers, next to Anthropic, and press Save.',
    ],
    env: 'ANTHROPIC_API_KEY',
    extra: 'Already signed in with Anthropic’s command-line tool (`ant auth login`)? Quorum can use that sign-in instead of a key.',
  },
  {
    id: 'openai',
    name: 'GPT',
    by: 'OpenAI',
    prefix: 'openai/',
    example: 'openai/gpt-6.2-sol',
    link: ['https://platform.openai.com/api-keys', 'Open the OpenAI keys page'],
    steps: [
      'Sign in to the OpenAI Platform with your OpenAI account.',
      'Add credit under Billing. API use is billed separately from a ChatGPT Plus or Pro plan.',
      'Create a secret key. It starts with `sk-`.',
      'Paste it in Settings → Providers, next to OpenAI, and press Save.',
    ],
    env: 'OPENAI_API_KEY',
    extra: 'Voice messages are transcribed with OpenAI’s Whisper when an OpenAI key is set.',
  },
  {
    id: 'google',
    name: 'Gemini',
    by: 'Google',
    prefix: 'google/',
    example: 'google/gemini-4-neon',
    link: ['https://aistudio.google.com/apikey', 'Open Google AI Studio keys'],
    steps: [
      'Sign in to Google AI Studio with a Google account.',
      'Create an API key. There is a free tier; add billing for higher limits.',
      'The key starts with `AIza`.',
      'Paste it in Settings → Providers, next to Google, and press Save.',
    ],
    env: 'GEMINI_API_KEY (or GOOGLE_API_KEY)',
  },
  {
    id: 'ollama',
    name: 'Local models',
    by: 'Ollama: DeepSeek, Llama, Qwen, Mistral…',
    prefix: 'ollama/',
    example: 'ollama/deepseek-r1',
    link: ['https://ollama.com/download', 'Download Ollama'],
    steps: [
      'Install Ollama and start it. It runs on this computer, so there is no key and nothing to pay.',
      'Fetch a model in a terminal, for example `ollama pull deepseek-r1`.',
      'Quorum finds it on its own. If Ollama runs somewhere else, set its address in Settings → Providers.',
      'Add the model to your team as `ollama/` followed by its name.',
    ],
  },
  {
    id: 'other',
    name: 'Other servers',
    by: 'LM Studio, vLLM, llama.cpp, any OpenAI-compatible API',
    prefix: 'yourname/',
    example: 'lab/qwen3-32b',
    steps: [
      'Start the server and note its address, for example `http://127.0.0.1:1234/v1` for LM Studio.',
      'In Settings → Providers, under OpenAI-compatible servers, give it a short name and paste the address.',
      'If it needs a key, put the key in an environment variable (for example `DEEPSEEK_API_KEY`) and type that name in the key variable box.',
      'Add models to your team as the name, a slash, and the model id.',
    ],
  },
];

// Steps are plain strings; `backticks` mark a command or value to show as code.
function Step({ text }) {
  return text.split('`').map((part, i) => (i % 2 ? <code key={i}>{part}</code> : part));
}

export default function Help({ onClose, onSettings, start = 'anthropic' }) {
  const [tab, setTab] = useState(start);
  const [providers, setProviders] = useState([]);
  useEffect(() => { api.providers().then((r) => setProviders(r.providers || [])).catch(() => {}); }, []);

  const g = GUIDES.find((x) => x.id === tab) || GUIDES[0];
  const status = (id) => (id === 'other'
    ? providers.find((p) => p.source === 'endpoint' && p.ready)
    : providers.find((p) => p.id === id));
  const ready = (id) => Boolean(status(id)?.ready);

  return (
    <div className="scrim" onClick={onClose}>
      <div className="drawer help" role="dialog" aria-modal="true" aria-label="Connecting models" onClick={(e) => e.stopPropagation()}>
        <header>
          <h2>Connecting models</h2>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close"><Icon name="x" /></button>
        </header>
        <p className="muted">Quorum talks to each provider directly with your own key. Keys stay on this computer and are never shown again once saved.</p>

        <div className="help-tabs" role="tablist" aria-label="Providers">
          {GUIDES.map((x) => (
            <button key={x.id} type="button" role="tab" aria-selected={tab === x.id} className={tab === x.id ? 'on' : ''} onClick={() => setTab(x.id)}>
              <span className={`state ${ready(x.id) ? 'ready' : ''}`} aria-hidden="true" />
              {x.name}
            </button>
          ))}
        </div>

        <section className="help-card" role="tabpanel" aria-label={g.name}>
          <div className="help-head">
            <div>
              <h3>{g.name}</h3>
              <p className="muted small">{g.by}</p>
            </div>
            <span className={`help-status ${ready(g.id) ? 'ok' : ''}`}>
              {ready(g.id) ? 'Connected' : status(g.id)?.note ? status(g.id).note : 'Not connected'}
            </span>
          </div>

          <ol className="help-steps">
            {g.steps.map((s) => <li key={s}><span><Step text={s} /></span></li>)}
          </ol>

          <div className="help-actions">
            {g.link && (
              <a className="btn primary" href={g.link[0]} target="_blank" rel="noopener noreferrer">{g.link[1]} <Icon name="go" size={14} /></a>
            )}
            <button type="button" className="btn" onClick={onSettings}><Icon name="gear" size={14} /> Settings → Providers</button>
          </div>

          <dl className="help-facts">
            <dt>Model ids</dt><dd><code>{g.prefix}</code> then the model, e.g. <code>{g.example}</code></dd>
            {g.env && <><dt>Or set</dt><dd><code>{g.env}</code> in the environment or a <code>.env</code> file next to Quorum, then restart it</dd></>}
          </dl>
          {g.extra && <p className="muted small"><Step text={g.extra} /></p>}
        </section>

        <p className="muted small">To check every provider from a terminal, run <code>quorum check</code>.</p>
      </div>
    </div>
  );
}
