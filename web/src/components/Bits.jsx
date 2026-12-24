import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { provider, shortName } from '../turnState.js';

// The mark: council seats around a table.
export function Seats({ size = 28, active = -1 }) {
  const seats = [0, 1, 2, 3, 4].map((i) => {
    const a = (-90 + i * 72) * (Math.PI / 180);
    return [32 + 19 * Math.cos(a), 32 + 19 * Math.sin(a)];
  });
  return (
    <svg className="seats" width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <circle cx="32" cy="32" r="27" className="seats-ring" />
      {seats.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r="5.2" className={`seat${i === active ? ' on' : ''}`} />
      ))}
      <circle cx="32" cy="32" r="7.5" className="seat-chair" />
    </svg>
  );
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
  };
  return (
    <svg className="icon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={paths[name]} />
    </svg>
  );
}
