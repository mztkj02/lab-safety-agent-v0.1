import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'team-chat-test-'))
process.env.DSH_PROFILE_DIR = tmp
const { apply } = await import('./index.js')
let tool
let handler
const sent = []
const root = { id: 'root' }
const ctx = {
  effect(fn) { fn(); return () => {} },
  webServer: { register(route) { handler = route.handler; return () => {} } },
  tools: { register(definition) { tool = definition; return () => {} } },
  agents: { list() { return [root] } },
  sessions: { get() { return { header: {} } } },
  subagents: {
    async listDescendants() { return [{ kind: 'child', id: 'child-a' }, { kind: 'child', id: 'child-b' }] },
    async sendMessage(sender, target, content) { sent.push({ sender, target, content }); return 'ok' },
  },
}
apply(ctx)
await tool.execute({ action: 'post', member: 'user', text: '继续推进验收' })
assert.equal(sent.length, 2)
assert.match(sent[0].content[0].text, /最新上下文\/广播/)
assert.match(sent[0].content[0].text, /继续推进验收/)
sent.length = 0
await tool.execute({ action: 'post', member: 'user', text: '@ds-a 复核规则' })
assert.equal(sent.length, 2)
assert.match(sent[0].content[0].text, /新消息\/广播/)
assert.match(sent[0].content[0].text, /@ds-a 复核规则/)
fs.rmSync(tmp, { recursive: true, force: true })
console.log('team-chat broadcast test passed')
