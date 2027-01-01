import { atom, read, update } from 'claude-code'
import type { AgentInfo, EngineInterface, Register } from 'claude-code'

import { describeCall, describeCount, listAgents, withFinished } from './agents'

const doing = atom({ plugin: 'agents', key: 'doing' } as const, {})
const isMinimised = atom({ plugin: 'agents', key: 'isMinimised' } as const, false)

let known: AgentInfo[] = []

const getAgents = async ($: EngineInterface): Promise<AgentInfo[]> => {
  const agents = await $.agent.list()
  known = withFinished(known, agents)
  return known
}

export const register: Register = on => {
  let wasRunning = false

  on('session.start', ($, e, next) => {
    // Redraws the times while agents run, and once more when the last one finishes.
    $.clock.every(2000, async () => {
      const isRunning = listAgents(await getAgents($), {}, 0).length > 0
      if (isRunning || wasRunning) $.ui.invalidate('ui.render')
      wasRunning = isRunning
    })
    return next(e)
  })

  on('tool.call', async ($, e, next) => {
    const id = e.agentId
    if (id !== undefined) await update($, doing, all => ({ ...all, [id]: describeCall(e) }))

    return next(e)
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const agents = listAgents(await getAgents($), await read($, doing), await $.clock.now())
    const isSmall = await read($, isMinimised)

    if (e.props.hasSurvey || agents.length === 0) return next(e)

    const { Box, Button, Text } = $.ui.resolve(e)

    return (
      <Box flexDirection="column" gap={0.25} marginTop="sm" marginBottom={0.5} paddingX={1} borderStyle="round" borderColor="#80808099">
        <Box justifyContent="space-between" flexWrap="nowrap">
          <Text>{describeCount(agents.length)}</Text>
          <Button
            key="minimise"
            label={isSmall ? '+' : '−'}
            plain
            dimColor
            onPress={() => update($, isMinimised, value => !value)}
          />
        </Box>
        {isSmall ? null : (
          <Box gap={2} flexWrap="nowrap">
            <Box flexDirection="column" width="36%" flexShrink={0}>
              {agents.map(({ branch, name }) => (
                <Text wrap="truncate-end">
                  <Text mono>{branch}</Text>
                  {name}
                </Text>
              ))}
            </Box>
            <Box flexDirection="column" flexGrow={1} minWidth={0}>
              {agents.map(agent => (
                <Text wrap="truncate-end">{agent.doing}</Text>
              ))}
            </Box>
            <Box flexDirection="column" flexShrink={0}>
              {agents.map(({ time }) => (
                <Text>{time}</Text>
              ))}
            </Box>
            <Box flexDirection="column" flexShrink={0}>
              {agents.map(({ tokens }) => (
                <Text>{tokens}</Text>
              ))}
            </Box>
          </Box>
        )}
      </Box>
    )
  })
}
