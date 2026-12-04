// FEKERNI Member 4: independent boundary, negative, and safety unit tests.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { validateRoutine, validateContact, ValidationError, wordCount } from '../src/domain/validation.mjs';
import { judge, followUpsDue, caregiverMessage } from '../src/domain/rules.mjs';
import { classifyByRules } from '../src/agent/safety.mjs';

const medication = { id: 'med1', kind: 'medication', type: 'tablet', title: 'Morning medicine', time: '08:00' };

test('M4-01: 30-second follow-up boundary is exact', () => {
  assert.equal(followUpsDue(0, 29_999), 0);
  assert.equal(followUpsDue(0, 30_000), 1);
  assert.equal(followUpsDue(0, 179_999), 5);
});

test('M4-02: escalation occurs at exactly 180 seconds when phone is connected', () => {
  const run = { status: 'reminding', startedAt: 0, restarted: false };
  assert.deepEqual(judge({ run, kind: 'medication', now: 179_999, deviceSeenAt: 179_999 }), { action: 'wait', followUps: 5 });
  assert.deepEqual(judge({ run, kind: 'medication', now: 180_000, deviceSeenAt: 180_000 }), { action: 'escalate', urgency: 'urgent' });
});

test('M4-03: disconnected device restarts once, then escalates', () => {
  const run = { status: 'reminding', startedAt: 0, restarted: false };
  assert.deepEqual(judge({ run, kind: 'item', now: 180_000, deviceSeenAt: null }), { action: 'restart' });
  assert.deepEqual(judge({ run: { ...run, restarted: true }, kind: 'item', now: 180_000, deviceSeenAt: null }), { action: 'escalate', urgency: 'normal' });
});

test('M4-04: completed runs cannot escalate', () => {
  assert.deepEqual(judge({ run: { status: 'done', startedAt: 0, restarted: false }, kind: 'medication', now: 500_000, deviceSeenAt: null }), { action: 'none' });
});

test('M4-05: routine validation rejects duplicate IDs', () => {
  assert.throws(() => validateRoutine({ steps: [medication, { ...medication, time: '09:00' }] }), ValidationError);
});

test('M4-06: routine validation accepts boundary times and rejects malformed times', () => {
  for (const time of ['00:00', '23:59']) assert.equal(validateRoutine({ steps: [{ ...medication, time }] })[0].time, time);
  for (const time of ['24:00', '8:00', '12:60']) assert.throws(() => validateRoutine({ steps: [{ ...medication, time }] }), ValidationError);
});

test('M4-07: contact approval input rejects invalid international phone and normalizes valid input', () => {
  assert.throws(() => validateContact({ name: 'Karim', phone: '0600000000' }), ValidationError);
  assert.deepEqual(validateContact({ name: ' Karim ', phone: '+212 600-000000' }), { name: 'Karim', phone: '+212600000000' });
});

test('M4-08: medical advice and distress phrases trigger safety rules', () => {
  assert.equal(classifyByRules('Which pill should I take?'), 'medical_question');
  assert.equal(classifyByRules('I feel dizzy'), 'needs_help');
  assert.equal(classifyByRules('je suis tombée'), 'needs_help');
});

test('M4-09: caregiver alerts remain short and include task and reminder time', () => {
  for (const cause of ['help', 'answered', 'no_response']) {
    const msg = caregiverMessage({ cause, title: 'Morning medicine', time: '08:00' });
    assert.ok(wordCount(msg) < 25);
    assert.match(msg, /08:00/);
    assert.match(msg, /Morning medicine/);
  }
});
