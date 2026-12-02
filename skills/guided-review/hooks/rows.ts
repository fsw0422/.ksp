import type { Item, Status } from '../types'

/** The marks of a terminal, which can't draw the icons. */
export const MARKS: Record<Status, string> = { done: '✔', now: '❯', open: '○', skipped: '⊘', change: '▲' }

/** Colors of the theme, so the rows follow light and dark. */
export const COLORS = { done: 'success', now: 'claude', open: 'inactive', skipped: 'inactive', change: 'warning' } as const

export type Row = { item: Item; indent: number }

export const isSettled = ({ status }: Item) => status !== 'open' && status !== 'now'

/**
 * Every row of the band: the chunks, with the steps under the current one. With no current chunk,
 * the steps go before the first open chunk, such as the overview before chunk 1, or else last,
 * such as the final review.
 */
export function rowsOf(chunks: Item[], steps: Item[]): Row[] {
  const current = chunks.findIndex(({ status }) => status === 'now')
  const open = chunks.findIndex(({ status }) => status === 'open')
  const below = current >= 0 ? current + 1 : open >= 0 ? open : chunks.length
  const indent = current < 0 ? 0 : 3
  return [
    ...chunks.slice(0, below).map(item => ({ item, indent: 0 })),
    ...steps.map(item => ({ item, indent })),
    ...chunks.slice(below).map(item => ({ item, indent: 0 })),
  ]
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
