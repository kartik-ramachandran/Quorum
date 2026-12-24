import { useState } from 'react';
import { api } from '../api.js';
import { Icon, Seats } from './Bits.jsx';

export default function Lock({ onUnlocked }) {
  const [key, setKey] = useState('');
  const [error, setError] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    setError('');
    try {
      await api.unlock(key);
      onUnlocked();
    } catch (err) {
      setError(err.message);
    }
  };
  return (
    <main className="lock">
      <form className="lock-card" onSubmit={submit}>
        <Seats size={56} />
        <h1>Quorum is locked</h1>
        <p className="muted">Open the link that <code>quorum serve</code> printed, or paste the access key (run <code>quorum key</code> to see it).</p>
        <input type="password" value={key} onChange={(e) => setKey(e.target.value)} placeholder="Access key" autoFocus aria-label="Access key" />
        {error && <p className="notice bad"><Icon name="alert" size={14} /> {error}</p>}
        <button type="submit" className="btn primary wide" disabled={!key.trim()}><Icon name="lock" /> Unlock</button>
      </form>
    </main>
  );
}
