import type { Item, Review, Stage, Status } from '../types'

/** The marks of a terminal, which can't draw the icons. */
export const MARKS: Record<Status, string> = { done: '✔', now: '❯', open: '○', skipped: '⊘', change: '▲' }

/** Colors of the theme, so the rows follow light and dark. */
export const COLORS = { done: 'success', now: 'claude', open: 'inactive', skipped: 'inactive', change: 'warning' } as const

export type Row = { item: Item; indent: number }

export const isSettled = ({ status }: Item) => status !== 'open' && status !== 'now'

/** The row of each stage that isn't a chunk, with its steps under it. It isn't counted as a chunk. */
export const STAGES: Record<Stage, string | null> = { overview: 'Overview', chunks: null, final: 'Final review' }

const top = (item: Item): Row => ({ item, indent: 0 })
const under = (item: Item): Row => ({ item, indent: 3 })

/**
 * Every row of the band: one for each chunk, with the steps under the current one. The overview
 * comes first and the final review last, each as one row with its steps under it, such as the
 * final review's small notes.
 */
export function rowsOf({ stage = 'chunks', chunks, steps }: Review): Row[] {
  const name = STAGES[stage]
  if (stage === 'overview') return [top({ title: name!, status: 'now' }), ...steps.map(under), ...chunks.map(top)]
  if (stage === 'final') return [...chunks.map(top), top({ title: name!, status: 'now' }), ...steps.map(under)]
  const current = chunks.findIndex(({ status }) => status === 'now')
  const below = current < 0 ? chunks.length : current + 1
  return [...chunks.slice(0, below).map(top), ...steps.map(under), ...chunks.slice(below).map(top)]
}

/** The rows that fit a short screen: those around the current one. */
export function fitting(rows: Row[], room: number): Row[] {
  if (rows.length <= room) return rows
  const current = rows.map(({ item }) => item.status).lastIndexOf('now')
  const start = Math.min(Math.max(0, current - Math.floor(room / 2)), rows.length - room)
  return rows.slice(start, start + room)
}

/** How many cells one chunk's part of the bar gets. None when they don't all fit side by side. */
export const cellsFor = (count: number, columns: number) => (count === 0 ? 0 : Math.max(0, Math.floor((columns + 1) / count) - 1))
