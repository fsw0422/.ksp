import { expect, test } from 'claude-code/testing'

const SURFACES = ['terminal', 'desktop', 'vscode', 'mobile'] as const

const band = (surface: (typeof SURFACES)[number], maxRows = 30) =>
  ({
    plugin: 'review-band',
    component: 'AbovePrompt',
    surface,
    props: { hasSurvey: false, isCollapsed: false, isWorking: false, maxRows, bodyColumns: 80, scroll: { offset: 0, bodyRows: maxRows }, view: {} },
  }) as never

const item = (title: string, status: string) => ({ title, status })
const call = (title: string, other = {}) =>
  ({
    tool: 'mcp__review-band__show',
    title,
    chunks: [item('1 First', 'done'), item('2 Second', 'now'), item('3 Third', 'open')],
    steps: [
      item('Explanation', 'done'),
      item('Suggestion 1 of 4', 'skipped'),
      item('Suggestion 2 of 4', 'change'),
      item('Suggestion 3 of 4', 'now'),
      item('Suggestion 4 of 4', 'open'),
    ],
    ...other,
  }) as never

const text = (words: string) => ({ type: 'Text', text: words }) as never

test('shows every chunk, and the steps of the current one, on every surface', async $ => {
  await $.tool.call(call('A change'))
  for (const surface of SURFACES) {
    const ui = await $.ui.mount(band(surface))
    for (const words of ['A change', '1 of 3 reviewed', '1 First', '2 Second', '3 Third', 'Explanation', 'Suggestion 4 of 4'])
      expect(await ui.find(text(words))).toBeDefined()
    await ui.unmount()
  }
})

test('draws the marks as text in a terminal, and as icons elsewhere', async $ => {
  await $.tool.call(call('A change'))
  for (const surface of SURFACES) {
    const ui = await $.ui.mount(band(surface))
    const icons = (await ui.findAll({ type: 'Svg' })).map(({ props }) => props?.alt)
    for (const mark of ['✔', '❯', '○', '⊘', '▲']) {
      if (surface === 'terminal') expect(await ui.find(text(mark))).toBeDefined()
      else expect(icons).toContain(mark)
    }
    await ui.unmount()
  }
})

test('keeps the current step on screen in a short terminal', async $ => {
  await $.tool.call(call('A change'))
  const ui = await $.ui.mount(band('terminal', 5))
  expect(await ui.find(text('Suggestion 3 of 4'))).toBeDefined()
  expect(await ui.findAll({ type: 'Text', text: /Suggestion|Explanation|First|Second|Third/ } as never)).toHaveLength(3)
  expect(await ui.find(text('1 First'))).toBeUndefined()
  await ui.unmount()
})

/** What a screen draws of its own, with no band. */
const nothingElse = (on: (event: 'ui.render', hook: () => never) => void) =>
  on('ui.render', () => ({ type: 'Text', props: {}, children: ['nothing'] }) as never)

const isShown = async ($: never) => {
  const ui = await ($ as { ui: { mount: (site: never) => Promise<never> } }).ui.mount(band('desktop'))
  const { find, unmount } = ui as { find: (query: never) => Promise<unknown>; unmount: () => Promise<void> }
  const found = await find(text('1 First'))
  await unmount()
  return found !== undefined
}

test('an empty title clears the band', async ($, on) => {
  nothingElse(on as never)
  await $.tool.call(call('A change'))
  await $.tool.call(call(''))
  expect(await isShown($ as never)).toBe(false)
})

test('the Hide button clears the band', async ($, on) => {
  nothingElse(on as never)
  await $.tool.call(call('A change'))
  const ui = await $.ui.mount(band('desktop'))
  await ui.press({ key: 'hide' })
  await ui.unmount()
  expect(await isShown($ as never)).toBe(false)
})

test('a /clear clears the band', async ($, on) => {
  nothingElse(on as never)
  on('session.end', () => ({ sessionId: 'a-session' }) as never)
  await $.tool.call(call('A change'))
  await $.session.end({ reason: 'clear' } as never)
  expect(await isShown($ as never)).toBe(false)
})

test('refuses a state it could not draw, and keeps the one it has', async $ => {
  await $.tool.call(call('A change'))
  for (const broken of [
    { steps: undefined },
    { chunks: '[]' },
    { steps: [item('A step', 'pending')] },
    { chunks: [item('', 'open')] },
    { chunks: [item('1 First', 'now'), item('2 Second', 'now')] },
    { title: undefined },
    { stage: 'toString' },
  ])
    expect((await $.tool.call(call('Broken', broken))).deny).toBeDefined()
  expect(await isShown($ as never)).toBe(true)
})

/** The titles the band draws, top to bottom. */
const rowsShown = async (ui: { findAll: (query: never) => Promise<{ text?: string }[]> }) =>
  (await ui.findAll({ type: 'Text', text: /First|Second|Third|Overview|Final review/ } as never)).map(({ text: words }) => words)

test('shows the final review as one row after the chunks, and the overview still first', async $ => {
  await $.tool.call(call('A change', { stage: 'final', chunks: [item('1 First', 'done'), item('2 Second', 'skipped')], steps: [] }))
  const ui = await $.ui.mount(band('terminal'))
  expect(await rowsShown(ui)).toEqual(['Overview', '1 First', '2 Second', 'Final review'])
  expect(await ui.find(text('2 of 2 reviewed'))).toBeDefined()
  await ui.unmount()
})

test('shows the overview as one row before the chunks, and the final review to come, neither counted as a chunk', async $ => {
  await $.tool.call(call('A change', { stage: 'overview', chunks: [item('1 First', 'open'), item('2 Second', 'open')], steps: [] }))
  const ui = await $.ui.mount(band('terminal'))
  expect(await rowsShown(ui)).toEqual(['Overview', '1 First', '2 Second', 'Final review'])
  expect(await ui.find(text('0 of 2 reviewed'))).toBeDefined()
  await ui.unmount()
})

test('keeps the overview first and the final review last while going through the chunks', async $ => {
  await $.tool.call(call('A change', { steps: [] }))
  const ui = await $.ui.mount(band('terminal'))
  expect(await rowsShown(ui)).toEqual(['Overview', '1 First', '2 Second', '3 Third', 'Final review'])
  await ui.unmount()
})

test('fits the bar of a review with very many chunks', async $ => {
  const chunks = Array.from({ length: 100 }, (_, index) => item(`Chunk ${index}`, index === 60 ? 'now' : 'open'))
  await $.tool.call(call('A change', { chunks }))
  const terminal = await $.ui.mount(band('terminal', 6))
  const parts = (await terminal.findAll({ type: 'Text' })).map(({ text: words }) => words).filter(words => /^[━─]+$/.test(words))
  expect(parts.join(' ').length).toBeLessThanOrEqual(80)
  expect(await terminal.find(text('Suggestion 3 of 4'))).toBeDefined()
  await terminal.unmount()
  const desktop = await $.ui.mount(band('desktop'))
  const pictures = (await desktop.findAll({ type: 'Svg' })).map(({ props }) => String(props.source))
  expect(pictures[0]).not.toMatch(/width="(-|0")/)
  await desktop.unmount()
})
