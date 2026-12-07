import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, readdirSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { emitTelemetry, isSynthetic } from '../dist/telemetry.js';

test('only an exact operator credential classifies synthetic traffic', () => {
  const before=process.env.APPLICATION_MCP_SYNTHETIC_KEY;
  try {
    process.env.APPLICATION_MCP_SYNTHETIC_KEY='a'.repeat(48);
    assert.equal(isSynthetic({headers:{'x-jobmcp-synthetic-key':'true'}}),false);
    assert.equal(isSynthetic({headers:{'x-jobmcp-synthetic-key':'a'.repeat(48)}}),true);
    assert.equal(isSynthetic({headers:{'x-jobmcp-synthetic-key':['a'.repeat(48)]}}),false);
  } finally { if(before===undefined)delete process.env.APPLICATION_MCP_SYNTHETIC_KEY;else process.env.APPLICATION_MCP_SYNTHETIC_KEY=before; }
});
test('durable daily telemetry contains event IDs but no operator credential', () => {
  const root=mkdtempSync(join(tmpdir(),'telemetry-test-')),old=process.env.APPLICATION_MCP_TELEMETRY_DIR;
  try {
    process.env.APPLICATION_MCP_TELEMETRY_DIR=root;
    emitTelemetry('MCP_TRAFFIC_V2',{timestamp:new Date().toISOString(),synthetic:true,status:200});
    const text=readFileSync(join(root,readdirSync(root)[0]),'utf8');
    const event=JSON.parse(text.slice(text.indexOf(' ')));
    assert.equal(event.schemaVersion,3); assert.match(event.eventId,/^[a-f0-9-]{36}$/);
    assert.equal(event.synthetic,true); assert.ok(!text.includes('synthetic-key'));
  } finally { if(old===undefined)delete process.env.APPLICATION_MCP_TELEMETRY_DIR;else process.env.APPLICATION_MCP_TELEMETRY_DIR=old;rmSync(root,{recursive:true}); }
});
