window.__ModuleLoader__.load({
  id: '@local/dsh-team-chat',
  factory(require) {
    const React = require('react')
    const h = React.createElement
    const defaults = [
      { name: 'lead', role: '主持 / 集成', model: 'step-5', status: 'online' },
      { name: 'kimi-a', role: 'PPE / 规则复核', model: 'Kimi-K3.1-Pro', status: 'idle' },
      { name: 'kimi-b', role: '试剂 / 包装', model: 'Kimi-K3.1-Pro', status: 'idle' },
      { name: 'ds-a', role: '规则实现', model: 'deepseek-flash', status: 'idle' },
      { name: 'ds-b', role: '数据 / 泄漏', model: 'deepseek-flash', status: 'idle' },
      { name: 'lead-a', role: '评测 / 事件', model: 'step-5', status: 'idle' },
      { name: 'lead-b', role: '验收 / 数据', model: 'step-5', status: 'idle' },
    ]
    const shell = {
      height: '100%', display: 'flex', flexDirection: 'column', color: '#e5e7eb',
      background: '#0b1220', fontFamily: 'system-ui, -apple-system, Segoe UI, sans-serif', fontSize: 13,
    }
    const header = { padding: '12px 14px', borderBottom: '1px solid #1f2937', display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }
    const button = { border: '1px solid #334155', background: '#111827', color: '#e5e7eb', borderRadius: 8, padding: '6px 10px', cursor: 'pointer' }
    const input = { flex: 1, minWidth: 0, border: '1px solid #334155', background: '#111827', color: '#e5e7eb', borderRadius: 8, padding: '9px 10px', outline: 'none' }
    function renderText(text) {
      const parts = String(text || '').split(/(@[\p{L}\p{N}_-]+)/gu)
      return parts.map((part, index) => part.startsWith('@')
        ? h('span', { key: index, style: { color: '#7dd3fc', fontWeight: 600 } }, part)
        : part)
    }
    function TeamChat() {
      const [messages, setMessages] = React.useState([])
      const [members, setMembers] = React.useState(defaults)
      const [text, setText] = React.useState('')
      const [adding, setAdding] = React.useState(false)
      const [newName, setNewName] = React.useState('')
      const [newRole, setNewRole] = React.useState('')
      const [newModel, setNewModel] = React.useState('')
      const [error, setError] = React.useState('')
      const bottom = React.useRef(null)
      const inputRef = React.useRef(null)
      const sendingRef = React.useRef(false)
      const ignoreClickRef = React.useRef(false)
      const textRef = React.useRef(text)
      textRef.current = text
      const [mention, setMention] = React.useState(null)
      const [mentionIndex, setMentionIndex] = React.useState(0)
      const mentionMembers = React.useMemo(() => {
        if (!mention) return []
        const query = mention.query.toLowerCase()
        return members.filter((member) => member.name.toLowerCase().includes(query)).slice(0, 8)
      }, [members, mention])
      React.useEffect(() => {
        let alive = true
        const tick = () => fetch('/api/team-chat', { credentials: 'same-origin' })
          .then((res) => res.ok ? res.json() : null)
          .then((data) => { if (alive && data) { setMessages(data.messages || []); setMembers(data.members || defaults) } })
          .catch(() => {})
        tick()
        const timer = setInterval(tick, 2000)
        return () => { alive = false; clearInterval(timer) }
      }, [])
      React.useEffect(() => { bottom.current?.scrollIntoView?.({ block: 'end' }) }, [messages])
      const post = async (body) => {
        const res = await fetch('/api/team-chat', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json()
      }
      const send = async () => {
        const value = text.trim()
        if (!value) return
        if (sendingRef.current) return
        sendingRef.current = true
        setError('')
        setMention(null)
        try {
          await post({ member: 'user', text: value })
          if (textRef.current.trim() === value) setText('')
        } catch (e) {
          setError(String(e.message || e))
        } finally {
          sendingRef.current = false
        }
      }
      const updateMention = (value, cursor) => {
        const before = value.slice(0, cursor)
        const start = before.lastIndexOf('@')
        if (start < 0 || (start > 0 && !/\s/.test(value[start - 1]))) { setMention(null); return }
        let end = cursor
        while (end < value.length && !/\s/.test(value[end])) end += 1
        setMention({ start, end, query: value.slice(start + 1, cursor) })
        setMentionIndex(0)
      }
      const insertMention = (member) => {
        if (!mention) return
        const start = mention.start
        const suffix = text.slice(mention.end)
        const spacer = !suffix ? ' ' : (/^\s/.test(suffix) ? '' : ' ')
        const value = `${text.slice(0, start)}@${member.name}${spacer}${suffix}`
        const cursor = start + member.name.length + 1 + spacer.length
        setText(value)
        setMention(null)
        requestAnimationFrame(() => {
          inputRef.current?.focus()
          inputRef.current?.setSelectionRange(cursor, cursor)
        })
      }
      const add = async () => {
        if (!newName.trim()) return
        setError('')
        try {
          await post({ action: 'add_member', member: newName.trim(), role: newRole.trim(), model: newModel.trim() })
          setAdding(false); setNewName(''); setNewRole(''); setNewModel('')
          const data = await fetch('/api/team-chat', { credentials: 'same-origin' }).then((r) => r.json())
          setMembers(data.members || defaults)
        } catch (e) { setError(String(e.message || e)) }
      }
      return h('div', { style: shell },
        h('div', { style: header },
          h('div', null,
            h('div', { style: { fontWeight: 700, fontSize: 15 } }, '科研团队聊天室'),
            h('div', { style: { color: '#94a3b8', marginTop: 2 } }, '进展透明共享 · 支持 @成员')),
          h('button', { style: button, onClick: () => setAdding(!adding) }, adding ? '取消' : '+ Agent')),
        adding && h('div', { style: { padding: 10, borderBottom: '1px solid #1f2937', display: 'grid', gap: 6 } },
          h('input', { style: input, placeholder: '成员名，如 kimi-c', value: newName, onChange: (e) => setNewName(e.target.value) }),
          h('input', { style: input, placeholder: '职责', value: newRole, onChange: (e) => setNewRole(e.target.value) }),
          h('input', { style: input, placeholder: '模型', value: newModel, onChange: (e) => setNewModel(e.target.value) }),
          h('button', { style: button, onClick: add }, '添加到团队')),
        h('div', { style: { display: 'flex', gap: 6, overflowX: 'auto', padding: '8px 10px', borderBottom: '1px solid #1f2937' } },
          members.map((m) => h('span', { key: m.name, title: `${m.role} · ${m.model}`, style: { whiteSpace: 'nowrap', border: '1px solid #334155', borderRadius: 999, padding: '3px 8px', color: m.status === 'online' ? '#86efac' : '#cbd5e1' } }, `${m.status === 'online' ? '🟢' : '⚪'} ${m.name}`))),
        h('div', { style: { flex: 1, overflowY: 'auto', padding: 10, display: 'flex', flexDirection: 'column', gap: 8 } },
          messages.length === 0 && h('div', { style: { color: '#64748b', textAlign: 'center', marginTop: 24 } }, '暂无消息。agents 的进展会显示在这里。'),
          messages.map((m) => h('div', { key: m.id, style: { alignSelf: m.member === 'user' ? 'flex-end' : 'flex-start', maxWidth: '92%', background: m.member === 'user' ? '#1d4ed8' : '#111827', border: '1px solid #1f2937', borderRadius: 10, padding: '7px 9px' } },
            h('div', { style: { fontSize: 11, color: m.member === 'user' ? '#bfdbfe' : '#94a3b8', marginBottom: 3 } }, `${m.member}${m.to ? ` → ${m.to}` : ''} · ${new Date(m.at).toLocaleTimeString()}`),
            h('div', { style: { whiteSpace: 'pre-wrap', wordBreak: 'break-word' } }, renderText(m.text)))),
          h('div', { ref: bottom })),
        error && h('div', { style: { padding: '0 10px 6px', color: '#fca5a5' } }, error),
        h('div', { style: { position: 'relative', padding: 10, borderTop: '1px solid #1f2937', display: 'flex', gap: 8 } },
          mentionMembers.length > 0 && h('div', { style: { position: 'absolute', left: 10, right: 10, bottom: '100%', maxHeight: 240, overflowY: 'auto', background: '#111827', border: '1px solid #334155', borderRadius: 10, boxShadow: '0 8px 24px rgba(0,0,0,.35)', zIndex: 10 } },
            mentionMembers.map((member, index) => h('button', {
              key: member.name,
              onMouseDown: (e) => { e.preventDefault(); ignoreClickRef.current = true; insertMention(member) },
              onClick: () => { if (ignoreClickRef.current) { ignoreClickRef.current = false; return }; insertMention(member) },
              style: { display: 'flex', width: '100%', textAlign: 'left', gap: 8, alignItems: 'center', padding: '8px 10px', border: 0, borderBottom: '1px solid #1f2937', background: index === Math.min(mentionIndex, mentionMembers.length - 1) ? '#1f2937' : 'transparent', color: '#e5e7eb', cursor: 'pointer' },
            }, h('span', { style: { color: '#7dd3fc', minWidth: 90 } }, `@${member.name}`), h('span', { style: { color: '#94a3b8', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' } }, member.role)))),
          h('input', {
            ref: inputRef,
            style: input,
            placeholder: '输入 @ 选择成员，或同步你的想法',
            value: text,
            onChange: (e) => { setText(e.target.value); updateMention(e.target.value, e.target.selectionStart) },
            onSelect: (e) => updateMention(e.target.value, e.target.selectionStart),
            onKeyDown: (e) => {
              if (e.isComposing || e.nativeEvent?.isComposing || e.keyCode === 229) return
              const safeIndex = Math.min(mentionIndex, mentionMembers.length - 1)
              if (mentionMembers.length && e.key === 'ArrowDown') { e.preventDefault(); setMentionIndex((mentionIndex + 1) % mentionMembers.length); return }
              if (mentionMembers.length && e.key === 'ArrowUp') { e.preventDefault(); setMentionIndex((mentionIndex - 1 + mentionMembers.length) % mentionMembers.length); return }
              if (mentionMembers.length && (e.key === 'Enter' || e.key === 'Tab')) { e.preventDefault(); insertMention(mentionMembers[safeIndex]); return }
              if (e.key === 'Escape') { setMention(null); return }
              if (e.key === 'Enter') send()
            },
          }),
          h('button', { style: { ...button, background: '#2563eb', borderColor: '#2563eb' }, onClick: send }, '发送')))
    }
    return {
      inject: ['slots', 'sidebarRightTabs', 'sidebarRight'],
      apply(ctx) {
        ctx.effect(() => ctx.sidebarRightTabs.register({
          id: '@local/dsh-team-chat',
          kind: 'team-chat',
          title: () => '科研团队',
          guide: [{ id: 'team-chat', order: 5, title: () => '科研团队', description: () => '成员对话与 @ 指令' }],
        }))
        ctx.effect(() => ctx.slots.register({ name: 'sidebar.right.pane.tab', key: '@local/dsh-team-chat' }, TeamChat))
        ctx.effect(() => {
          const timer = setTimeout(() => { try { ctx.sidebarRight.openTab('team-chat') } catch {} }, 1000)
          return () => clearTimeout(timer)
        })
      },
    }
  },
})
