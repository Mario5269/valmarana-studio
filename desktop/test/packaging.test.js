'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { resourcePaths } = require('../src/paths');

// A resource may be copied directly or included under a packaged directory.
test('every resource the installed app reads is packaged by electron-builder', () => {
  const yml = fs.readFileSync(path.join(__dirname, '..', 'electron-builder.yml'), 'utf8');
  const packaged = [...yml.matchAll(/^\s+to:\s*(\S+)\s*$/gm)].map((m) => m[1]);
  const saved = process.resourcesPath;
  process.resourcesPath = path.join(path.sep, 'res');
  try {
    for (const [key, p] of Object.entries(resourcePaths(true))) {
      const relativePath = path.relative(process.resourcesPath, p).split(path.sep).join('/');
      const included = packaged.some((target) => relativePath === target || relativePath.startsWith(`${target}/`));
      assert.ok(included, `${key} reads resources/${relativePath}, which electron-builder.yml does not package`);
    }
  } finally {
    process.resourcesPath = saved;
  }
});

test('the ACE-Step-first package does not ship sources for deferred engines', () => {
  const yml = fs.readFileSync(path.join(__dirname, '..', 'electron-builder.yml'), 'utf8');
  const saved = process.resourcesPath;
  process.resourcesPath = path.join(path.sep, 'res');
  try {
    const resources = resourcePaths(true);
    assert.doesNotMatch(yml, /to:\s*(sa3-server|prompt-assistant)\b/);
    assert.equal('sa3Server' in resources, false);
    assert.equal('promptAssistant' in resources, false);
  } finally {
    process.resourcesPath = saved;
  }
});
