// Same-origin API client. The access key travels as an HttpOnly cookie; writes carry X-Quorum,
// which pages on other sites can't send.

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

async function call(method, path, body) {
  const res = await fetch(path, {
    method,
    credentials: 'same-origin',
    headers: {
      ...(method !== 'GET' ? { 'X-Quorum': '1' } : {}),
      ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
    },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  let data = null;
  try { data = await res.json(); } catch { data = null; }
  if (!res.ok) {
    const detail = data && (data.detail || data.error);
    const message = Array.isArray(detail) ? detail.map((d) => d.msg).join('; ') : detail;
    throw new ApiError(res.status, message || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  me: () => call('GET', '/api/me'),
  unlock: (key) => call('POST', '/api/unlock', { key }),
  settings: () => call('GET', '/api/settings'),
  saveSettings: (s) => call('PUT', '/api/settings', s),
  models: () => call('GET', '/api/models'),
  providers: () => call('GET', '/api/providers'),
  saveKeys: (keys) => call('PUT', '/api/providers/keys', keys),
  conversations: () => call('GET', '/api/conversations'),
  createConversation: () => call('POST', '/api/conversations'),
  conversation: (id) => call('GET', `/api/conversations/${id}`),
  rename: (id, title) => call('PATCH', `/api/conversations/${id}`, { title }),
  remove: (id) => call('DELETE', `/api/conversations/${id}`),
  ask: (id, question, attachments = []) => call('POST', `/api/conversations/${id}/turns`, { question, attachments }),
  transcribe: (audio, mime) => call('POST', '/api/transcribe', { audio, mime }),
  voice: () => call('GET', '/api/voice'),
  downloadVoice: () => call('POST', '/api/voice/download'),
};

// Server-sent events through the browser's EventSource: it reassembles events that arrive split
// across network chunks, and reconnects with Last-Event-ID so nothing is missed or repeated.
export function listen(turnId, onEvent) {
  const source = new EventSource(`/api/turns/${turnId}/events`);
  const kinds = ['title', 'stage', 'plan', 'answer', 'review', 'standings', 'verdict', 'usage', 'failed', 'snapshot', 'end'];
  for (const kind of kinds) {
    source.addEventListener(kind, (e) => {
      let data = {};
      try { data = JSON.parse(e.data); } catch { /* a malformed event is skipped, never fatal */ }
      onEvent(kind, data);
      if (kind === 'end') source.close();
    });
  }
  return () => source.close();
}
