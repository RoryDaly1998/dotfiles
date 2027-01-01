import type { AgentInfo } from 'claude-code'

import type { Doing } from '../types'

export type Line = { branch: string; name: string; doing: string; time: string; tokens: string }

const RUNNING = ['pending', 'running', 'waiting']

// A line break would make a row taller in one column than in the others.
const onOneLine = (text: string): string => text.replace(/\s+/g, ' ').trim()

const timeSince = (milliseconds: number): string => {
  const seconds = Math.max(0, Math.floor(milliseconds / 1000))
  const minutes = Math.floor(seconds / 60)
  const hours = Math.floor(minutes / 60)

  if (hours > 0) return `${hours}h ${minutes % 60}m`
  if (minutes > 0) return `${minutes}m`
  return `${seconds}s`
}

/** Return what a tool call does, in plain words. */
export const describeCall = (call: Record<string, unknown>): string => {
  const text = (field: string): string => onOneLine(typeof call[field] === 'string' ? call[field] : '')
  const file = text('file_path').split(/[\\/]/).pop()

  switch (call.tool) {
    case 'Read':
      return `reading ${file}`
    case 'Edit':
    case 'Write':
      return `editing ${file}`
    case 'Bash':
    case 'PowerShell':
      return text('description') || 'running a command'
    case 'Glob':
    case 'Grep':
      return `searching for ${text('pattern')}`
    case 'Agent':
      return `starting an agent: ${text('description')}`
    case 'Skill':
      return `loading the skill ${text('skill')}`
    default:
      return `using ${text('tool').split('__').pop()}`
  }
}

/** Return the heading of the list. */
export const describeCount = (count: number): string => `${count} ${count === 1 ? 'agent' : 'agents'} running`

/** Return a line for each running agent, with each one under the agent that started it. */
export const listAgents = (agents: AgentInfo[], doing: Doing, now: number): Line[] => {
  const running = agents.filter(agent => RUNNING.includes(agent.status)).sort((a, b) => a.startTime - b.startTime)
  const ids = running.map(agent => agent.id)

  const linesFor = (agent: AgentInfo, branch: string, indent: string): Line[] => [
    {
      branch,
      name: onOneLine(agent.description || agent.type),
      doing: agent.status === 'waiting' ? 'waiting' : (doing[agent.id] ?? 'working'),
      time: timeSince(now - agent.startTime),
      tokens: `${agent.tokenCount < 1000 ? agent.tokenCount : `${Math.round(agent.tokenCount / 1000)}k`} tokens`,
    },
    ...running
      .filter(child => child.parentId === agent.id)
      .flatMap((child, index, { length }) =>
        index === length - 1
          ? linesFor(child, `${indent}└─ `, `${indent}   `)
          : linesFor(child, `${indent}├─ `, `${indent}│  `),
      ),
  ]

  return running
    .filter(agent => !agent.parentId || !ids.includes(agent.parentId))
    .flatMap(agent => linesFor(agent, '', ''))
}
