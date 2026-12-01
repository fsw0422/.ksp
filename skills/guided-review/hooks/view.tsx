import type { ElementTable } from 'claude-code'

import type { Item, Review } from '../types'
import { ICON_SIZE, icon, track } from './art'
import { COLORS, MARKS, cellsFor, fitting, isSettled, rowsOf, type Row } from './rows'

/** A terminal has no `Svg`, so it gets text in place of the bar and the icons. */
export type Elements = Pick<ElementTable<'desktop'>, 'Box' | 'Text' | 'Button'> & { Svg?: ElementTable<'desktop'>['Svg'] }
export type Screen = { maxRows: number; bodyColumns: number }

const HEADER = 2
const BORDER = 2
const BAR_COLUMNS = 76

const figureOf = ({ chunks }: Review) => `${chunks.filter(isSettled).length} of ${chunks.length} reviewed`

function bar({ Box, Text, Svg }: Elements, review: Review, columns: number) {
  if (Svg) return <Svg source={track(review.chunks)} alt={figureOf(review)} height={14} isInteractive />
  const cells = cellsFor(review.chunks.length, columns)
  if (cells === 0) return <Text dimColor>{'─'.repeat(Math.max(1, columns))}</Text>
  return (
    <Box gap={1}>
      {review.chunks.map(({ status }: Item) => (
        <Text color={COLORS[status]} dimColor={status === 'open'}>
          {(status === 'open' ? '─' : '━').repeat(cells)}
        </Text>
      ))}
    </Box>
  )
}

function mark({ Text, Svg }: Elements, { status }: Item) {
  if (!Svg) return <Text color={COLORS[status]}>{MARKS[status]}</Text>
  // Only the current row's icon moves, so only that one needs a frame of its own.
  return <Svg source={icon(status)} alt={MARKS[status]} width={ICON_SIZE} height={ICON_SIZE} isInteractive={status === 'now'} />
}

function row(elements: Elements, { item, indent }: Row) {
  const { Box, Text, Svg } = elements
  return (
    <Box gap={1} alignItems={Svg ? 'center' : 'flex-start'} paddingLeft={indent}>
      {mark(elements, item)}
      <Text color={COLORS[item.status]} bold={item.status === 'now'} dimColor={item.status === 'open'} wrap={Svg ? 'wrap' : 'truncate-end'}>
        {item.title}
      </Text>
    </Box>
  )
}

function header({ Box, Text, Button }: Elements, review: Review, hide: () => unknown) {
  return (
    <Box justifyContent="space-between" gap={2}>
      <Text bold color="claude" wrap="truncate-end">
        {review.title}
      </Text>
      <Box flexShrink={0} gap={2}>
        <Text color="success">{figureOf(review)}</Text>
        <Button key="hide" label="Hide" plain role="dismiss" onPress={hide} />
      </Box>
    </Box>
  )
}

export function band(elements: Elements, review: Review, { maxRows, bodyColumns }: Screen, hide: () => unknown) {
  const { Box, Svg } = elements
  const all = rowsOf(review.chunks, review.steps)
  // A short terminal gets no border, and only the rows around the current one.
  const isShort = !Svg && all.length + HEADER + BORDER > maxRows
  const rows = isShort ? fitting(all, Math.max(1, maxRows - HEADER)) : all
  const border = isShort ? {} : { borderStyle: 'round', borderColor: 'claude' as const }

  return (
    <Box flexDirection="column" paddingX={1} {...border}>
      {header(elements, review, hide)}
      {bar(elements, review, Math.min(BAR_COLUMNS, bodyColumns - BORDER - 2))}
      {rows.map(one => row(elements, one))}
    </Box>
  )
}
