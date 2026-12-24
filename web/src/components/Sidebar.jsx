import { Icon, Seats } from './Bits.jsx';

function ago(iso) {
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return 'just now';
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
}

export default function Sidebar({ conversations, currentId, onSelect, onNew, onDelete, onSettings, demo, open, onClose }) {
  return (
    <aside className={`sidebar ${open ? 'open' : ''}`}>
      <div className="brand">
        <Seats size={30} />
        <span>Quorum</span>
        {demo && <span className="pill">demo</span>}
        <button type="button" className="icon-btn only-narrow" onClick={onClose} aria-label="Close menu"><Icon name="x" /></button>
      </div>
      <button type="button" className="btn primary wide" onClick={onNew}>
        <Icon name="plus" /> New question
      </button>
      <nav className="conversations" aria-label="Conversations">
        {conversations.length === 0 && <p className="muted small pad">Your conversations appear here.</p>}
        {conversations.map((c) => (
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
      </nav>
      <button type="button" className="btn ghost wide" onClick={onSettings}>
        <Icon name="gear" /> Council settings
      </button>
    </aside>
  );
}
