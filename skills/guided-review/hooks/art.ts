import type { Item, Status } from '../types'

/** Plain colors for the drawings, readable on light and dark. */
const PAINT: Record<Status, string> = { done: '#3fb950', now: '#d97757', open: '#8b949e', skipped: '#8b949e', change: '#d29922' }

const WIDTH = 560

const animate = (attribute: string, values: string, seconds: number) =>
  `<animate attributeName="${attribute}" values="${values}" dur="${seconds}s" repeatCount="indefinite"/>`

/** One segment for each chunk. A light runs through the current one. */
export function track(chunks: Item[]): string {
  // Many chunks get thin parts and gaps, but never an empty part.
  const slot = WIDTH / Math.max(1, chunks.length)
  const gap = Math.min(6, slot / 4)
  const width = slot - gap
  const segments = chunks.map(({ status }, index) => {
    const x = index * slot
    const bar = (opacity: number, inner = '') =>
      `<rect x="${x}" y="3" width="${width}" height="8" rx="4" fill="${PAINT[status]}" fill-opacity="${opacity}">${inner}</rect>`
    if (status !== 'now') return bar(status === 'done' ? 1 : status === 'change' ? 0.9 : 0.3)

    const light =
      `<rect x="${x}" y="3" width="${width / 3}" height="8" rx="4" fill="url(#light)" clip-path="url(#now)">` +
      animate('x', `${x - width / 3};${x + width}`, 1.8) +
      '</rect>'
    const clip = `<clipPath id="now"><rect x="${x}" y="3" width="${width}" height="8" rx="4"/></clipPath>`
    return clip + bar(0.85, animate('fill-opacity', '0.55;1;0.55', 2.4)) + light
  })

  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="${WIDTH}" height="14" viewBox="0 0 ${WIDTH} 14">` +
    '<defs><linearGradient id="light"><stop offset="0" stop-color="#fff" stop-opacity="0"/>' +
    '<stop offset="0.5" stop-color="#fff" stop-opacity="0.85"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient></defs>' +
    segments.join('') +
    '</svg>'
  )
}

const line = (path: string, color: string, width = 2) =>
  `<path d="${path}" fill="none" stroke="${color}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round"/>`
const disc = (color: string, radius = 7) => `<circle cx="10" cy="10" r="${radius}" fill="${color}"/>`
const ring = (color: string) => `<circle cx="10" cy="10" r="6.25" fill="none" stroke="${color}" stroke-width="1.5" stroke-opacity="0.65"/>`

const SHAPES: Record<Status, string> = {
  done: disc(PAINT.done) + line('M6.8 10.3 L9.1 12.6 L13.3 7.9', '#fff'),
  // The halo grows and fades, so the current row is found at a glance.
  now:
    `<circle cx="10" cy="10" r="7" fill="none" stroke="${PAINT.now}" stroke-width="1.5">` +
    animate('r', '6.5;9.2', 1.6) +
    animate('stroke-opacity', '0.9;0', 1.6) +
    '</circle>' +
    disc(PAINT.now, 6.5) +
    '<path d="M8.5 7.4 L12.9 10 L8.5 12.6 Z" fill="#fff" stroke="#fff" stroke-width="1" stroke-linejoin="round"/>',
  open: ring(PAINT.open),
  skipped: ring(PAINT.skipped) + line('M7.4 10 H12.6', PAINT.skipped, 1.5),
  change: disc(PAINT.change) + line('M10 6.6 V10.6', '#fff') + '<circle cx="10" cy="13.4" r="1.15" fill="#fff"/>',
}

export const ICON_SIZE = 18

/** One row's icon. */
export function icon(status: Status): string {
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" width="${ICON_SIZE}" height="${ICON_SIZE}" viewBox="0 0 20 20">` +
    SHAPES[status] +
    '</svg>'
  )
}
