export type Status = 'done' | 'now' | 'open' | 'skipped' | 'change'
export type Item = { title: string; status: Status }
/** Where the review is: the overview before chunk 1, the chunks, or the final review after them. */
export type Stage = 'overview' | 'chunks' | 'final'
export type Review = { title: string; stage?: Stage; chunks: Item[]; steps: Item[] }

declare module 'claude-code' {
  interface PluginState {
    'review-band': { review: Shaped<Review | null> }
  }
}
