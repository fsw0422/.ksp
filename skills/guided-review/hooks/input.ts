import type { Item, Review, Stage } from '../types'
import { MARKS, STAGES } from './rows'

const isItem = (value: unknown): value is Item => {
  const { title, status } = (value ?? {}) as Partial<Item>
  return typeof title === 'string' && title !== '' && typeof status === 'string' && status in MARKS
}

/** The state that a call sends, or what is wrong with it. A wrong one would draw nothing. */
export function parse(input: unknown): Review | string {
  const { title, stage = 'chunks', chunks, steps } = input as Partial<Review>
  if (typeof title !== 'string') return 'title must be a text.'
  if (typeof stage !== 'string' || !Object.hasOwn(STAGES, stage)) return `stage must be one of: ${Object.keys(STAGES).join(', ')}.`
  if (!Array.isArray(chunks) || !chunks.every(isItem)) return `chunks must be a list, each with a title and one of: ${Object.keys(MARKS).join(', ')}.`
  if (!Array.isArray(steps) || !steps.every(isItem)) return `steps must be a list, each with a title and one of: ${Object.keys(MARKS).join(', ')}.`
  if (chunks.filter(({ status }) => status === 'now').length > 1) return 'Only one chunk can be `now`.'
  return { title, stage: stage as Stage, chunks, steps }
}
