import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import vm from 'node:vm'
import { fileURLToPath } from 'node:url'

// Logic-only harness: it renders the React element tree and drives event props.
// It does not start a browser, mount a DOM, run effects, poll the API, or use a GPU.
const here = path.dirname(fileURLToPath(import.meta.url))
const source = fs.readFileSync(path.join(here, 'client.js'), 'utf8')

function createHarness() {
  let definition
  let TeamChat
  let tree
  let dirty = false
  let hookCursor = 0
  const hooks = []
  const frames = []
  const postBodies = []
  let postHandler = async () => ({ ok: true, json: async () => ({}) })

  const inputDom = {
    value: '',
    selectionStart: 0,
    selectionEnd: 0,
    focusCalls: 0,
    selectionCalls: 0,
    focus() { this.focusCalls += 1 },
    setSelectionRange(start, end) {
      this.selectionStart = start
      this.selectionEnd = end
      this.selectionCalls += 1
    },
  }

  const React = {
    createElement(type, props, ...children) {
      return { type, props: { ...(props || {}), children: children.length === 1 ? children[0] : children } }
    },
    useState(initial) {
      const index = hookCursor++
      if (!hooks[index]) hooks[index] = { value: typeof initial === 'function' ? initial() : initial }
      const setValue = (next) => {
        const value = typeof next === 'function' ? next(hooks[index].value) : next
        if (!Object.is(value, hooks[index].value)) {
          hooks[index].value = value
          dirty = true
        }
      }
      hooks[index].set = setValue
      return [hooks[index].value, setValue]
    },
    useRef(initial) {
      const index = hookCursor++
      if (!hooks[index]) hooks[index] = { current: initial }
      return hooks[index]
    },
    useMemo(fn) {
      hookCursor++
      return fn()
    },
    useEffect() {
      hookCursor++
    },
  }

  const sandbox = {
    window: { __ModuleLoader__: { load(value) { definition = value } } },
    requestAnimationFrame(callback) { frames.push(callback); return frames.length },
    setTimeout() { return 1 },
    clearTimeout() {},
    setInterval() { return 1 },
    clearInterval() {},
    fetch: async (_url, options = {}) => {
      if (options.method === 'POST') {
        const body = JSON.parse(options.body)
        postBodies.push(body)
        return postHandler(body)
      }
      return { ok: true, json: async () => ({}) }
    },
  }
  vm.runInNewContext(source, sandbox, { filename: 'client.js' })
  const plugin = definition.factory(() => React)
  plugin.apply({
    effect(fn) { fn(); return () => {} },
    sidebarRightTabs: { register() { return () => {} } },
    sidebarRight: { openTab() {} },
    slots: { register(_slot, factory) { TeamChat = factory; return () => {} } },
  })

  function walk(node, visit) {
    if (!node || typeof node !== 'object') return
    if (Array.isArray(node)) {
      for (const child of node) walk(child, visit)
      return
    }
    visit(node)
    walk(node.props?.children, visit)
  }

  function find(predicate) {
    let found
    walk(tree, (node) => { if (!found && predicate(node)) found = node })
    return found
  }

  function textOf(node) {
    if (node == null || typeof node === 'boolean') return ''
    if (typeof node === 'string' || typeof node === 'number') return String(node)
    if (Array.isArray(node)) return Array.from(node, textOf).join('')
    return textOf(node?.props?.children)
  }

  function render() {
    hookCursor = 0
    tree = TeamChat()
    const input = find((node) => node.type === 'input' && String(node.props?.placeholder || '').includes('@'))
    if (input?.props?.ref) input.props.ref.current = inputDom
    if (input) inputDom.value = input.props.value
  }

  function flush() {
    let rounds = 0
    do {
      dirty = false
      render()
      const pending = frames.splice(0)
      for (const callback of pending) callback()
      rounds += 1
    } while (dirty && rounds < 10)
    if (dirty) throw new Error('render did not settle')
  }

  function input() {
    return find((node) => node.type === 'input' && String(node.props?.placeholder || '').includes('@'))
  }

  function candidates() {
    const popup = find((node) => node.props?.style?.position === 'absolute')
    if (!popup) return []
    return Array.from(popup.props.children || []).filter((node) => node?.type === 'button')
  }

  function type(value, cursor = value.length) {
    inputDom.value = value
    inputDom.selectionStart = cursor
    inputDom.selectionEnd = cursor
    input().props.onChange({ target: inputDom })
    flush()
  }

  function moveCursor(cursor) {
    inputDom.selectionStart = cursor
    inputDom.selectionEnd = cursor
    input().props.onSelect({ target: inputDom })
    flush()
  }

  function key(key, extra = {}) {
    let prevented = false
    input().props.onKeyDown({ key, preventDefault() { prevented = true }, ...extra })
    flush()
    return prevented
  }

  function choose(index) {
    let prevented = false
    candidates()[index].props.onMouseDown({ preventDefault() { prevented = true } })
    flush()
    return prevented
  }

  async function settle() {
    await new Promise((resolve) => setImmediate(resolve))
    flush()
  }

  render()
  const membersIndex = hooks.findIndex((entry) => Array.isArray(entry?.value) && entry.value[0]?.name === 'lead')
  assert.notEqual(membersIndex, -1, 'could not locate members state')
  const defaults = hooks[membersIndex].value

  return {
    defaults,
    inputDom,
    postBodies,
    type,
    moveCursor,
    key,
    choose,
    settle,
    text: () => inputDom.value,
    candidates: () => candidates().map((node) => textOf(node.props.children[0])),
    selected: () => candidates().findIndex((node) => node.props?.style?.background === '#1f2937'),
    candidateProps: (index) => candidates()[index].props,
    setMembers(members) { hooks[membersIndex].set(members); flush() },
    setPostHandler(handler) { postHandler = handler },
    async clickSend() {
      const button = find((node) => node.type === 'button' && textOf(node) === '发送')
      button.props.onClick()
      await settle()
    },
  }
}

const tests = []
function test(name, fn) { tests.push({ name, fn }) }

test('bare @ opens the default candidate list', () => {
  const h = createHarness()
  h.type('@')
  assert.deepEqual(h.candidates(), ['@lead', '@kimi-a', '@kimi-b', '@ds-a', '@ds-b', '@lead-a', '@lead-b'])
})

test('name filtering is case-insensitive substring matching', () => {
  const h = createHarness()
  h.type('@DS')
  assert.deepEqual(h.candidates(), ['@ds-a', '@ds-b'])
})

test('candidate list is capped at eight entries', () => {
  const h = createHarness()
  h.setMembers([...h.defaults, { name: 'extra-a' }, { name: 'extra-b' }, { name: 'extra-c' }])
  h.type('@')
  assert.equal(h.candidates().length, 8)
})

test('mouse selection inserts @name, prevents blur, focuses input, and restores caret', () => {
  const h = createHarness()
  h.type('请 @ds')
  assert.equal(h.choose(0), true)
  assert.equal(h.text(), '请 @ds-a ')
  assert.equal(h.inputDom.focusCalls, 1)
  assert.equal(h.inputDom.selectionStart, h.text().length)
  assert.equal(h.inputDom.selectionEnd, h.text().length)
  assert.equal(h.postBodies.length, 0)
})

test('ArrowDown/ArrowUp wrap and update the highlighted candidate', () => {
  const h = createHarness()
  h.type('@')
  assert.equal(h.selected(), 0)
  assert.equal(h.key('ArrowDown'), true)
  assert.equal(h.selected(), 1)
  h.key('ArrowUp')
  assert.equal(h.selected(), 0)
  h.key('ArrowUp')
  assert.equal(h.selected(), h.candidates().length - 1)
})

test('Enter and Tab insert the highlighted candidate without sending', () => {
  for (const key of ['Enter', 'Tab']) {
    const h = createHarness()
    h.type('@ds')
    h.key('ArrowDown')
    assert.equal(h.key(key), true)
    assert.equal(h.text(), '@ds-b ')
    assert.equal(h.postBodies.length, 0)
  }
})

test('Escape closes the candidate list without sending', () => {
  const h = createHarness()
  h.type('@ds')
  h.key('Escape')
  assert.deepEqual(h.candidates(), [])
  assert.equal(h.text(), '@ds')
  assert.equal(h.postBodies.length, 0)
})

test('onSelect re-evaluates the mention at the caret and closes outside a token', () => {
  const h = createHarness()
  h.type('@ds-a done')
  h.moveCursor(3)
  assert.deepEqual(h.candidates(), ['@ds-a', '@ds-b'])
  h.moveCursor(9)
  assert.deepEqual(h.candidates(), [])
})

test('Enter without candidates sends trimmed text and clears after success', async () => {
  const h = createHarness()
  h.type('  hello team  ')
  h.key('Enter')
  await h.settle()
  assert.deepEqual(h.postBodies, [{ member: 'user', text: 'hello team' }])
  assert.equal(h.text(), '')
})

test('send button posts the current message', async () => {
  const h = createHarness()
  h.type('@ds-a check')
  await h.clickSend()
  assert.deepEqual(h.postBodies, [{ member: 'user', text: '@ds-a check' }])
  assert.equal(h.text(), '')
})

test('empty or whitespace-only input is not sent', async () => {
  const h = createHarness()
  h.type('   ')
  h.key('Enter')
  await h.clickSend()
  assert.equal(h.postBodies.length, 0)
})

test('Enter with no matching candidate sends the literal text', async () => {
  const h = createHarness()
  h.type('@nobody')
  assert.deepEqual(h.candidates(), [])
  h.key('Enter')
  await h.settle()
  assert.deepEqual(h.postBodies, [{ member: 'user', text: '@nobody' }])
})

test('caret inside an existing mention replaces the whole token, not only its prefix', () => {
  const h = createHarness()
  h.type('@lead', 3)
  h.key('Enter')
  assert.equal(h.text(), '@lead ')
})

test('inserting before a spaced suffix keeps exactly one separating space', () => {
  const h = createHarness()
  h.type('hello @ds world', 9)
  h.key('Enter')
  assert.equal(h.text(), 'hello @ds-a world')
})

test('Enter during IME composition neither inserts nor sends', () => {
  const h = createHarness()
  h.type('@ds')
  h.key('Enter', { isComposing: true })
  assert.equal(h.text(), '@ds')
  assert.deepEqual(h.candidates(), ['@ds-a', '@ds-b'])
  assert.equal(h.postBodies.length, 0)
})

test('custom non-ASCII member names can be filtered and selected', () => {
  const h = createHarness()
  h.setMembers([...h.defaults, { name: '张三', role: '自定义', model: 'test', status: 'idle' }])
  h.type('@张')
  assert.deepEqual(h.candidates(), ['@张三'])
  h.key('Enter')
  assert.equal(h.text(), '@张三 ')
})

test('roster shrink clamps the highlighted index instead of crashing', () => {
  const h = createHarness()
  h.type('@')
  h.key('ArrowDown')
  h.setMembers([h.defaults[0]])
  h.key('Enter')
  assert.equal(h.text(), '@lead ')
})

test('candidate button exposes a click handler for keyboard and assistive activation', () => {
  const h = createHarness()
  h.type('@')
  assert.equal(typeof h.candidateProps(0).onClick, 'function')
})

test('a late send response does not erase a newer draft', async () => {
  const h = createHarness()
  let resolvePost
  h.setPostHandler(() => new Promise((resolve) => { resolvePost = resolve }))
  h.type('first')
  h.key('Enter')
  h.type('second')
  resolvePost({ ok: true, json: async () => ({}) })
  await h.settle()
  assert.equal(h.text(), 'second')
})

test('repeat Enter while a send is pending does not post duplicates', async () => {
  const h = createHarness()
  let resolvePost
  h.setPostHandler(() => new Promise((resolve) => { resolvePost = resolve }))
  h.type('first')
  h.key('Enter')
  h.key('Enter')
  assert.equal(h.postBodies.length, 1)
  resolvePost({ ok: true, json: async () => ({}) })
  await h.settle()
})

let passed = 0
let failed = 0
for (const { name, fn } of tests) {
  try {
    await fn()
    passed += 1
    console.log(`PASS ${name}`)
  } catch (error) {
    failed += 1
    console.log(`FAIL ${name}`)
    console.log(`  ${error.message}`)
  }
}
console.log(`\n${passed} passed, ${failed} failed, ${tests.length} total`)
if (failed) process.exitCode = 1
