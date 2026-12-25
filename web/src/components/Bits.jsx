import { useState } from 'react';
import { flushSync } from 'react-dom';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { provider, shortName } from '../turnState.js';

// The mark: a Q drawn as an orbit. The ring is the team, the core the orchestrator, the tail the answer.
export function Logo({ size = 28, className = '' }) {
  return <img className={`logo ${className}`} src="/logo.svg" width={size} height={size} alt="" aria-hidden="true" />;
}

const HUES = { anthropic: 24, openai: 160, google: 215, 'x-ai': 280, 'meta-llama': 200, mistralai: 12, deepseek: 230, moonshotai: 320, qwen: 260 };

export function hue(model) {
  const p = provider(model);
  if (p in HUES) return HUES[p];
  let h = 0;
  for (const c of p) h = (h * 31 + c.charCodeAt(0)) % 360;
  return h;
}

export function ModelDot({ model }) {
  return <span className="dot" style={{ '--h': hue(model) }} aria-hidden="true" />;
}

export function ModelName({ model, strong = false }) {
  return (
    <span className="model-name" title={model}>
      <ModelDot model={model} />
      {strong ? <b>{shortName(model)}</b> : shortName(model)}
    </span>
  );
}

// Light or dark, remembered in this browser. Light unless you choose otherwise.
// Switching sweeps the new theme across the page in a circle from the switch (View Transitions),
// while the pill stretches over and the icon spins in. Reduced motion gets a plain swap.
export function ThemeSwitch() {
  const [theme, setTheme] = useState(() => (document.documentElement.classList.contains('dark') ? 'dark' : 'light'));
  const [moved, setMoved] = useState(false);

  const pick = (t, event) => {
    if (t === theme) return;
    try { localStorage.setItem('quorum-theme', t); } catch { /* fine: it just won't be remembered */ }
    const apply = () => {
      flushSync(() => { setTheme(t); setMoved(true); });
      document.documentElement.classList.toggle('dark', t === 'dark');
    };
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!document.startViewTransition || calm) { apply(); return; }

    const r = event.currentTarget.getBoundingClientRect();
    const x = r.left + r.width / 2, y = r.top + r.height / 2;
    const reach = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y));
    const sweep = document.startViewTransition(apply);
    sweep.ready.then(() => {
      document.documentElement.animate(
        { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${reach}px at ${x}px ${y}px)`] },
        { duration: 750, easing: 'cubic-bezier(.65, 0, .25, 1)', pseudoElement: '::view-transition-new(root)' },
      );
    }).catch(() => { /* the swap still happened, just without the sweep */ });
  };

  return (
    <div className={`theme-switch ${theme} ${moved ? 'moved' : ''}`} role="radiogroup" aria-label="Theme">
      <span className="theme-thumb" aria-hidden="true" />
      <span className="theme-stars" aria-hidden="true"><i /><i /><i /></span>
      <button type="button" role="radio" className="sun" aria-checked={theme === 'light'} aria-label="Light" title="Light" onClick={(e) => pick('light', e)}><Icon name="sun" size={15} /></button>
      <button type="button" role="radio" className="moon" aria-checked={theme === 'dark'} aria-label="Dark" title="Dark" onClick={(e) => pick('dark', e)}><Icon name="moon" size={15} /></button>
    </div>
  );
}

export function Markdown({ children }) {
  return (
    <div className="md">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{ a: ({ node, ...props }) => <a {...props} target="_blank" rel="noopener noreferrer" /> }}
      >
        {children || ''}
      </ReactMarkdown>
    </div>
  );
}

export function Spinner() {
  return <span className="spinner" aria-hidden="true" />;
}

export function Icon({ name, size = 16 }) {
  const paths = {
    plus: 'M12 5v14M5 12h14',
    send: 'M5 12h14M13 6l6 6-6 6',
    gear: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z',
    trash: 'M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6',
    x: 'M18 6 6 18M6 6l12 12',
    check: 'M20 6 9 17l-5-5',
    alert: 'M12 9v4M12 17h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z',
    chevron: 'm9 18 6-6-6-6',
    brain: 'M9.5 2A2.5 2.5 0 0 1 12 4.5v15a2.5 2.5 0 0 1-4.9.7A2.5 2.5 0 0 1 4.6 17a2.5 2.5 0 0 1-1-4.3A2.5 2.5 0 0 1 4.6 8 2.5 2.5 0 0 1 7.1 4.6 2.5 2.5 0 0 1 9.5 2zM14.5 2A2.5 2.5 0 0 0 12 4.5v15a2.5 2.5 0 0 0 4.9.7 2.5 2.5 0 0 0 2.5-3.2 2.5 2.5 0 0 0 1-4.3 2.5 2.5 0 0 0-1-4.7 2.5 2.5 0 0 0-2.5-3.4A2.5 2.5 0 0 0 14.5 2z',
    lock: 'M5 11h14v10H5zM8 11V7a4 4 0 0 1 8 0v4',
    menu: 'M3 6h18M3 12h18M3 18h18',
    search: 'M21 21l-4.3-4.3M19 11a8 8 0 1 1-16 0 8 8 0 0 1 16 0z',
    doc: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 13h8M8 17h5',
    clip: 'M21.4 11.1 12.2 20.3a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5',
    mic: 'M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3zM19 10v2a7 7 0 0 1-14 0v-2M12 19v3',
    speaker: 'M11 5 6 9H2v6h4l5 4zM15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14',
    stop: 'M6 6h12v12H6z',
    help: 'M12 22a10 10 0 1 1 0-20 10 10 0 0 1 0 20zM9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3M12 17h.01',
    sun: 'M12 4V2M12 22v-2M4.9 4.9 3.5 3.5M20.5 20.5l-1.4-1.4M4 12H2M22 12h-2M4.9 19.1l-1.4 1.4M20.5 3.5l-1.4 1.4M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0z',
    moon: 'M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z',
    go: 'M7 17 17 7M8 7h9v9',
  };
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  );
}
