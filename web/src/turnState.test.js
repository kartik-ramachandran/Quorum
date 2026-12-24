import { test } from 'node:test';
import assert from 'node:assert/strict';
import { applyEvent, emptyTurn, money, shortName } from './turnState.js';

test('events build the turn step by step', () => {
  let s = emptyTurn({ id: 't', question: 'Q?', status: 'running' });
  s = applyEvent(s, 'stage', { stage: 'answers', models: ['a/one', 'b/two'] });
  s = applyEvent(s, 'answer', { model: 'b/two', ok: true, content: 'B' });
  s = applyEvent(s, 'answer', { model: 'a/one', ok: false, error: 'HTTP 503' });
  assert.deepEqual(s.members, ['a/one', 'b/two']);
  assert.equal(s.answers.length, 2);
  s = applyEvent(s, 'review', { reviewer: 'b/two', ranking_models: ['a/one'] });
  s = applyEvent(s, 'review', { reviewer: 'b/two', ranking_models: ['a/one'], again: true });
  assert.equal(s.reviews.length, 1, 'a replayed event replaces, never duplicates');
  s = applyEvent(s, 'verdict', { model: 'a/one', ok: true, content: 'V' });
  s = applyEvent(s, 'end', { status: 'done' });
  assert.equal(s.status, 'done');
  assert.equal(s.verdict.content, 'V');
});

test('rounds keep answers apart, and plans are listed', () => {
  let s = emptyTurn({ id: 't', question: 'Q?', status: 'running' });
  s = applyEvent(s, 'plan', { round: 1, action: 'consult', tasks: [{ member: 'a/one', task: 'x' }] });
  s = applyEvent(s, 'answer', { id: '1:a/one', round: 1, model: 'a/one', ok: true });
  s = applyEvent(s, 'answer', { id: '2:a/one', round: 2, model: 'a/one', ok: true });
  s = applyEvent(s, 'plan', { round: 2, action: 'answer' });
  assert.equal(s.answers.length, 2, 'the same member in two rounds is two answers');
  assert.equal(s.plan.length, 2);
  assert.equal(s.mode, 'orchestrated');
});

test('a snapshot restores a finished turn', () => {
  const s = applyEvent(emptyTurn({ id: 't', question: 'Q?', status: 'running' }), 'snapshot',
    { status: 'interrupted', result: { answers: [{ model: 'a/one', ok: true }] } });
  assert.equal(s.status, 'interrupted');
  assert.equal(s.answers.length, 1);
});

test('helpers', () => {
  assert.equal(shortName('anthropic/claude-opus-5.6'), 'claude-opus-5.6');
  assert.equal(money(0.0021), '$0.0021');
  assert.equal(money(0.5), '$0.50');
});
