import { useCallback, useEffect, useRef, useState } from 'react';
import { api, listen } from './api.js';
import { applyEvent, emptyTurn } from './turnState.js';
import { Icon, Logo, ThemeSwitch } from './components/Bits.jsx';
import Composer from './components/Composer.jsx';
import { speak } from './speaker.js';
import Lock from './components/Lock.jsx';
import Settings from './components/Settings.jsx';
import Help from './components/Help.jsx';
import Sidebar from './components/Sidebar.jsx';
import Turn from './components/Turn.jsx';

const EXAMPLES = [
  ['Decide', 'Should a five-person startup use microservices or a monolith? Be specific.'],
  ['Debate', 'What are the strongest arguments for and against a four-day work week?'],
  ['Explain', 'Explain how HTTPS keeps a password safe, step by step, for a smart teenager.'],
];

// A soft light that follows the pointer across cards marked .spot.
function useSpotlight() {
  useEffect(() => {
    const move = (e) => {
      const el = e.target instanceof Element ? e.target.closest('.spot') : null;
      if (!el) return;
      const r = el.getBoundingClientRect();
      el.style.setProperty('--mx', `${e.clientX - r.left}px`);
      el.style.setProperty('--my', `${e.clientY - r.top}px`);
    };
    window.addEventListener('pointermove', move, { passive: true });
    return () => window.removeEventListener('pointermove', move);
  }, []);
}

export default function App() {
  const [me, setMe] = useState(undefined);          // undefined: loading; null: locked
  const [settings, setSettings] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [currentId, setCurrentId] = useState(null);
  const [title, setTitle] = useState('');
  const [turns, setTurns] = useState([]);
  const [showSettings, setShowSettings] = useState(false);
  const [showHelp, setShowHelp] = useState(false);
  const [menu, setMenu] = useState(false);
  const [error, setError] = useState('');
  const [voice, setVoice] = useState(null);
  const settingsRef = useRef(null);
  settingsRef.current = settings;
  const stops = useRef(new Map());
  const bottom = useRef(null);
  const busy = turns.some((t) => t.status === 'running');
  useSpotlight();
  const team = settings ? settings.council : [];

  const refreshList = useCallback(() => api.conversations().then(setConversations).catch(() => {}), []);

  const boot = useCallback(async () => {
    try {
      const info = await api.me();
      setMe(info);
      setSettings(await api.settings());
      api.voice().then(setVoice).catch(() => {});
      refreshList();
    } catch (e) {
      setMe(e.status === 401 ? null : { error: e.message });
    }
  }, [refreshList]);

  useEffect(() => { boot(); }, [boot]);

  const follow = useCallback((turnId) => {
    if (stops.current.has(turnId)) return;
    const stop = listen(turnId, (kind, data) => {
      if (kind === 'title') {
        setTitle(data.title);
        refreshList();
      }
      setTurns((all) => all.map((t) => (t.id === turnId ? applyEvent(t, kind, data) : t)));
      if (kind === 'verdict' && data.content && settingsRef.current?.speak_answers) {
        api.voice().then((v) => { setVoice(v); if (v.ready) speak(turnId, data.content); }).catch(() => {});
      }
      if (kind === 'end') {
        stops.current.delete(turnId);
        refreshList();
      }
    });
    stops.current.set(turnId, stop);
  }, [refreshList]);

  useEffect(() => () => { for (const stop of stops.current.values()) stop(); }, []);

  const open = useCallback(async (id) => {
    for (const stop of stops.current.values()) stop();
    stops.current.clear();
    setMenu(false);
    setError('');
    if (!id) {
      setCurrentId(null);
      setTurns([]);
      setTitle('');
      return;
    }
    try {
      const conv = await api.conversation(id);
      setCurrentId(id);
      setTitle(conv.title);
      setTurns(conv.turns.map(emptyTurn));
      for (const t of conv.turns) if (t.status === 'running') follow(t.id);   // a reload mid-answer picks up where it was
    } catch (e) {
      setError(e.message);
    }
  }, [follow]);

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [turns.length]);

  const ask = async (question, files = []) => {
    setError('');
    try {
      let id = currentId;
      if (!id) {
        const conv = await api.createConversation();
        id = conv.id;
        setCurrentId(id);
        setTitle(conv.title);
      }
      const turn = await api.ask(id, question, files.map((f) => ({ name: f.name, data: f.data })));
      setTurns((all) => [...all, emptyTurn(turn)]);
      follow(turn.id);
      refreshList();
    } catch (e) {
      setError(e.message);
    }
  };

  const remove = async (id) => {
    await api.remove(id).catch((e) => setError(e.message));
    if (id === currentId) open(null);
    refreshList();
  };

  const sky = <div className="aurora" aria-hidden="true"><i /><i /><i /></div>;
  if (me === undefined) return <>{sky}<div className="boot"><Logo size={48} /></div></>;
  if (me === null) return <>{sky}<Lock onUnlocked={boot} /></>;
  if (me.error) return <>{sky}<div className="boot"><p className="notice bad">{me.error}</p></div></>;

  return (
    <>
    {sky}
    <div className="app">
      <Sidebar conversations={conversations} currentId={currentId} onSelect={open} onNew={() => open(null)}
        onDelete={remove} onSettings={() => setShowSettings(true)} onHelp={() => { setShowSettings(false); setShowHelp(true); }} demo={me.demo} open={menu} onClose={() => setMenu(false)} />
      <main className="main">
        <header className="topline">
          <button type="button" className="icon-btn only-narrow" onClick={() => setMenu(true)} aria-label="Open menu"><Icon name="menu" /></button>
          <h1 className="conv-heading">{currentId ? title : 'New question'}</h1>
          <ThemeSwitch />
        </header>

        <div className="scroll">
          {turns.length === 0 ? (
            <section className="hero">
              <Logo size={92} className="hero-logo" />
              <h2>Ask <span className="shine">Quorum.</span></h2>
              <p>
                {settings && settings.mode === 'orchestrated'
                  ? <>Your orchestrator, <b>{settings.chairman.split('/').pop()}</b>, decides how to answer: alone, or by consulting the right members of a team of {settings.council.length}, giving each its own task, and having them review each other.</>
                  : <>{settings ? settings.council.length : 'Several'} models answer independently, review each other's answers without knowing whose they are, and a chairman writes one answer from the best of them.</>}
              </p>
              {!me.ready && (
                <p className="notice"><Icon name="alert" size={14} /> No provider is ready yet. <button type="button" className="link" onClick={() => setShowHelp(true)}>See how to connect one</button>: a key for Claude, GPT or Gemini, or Ollama for local models.</p>
              )}
              <div className="examples">
                {EXAMPLES.map(([kind, q]) => (
                  <button key={q} type="button" className="example spot" onClick={() => ask(q)}>
                    <span className="ex-kind">{kind}</span>
                    <span>{q}</span>
                    <span className="ex-go"><Icon name="go" size={16} /></span>
                  </button>
                ))}
              </div>
            </section>
          ) : (
            <div className="thread" key={currentId || 'new'}>
              {turns.map((t) => <Turn key={t.id} turn={t} team={team} voice={voice} />)}
              <div ref={bottom} />
            </div>
          )}
        </div>

        {error && <p className="notice bad floating"><Icon name="alert" size={14} /> {error}</p>}
        <Composer onAsk={ask} busy={busy} disabled={false} accept={me.accept} maxFiles={me.max_files} maxMb={me.max_mb}
          placeholder={turns.length ? 'Ask a follow-up…' : 'Ask anything…'} />
      </main>
      {showSettings && <Settings onClose={() => { setShowSettings(false); api.me().then(setMe).catch(() => {}); api.voice().then(setVoice).catch(() => {}); }} onSaved={setSettings} onHelp={() => { setShowSettings(false); setShowHelp(true); }} />}
      {showHelp && <Help onClose={() => setShowHelp(false)} onSettings={() => { setShowHelp(false); setShowSettings(true); }} />}
    </div>
    </>
  );
}
