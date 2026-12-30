// Unit tests for the pure helpers in waypoint.js.
// Run with: node --test   (or: npm test)
'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const Waypoint = require('..');

const { slugify, resolveTheme, readingProgress, searchIndex, activeHeading } = Waypoint.util;

test('loads in Node without a DOM and exposes the API', () => {
  assert.equal(typeof Waypoint.version, 'string');
  assert.equal(typeof Waypoint.init, 'function');
  assert.doesNotThrow(() => Waypoint.init());
});

test('slugify makes URL-safe ids', () => {
  assert.equal(slugify('Reading a Tide Table'), 'reading-a-tide-table');
  assert.equal(slugify('  What’s new?  '), 'what-s-new');
  assert.equal(slugify('Café déjà vu'), 'cafe-deja-vu');
  assert.equal(slugify('!!!'), 'section');
});

test('slugify keeps ids unique when given a set', () => {
  const used = new Set(['zones']);
  assert.equal(slugify('Zones', used), 'zones-2');
  assert.equal(slugify('Zones', used), 'zones-3');
  assert.equal(slugify('Other', used), 'other');
});

test('resolveTheme honours an explicit choice, else the OS', () => {
  assert.equal(resolveTheme('dark', false), 'dark');
  assert.equal(resolveTheme('light', true), 'light');
  assert.equal(resolveTheme('auto', true), 'dark');
  assert.equal(resolveTheme('auto', false), 'light');
  assert.equal(resolveTheme('nonsense', false), 'light');
});

test('readingProgress is clamped to 0..1', () => {
  assert.equal(readingProgress(0, 2000, 1000), 0);
  assert.equal(readingProgress(500, 2000, 1000), 0.5);
  assert.equal(readingProgress(5000, 2000, 1000), 1);
  assert.equal(readingProgress(-10, 2000, 1000), 0);
  assert.equal(readingProgress(0, 800, 1000), 0, 'page that cannot scroll');
});

test('searchIndex requires every term and ranks title matches first', () => {
  const index = [
    { title: 'Glossary', group: 'Reference', text: 'Every zone term explained' },
    { title: 'Zones', group: 'Concepts' },
    { title: 'Low zone species', group: 'Concepts' },
    { title: 'Sea stars', group: 'Concepts' },
  ];
  assert.deepEqual(searchIndex(index, 'zone').map((i) => i.title), ['Zones', 'Low zone species', 'Glossary']);
  assert.deepEqual(searchIndex(index, 'ZONE low').map((i) => i.title), ['Low zone species']);
  assert.deepEqual(searchIndex(index, 'concepts sea').map((i) => i.title), ['Sea stars']);
  assert.deepEqual(searchIndex(index, '   '), []);
  assert.deepEqual(searchIndex(index, 'nothing here'), []);
  assert.equal(searchIndex(index, 'o', 2).length, 2);
});

test('activeHeading picks the last heading above the offset', () => {
  assert.equal(activeHeading([200, 600, 900], 100), -1);
  assert.equal(activeHeading([-300, 50, 900], 100), 1);
  assert.equal(activeHeading([-900, -500, -100], 100), 2);
  assert.equal(activeHeading([], 100), -1);
});
