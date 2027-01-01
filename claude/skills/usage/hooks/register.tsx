import type { Register } from 'claude-code'

import { describeLimits } from './limits'

export const register: Register = on => {
  on('session.start', ($, e, next) => {
    $.clock.every(60_000, () => $.ui.invalidate('ui.render'))
    return next(e)
  })

  on('session.measure', ($, e, next) => {
    $.ui.invalidate('ui.render')
    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const { rateLimits } = await $.session.usage()
    const limits = describeLimits(rateLimits, await $.clock.now())

    if (e.props.hasSurvey || limits.length === 0) return next(e)

    const { Box, Text } = $.ui.resolve(e)
    // A terminal can only colour whole rows, and the other surfaces can draw a thin bar.
    const track =
      e.surface === 'terminal'
        ? ({ height: 1, backgroundColor: 'userMessageBackground' } as const)
        : ({ height: 0.3, backgroundColor: 'promptBorder' } as const)

    return (
      <Box justifyContent="space-between">
        {limits.map(({ text, bar }) => (
          <Box flexDirection="column" width="48%">
            <Text wrap="truncate-end">{text}</Text>
            <Box height={track.height} backgroundColor={track.backgroundColor}>
              <Box width={`${bar}%`} height={track.height} backgroundColor="claude" />
            </Box>
          </Box>
        ))}
      </Box>
    )
  })
}
