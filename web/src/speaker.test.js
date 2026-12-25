import { test } from 'node:test';
import assert from 'node:assert/strict';
import { chunks, plain } from './speaker.js';

test('markdown is read as plain sentences', () => {
  assert.equal(plain('## Plan\n\n**Start small.** See [docs](https://x).'), 'Plan. Start small. See docs.');
});

test('speech starts with a short chunk, and no chunk is huge', () => {
  const text = 'This is a long first sentence, which goes on for quite a while about the trade-offs involved in the choice, '.repeat(3) + 'Short end.';
  const parts = chunks(text);
  assert.ok(parts[0].length <= 160, parts[0]);
  assert.ok(parts.every((p) => p.length <= 400));
  assert.equal(parts.join(' ').replace(/\s+/g, ' ').length >= text.trim().length - 5, true);
});
