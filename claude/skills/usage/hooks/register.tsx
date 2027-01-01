import type { Register } from 'claude-code'

const MINUTE = 60_000
const WINDOWS = [
  { kind: 'five_hour', label: 'Session' },
  { kind: 'seven_day', label: 'Week' },
]

const timeLeft = (milliseconds: number): string => {
  const minutes = Math.ceil(milliseconds / MINUTE)
  const hours = Math.floor(minutes / 60)
  const days = Math.floor(hours / 24)

  if (days > 0) return `${days}d ${hours % 24}h`
  if (hours > 0) return `${hours}h ${minutes % 60}m`
  return `${minutes}m`
}

export const register: Register = on => {
  on('session.start', ($, e, next) => {
    $.clock.every(MINUTE, () => $.ui.invalidate('ui.render'))
    return next(e)
  })

  on('session.measure', ($, e, next) => {
    $.ui.invalidate('ui.render')
    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const { rateLimits } = await $.session.usage()
    const now = await $.clock.now()
    const { Box, Text } = $.ui.resolve(e)
    // A terminal can only colour whole rows, and the other surfaces can draw a thin bar.
    const track =
      e.surface === 'terminal'
        ? ({ height: 1, backgroundColor: 'userMessageBackground' } as const)
        : ({ height: 0.3, backgroundColor: 'promptBorder' } as const)

    const columns = WINDOWS.flatMap(({ kind, label }) => {
      const limit = rateLimits.find(item => item.kind === kind)
      if (!limit) return []

      const left = limit.resetsAt === undefined ? undefined : Date.parse(limit.resetsAt) - now
      // The figures only change after a reply, so they are out of date once the limit has reset.
      const hasReset = left !== undefined && left <= 0
      const used = hasReset ? 0 : Math.floor(limit.percentUsed)
      const reset = left === undefined ? '' : ` · resets in ${timeLeft(left)}`

      return [
        <Box flexDirection="column" width="48%">
          <Text wrap="truncate-end">{hasReset ? `${label} has reset` : `${label} ${used}%${reset}`}</Text>
          <Box height={track.height} backgroundColor={track.backgroundColor}>
            <Box width={`${Math.min(used, 100)}%`} height={track.height} backgroundColor="claude" />
          </Box>
        </Box>,
      ]
    })

    if (e.props.hasSurvey || columns.length === 0) return next(e)

    return <Box justifyContent="space-between">{columns}</Box>
  })
}
