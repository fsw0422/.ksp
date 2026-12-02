import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import { parse } from './input'
import { MARKS, STAGES } from './rows'
import { band } from './view'

const review = atom({ plugin: 'review-band', key: 'review' } as const, null, { shape: 'review-1' })

const items = (description: string) => ({
  type: 'array',
  description,
  items: {
    type: 'object',
    properties: {
      title: { type: 'string', description: 'A few words, as the user would name it.' },
      status: { type: 'string', enum: Object.keys(MARKS) },
    },
    required: ['title', 'status'],
  },
})

const tool = {
  name: 'show',
  description:
    'Shows where a guided review stands, in a band above the message box that stays while the user scrolls. Send the whole state each time it changes.',
  inputSchema: {
    type: 'object',
    properties: {
      title: { type: 'string', description: 'What is under review. Empty ends the review and clears the band.' },
      stage: {
        type: 'string',
        enum: Object.keys(STAGES),
        description: 'overview before chunk 1, chunks while going through them (the default), final for the final review. The overview and the final review each draw as one row, not counted as a chunk.',
      },
      chunks: items('Every chunk of the review, in order.'),
      steps: items("The current chunk's steps: the explanation, then each suggestion. None in the overview or the final review."),
    },
    required: ['title', 'chunks', 'steps'],
  },
  // Only a guided review needs it, so no other session carries its schema.
  isDeferred: true,
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.tool.register(tool)
    return next(e)
  })

  // Answered here, before the permission check: the tool only draws, so it has nothing to ask about.
  on('tool.call', { tool: 'mcp__review-band__show' }, async ($, e) => {
    const sent = parse(e)
    if (typeof sent === 'string') return { deny: sent }
    await update($, review, () => (sent.title ? sent : null))
    return { result: sent.title ? 'The band is up to date.' : 'The band is cleared.' }
  })

  on('session.end', async ($, e, next) => {
    if (e.reason === 'clear') await update($, review, () => null)
    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const state = await read($, review)
    if (e.props.hasSurvey || state === null) return next(e)

    const { Box, Text, Button } = $.ui.resolve(e)
    const Svg = e.surface === 'terminal' ? undefined : $.ui.resolve(e).Svg
    return band({ Box, Text, Button, Svg }, state, e.props, () => update($, review, () => null))
  })
}
