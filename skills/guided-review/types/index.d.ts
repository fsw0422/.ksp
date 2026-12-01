export type Status = 'done' | 'now' | 'open' | 'skipped' | 'change'
export type Item = { title: string; status: Status }
export type Review = { title: string; chunks: Item[]; steps: Item[] }

declare module 'claude-code' {
  interface PluginState {
    'review-band': { review: Shaped<Review | null> }
  }
}
