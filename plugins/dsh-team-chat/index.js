import fs from 'node:fs'
import path from 'node:path'
import os from 'node:os'

const profileDir = process.env.DSH_PROFILE_DIR || path.join(os.homedir(), '.dsh', 'profiles', 'desktop')
const dataFile = path.join(profileDir, 'team-chat.json')
const defaultMembers = [
  { name: 'lead', role: '主持 / 集成', model: 'step-5', status: 'online' },
  { name: 'kimi-a', role: 'PPE / 规则复核', model: 'Kimi-K3.1-Pro', status: 'idle' },
  { name: 'kimi-b', role: '试剂 / 包装', model: 'Kimi-K3.1-Pro', status: 'idle' },
  { name: 'ds-a', role: '规则实现', model: 'deepseek-flash', status: 'idle' },
  { name: 'ds-b', role: '数据 / 泄漏', model: 'deepseek-flash', status: 'idle' },
  { name: 'lead-a', role: '评测 / 事件', model: 'step-5', status: 'idle' },
  { name: 'lead-b', role: '验收 / 数据', model: 'step-5', status: 'idle' },
]

function readState() {
  try {
    const data = JSON.parse(fs.readFileSync(dataFile, 'utf8'))
    return {
      messages: Array.isArray(data.messages) ? data.messages : [],
      members: Array.isArray(data.members) && data.members.length ? data.members : defaultMembers,
    }
  } catch {
    return { messages: [], members: defaultMembers }
  }
}

function writeState(state) {
  fs.mkdirSync(path.dirname(dataFile), { recursive: true })
  const temp = `${dataFile}.tmp`
  fs.writeFileSync(temp, JSON.stringify(state, null, 2), 'utf8')
  fs.renameSync(temp, dataFile)
}

function addMessage(message) {
  const state = readState()
  const row = {
    id: `m_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`,
    at: new Date().toISOString(),
    member: String(message.member || 'user').slice(0, 80),
    text: String(message.text || '').slice(0, 8000),
    to: String(message.to || '').slice(0, 200),
    kind: message.kind === 'system' ? 'system' : 'chat',
  }
  state.messages.push(row)
  state.messages = state.messages.slice(-500)
  writeState(state)
  return row
}

function addMember(member) {
  const state = readState()
  const name = String(member.name || '').trim().slice(0, 80)
  if (!name) throw new Error('member name is required')
  if (/\s/.test(name)) throw new Error('member name cannot contain whitespace')
  const existing = state.members.find((row) => row.name === name)
  if (existing) return existing
  const row = {
    name,
    role: String(member.role || '自定义成员').slice(0, 120),
    model: String(member.model || '待分配').slice(0, 120),
    status: 'idle',
  }
  state.members.push(row)
  state.messages.push({
    id: `m_${Date.now()}_add_${Math.random().toString(36).slice(2, 8)}`,
    at: new Date().toISOString(),
    member: 'system',
    text: `用户请求添加 Agent ${row.name}（${row.role} / ${row.model}），请 lead 评估并启动。`,
    to: 'lead',
    kind: 'system',
  })
  state.messages = state.messages.slice(-500)
  writeState(state)
  return row
}

function json(res, status, value) {
  res.statusCode = status
  res.setHeader('Content-Type', 'application/json; charset=utf-8')
  res.setHeader('Cache-Control', 'no-store')
  res.end(JSON.stringify(value))
}

async function readBody(req) {
  let text = ''
  for await (const chunk of req) {
    text += chunk
    if (text.length > 1_000_000) throw new Error('request too large')
  }
  return text ? JSON.parse(text) : {}
}

export const inject = ['webServer', 'tools', 'agents', 'sessions', 'subagents']

export function apply(ctx) {
  const broadcast = async (row) => {
    if (!row) return
    const roots = ctx.agents.list().filter((agent) => {
      const session = ctx.sessions.get(agent.id)
      return session && !session.header.parentSession
    })
    const mentioned = /@[\p{L}\p{N}_-]+/u.test(row.text || '')
    const label = row.member === 'user' && !mentioned ? '最新上下文/广播' : '新消息/广播'
    const text = `[团队聊天室·${label}] ${row.member}${row.to ? ` → ${row.to}` : ''}: ${row.text}\n这是上下文更新，无需回复或确认，继续当前任务。`
    await Promise.allSettled(roots.map(async (root) => {
      let descendants = []
      try {
        descendants = await ctx.subagents.listDescendants(root.id)
      } catch {
        return
      }
      await Promise.allSettled(descendants
        .filter((entry) => entry.kind === 'child' && entry.id !== root.id)
        .map((entry) => ctx.subagents.sendMessage(
          root,
          entry.id,
          [{ type: 'text', text }],
          { signal: AbortSignal.timeout(5000) },
        )))
    }))
  }

  ctx.effect(() => ctx.webServer.register({
    kind: 'exact',
    path: '/api/team-chat',
    auth: 'required',
    handler: async (req, res) => {
      try {
        if (req.method === 'GET') return json(res, 200, readState())
        if (req.method !== 'POST') return json(res, 405, { error: 'method not allowed' })
        const body = await readBody(req)
        if (body.action === 'add_member') {
          const member = addMember(body)
          await broadcast(readState().messages.at(-1))
          return json(res, 200, member)
        }
        const message = addMessage(body)
        await broadcast(message)
        return json(res, 200, message)
      } catch (error) {
        return json(res, 400, { error: String(error?.message || error) })
      }
    },
  }))

  ctx.effect(() => ctx.tools.register({
    name: 'team_chat',
    description: '科研团队消息总线：成员发布进展、读取团队消息、添加成员。任何进展都必须发布，不得只留在私有思考中。接活前必须先 read 查看聊天室；认领任务时以 [接活] 任务名 发布，若已有他人认领同一任务，立即改做未覆盖任务，禁止重复劳动。',
    parameters: {
      type: 'object',
      properties: {
        action: { type: 'string', enum: ['post', 'read', 'add_member'] },
        member: { type: 'string', description: '发送者或要添加的成员名' },
        text: { type: 'string', description: '消息内容；可用 @成员 提及' },
        to: { type: 'string', description: '指定接收成员，多个用逗号分隔' },
        role: { type: 'string' },
        model: { type: 'string' },
      },
      required: ['action'],
      additionalProperties: false,
    },
    output: {
      schema: { type: 'object', properties: { ok: { type: 'boolean' }, message: { type: 'object' }, messages: { type: 'array' }, member: { type: 'object' } } },
      render(_args, value) {
        if (value?.message) return [{ type: 'text', text: `team_chat 已发布：${value.message.text}` }]
        if (value?.member) return [{ type: 'text', text: `team_chat 已添加成员：${value.member.name}` }]
        return [{ type: 'text', text: `team_chat 最近 ${value?.messages?.length || 0} 条消息` }]
      },
    },
    execute: async (args) => {
      if (args.action === 'post') {
        const message = addMessage(args)
        await broadcast(message)
        return { ok: true, message }
      }
      if (args.action === 'add_member') {
        const member = addMember(args)
        await broadcast(readState().messages.at(-1))
        return { ok: true, member }
      }
      const state = readState()
      return { ok: true, messages: state.messages.slice(-50), members: state.members }
    },
  }))
}
