import { useMemo, useState } from 'react';
import { Icon, Logo } from './Bits.jsx';

function ago(iso) {
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
}

function group(iso) {
  const d = new Date(iso), now = new Date();
  const days = Math.round((new Date(now.toDateString()) - new Date(d.toDateString())) / 86400000);
  return days <= 0 ? 'Today' : days === 1 ? 'Yesterday' : days < 7 ? 'This week' : 'Earlier';
}

export default function Sidebar({ conversations, currentId, onSelect, onNew, onDelete, onSettings, onHelp, demo, open, onClose }) {
  const [q, setQ] = useState('');
  const groups = useMemo(() => {
    const out = [];
    for (const c of conversations.filter((c) => c.title.toLowerCase().includes(q.trim().toLowerCase()))) {
      const g = group(c.updated_at);
      if (!out.length || out[out.length - 1].label !== g) out.push({ label: g, items: [] });
      out[out.length - 1].items.push(c);
    }
    return out;
  }, [conversations, q]);

  return (
    <aside className={`sidebar ${open ? 'open' : ''}`}>
      <div className="brand">
        <Logo size={34} />
        <span className="brand-name">Quorum</span>
        {demo && <span className="pill">demo</span>}
        <button type="button" className="icon-btn only-narrow" onClick={onClose} aria-label="Close menu"><Icon name="x" /></button>
      </div>
      <button type="button" className="btn primary wide" onClick={onNew}><Icon name="plus" /> New question</button>
      {conversations.length > 4 && (
        <label className="search">
          <Icon name="search" size={14} />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search conversations" aria-label="Search conversations" />
        </label>
      )}
      <nav className="conversations" aria-label="Conversations">
        {conversations.length === 0 && <p className="muted small pad">Your conversations appear here.</p>}
        {conversations.length > 0 && groups.length === 0 && <p className="muted small pad">Nothing matches “{q}”.</p>}
        {groups.map((g) => (
          <div key={g.label}>
            <p className="group-label">{g.label}</p>
            {g.items.map((c) => (
              <div key={c.id} className={`conv ${c.id === currentId ? 'on' : ''}`}>
                <button type="button" className="conv-main" onClick={() => onSelect(c.id)}>
                  <span className="conv-title">{c.title}</span>
                  <span className="conv-meta">{c.turn_count} {c.turn_count === 1 ? 'question' : 'questions'} · {ago(c.updated_at)}</span>
                </button>
                <button type="button" className="icon-btn conv-del" aria-label={`Delete ${c.title}`}
                  onClick={() => { if (window.confirm(`Delete "${c.title}"? This can't be undone.`)) onDelete(c.id); }}>
                  <Icon name="trash" size={14} />
                </button>
              </div>
            ))}
          </div>
        ))}
      </nav>
      <div className="side-foot">
        <button type="button" className="btn ghost wide" onClick={onSettings}><Icon name="gear" /> Settings</button>
        <button type="button" className="btn ghost" onClick={onHelp} aria-label="Help: connecting models" title="Help: connecting models"><Icon name="help" /></button>
      </div>
    </aside>
  );
}
