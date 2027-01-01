import assert from 'node:assert/strict'
import { describe, test } from 'node:test'

import { describeCall, describeCount, listAgents, withFinished } from '../../../../../../claude/skills/agents/hooks/agents.ts'

const NOW = Date.parse('2027-01-01T12:00:00Z')
const SECOND = 1000
const MINUTE = 60 * SECOND
const HOUR = 60 * MINUTE

const agent = (id, changes) => ({
  id,
  description: `Task ${id}`,
  type: 'Explore',
  status: 'running',
  startTime: NOW,
  tokenCount: 0,
  ...changes,
})
const branches = agents => listAgents(agents, {}, NOW).map(({ branch, name }) => branch + name)

describe('describeCall', () => {
  const cases = [
    ['the file name for Read', { tool: 'Read', file_path: '/home/me/project/load.py' }, 'reading load.py'],
    ['the file name of a Windows path', { tool: 'Read', file_path: 'C:\\project\\README.md' }, 'reading README.md'],
    ['the file name for Edit', { tool: 'Edit', file_path: '/project/load.py' }, 'editing load.py'],
    ['the file name for Write', { tool: 'Write', file_path: '/project/load.py' }, 'editing load.py'],
    ['the description for Bash', { tool: 'Bash', command: 'ls', description: 'List files' }, 'List files'],
    ['the description for PowerShell', { tool: 'PowerShell', command: 'ls', description: 'List files' }, 'List files'],
    ['a general phrase for Bash without a description', { tool: 'Bash', command: 'ls' }, 'running a command'],
    ['a general phrase for a blank description', { tool: 'Bash', command: 'ls', description: ' ' }, 'running a command'],
    ['the pattern for Glob', { tool: 'Glob', pattern: '**/*.py' }, 'searching for **/*.py'],
    ['the pattern for Grep', { tool: 'Grep', pattern: 'class JobStore|def main' }, 'searching for class JobStore|def main'],
    ['one line for a pattern with line breaks', { tool: 'Grep', pattern: 'a\r\n  b\nc' }, 'searching for a b c'],
    ['the description for Agent', { tool: 'Agent', description: 'Read the docs' }, 'starting an agent: Read the docs'],
    ['the name for Skill', { tool: 'Skill', skill: 'dataviz' }, 'loading the skill dataviz'],
    ['plain words for SubagentHandback', { tool: 'SubagentHandback' }, 'handing in its report'],
    ['the tool name for any other tool', { tool: 'WebSearch', query: 'news' }, 'using WebSearch'],
    ['only the last part of an MCP tool name', { tool: 'mcp__codegraph__codegraph_explore' }, 'using codegraph_explore'],
  ]

  for (const [name, call, expected] of cases) {
    test(`returns ${name}`, () => {
      assert.equal(describeCall(call), expected)
    })
  }
})

describe('describeCount', () => {
  for (const [count, expected] of [
    [1, '1 agent running'],
    [2, '2 agents running'],
    [11, '11 agents running'],
  ]) {
    test(`returns "${expected}"`, () => {
      assert.equal(describeCount(count), expected)
    })
  }
})

describe('listAgents', () => {
  test('returns nothing without any agents', () => {
    assert.deepEqual(listAgents([], {}, NOW), [])
  })

  test('returns the details of each agent on its own line', () => {
    const agents = [
      agent('c', { startTime: NOW - 3 * MINUTE, tokenCount: 41_200 }),
      agent('a', { startTime: NOW - 2 * MINUTE, tokenCount: 500, status: 'waiting' }),
      agent('b', { startTime: NOW - 5 * SECOND, tokenCount: 2000, parentId: 'a' }),
    ]
    assert.deepEqual(listAgents(agents, { b: 'editing load.py', c: 'reading load.py' }, NOW), [
      { branch: '', name: 'Task c', doing: 'reading load.py', time: '3m', tokens: '41k tokens' },
      { branch: '', name: 'Task a', doing: 'waiting', time: '2m', tokens: '500 tokens' },
      { branch: '└─ ', name: 'Task b', doing: 'editing load.py', time: '5s', tokens: '2k tokens' },
    ])
  })

  for (const [status, expected] of [
    ['pending', ['Task a']],
    ['running', ['Task a']],
    ['waiting', ['Task a']],
    ['idle', []],
    ['completed', []],
    ['failed', []],
    ['killed', []],
  ]) {
    test(`returns ${expected.length ? 'a line' : 'nothing'} for an agent that is ${status}`, () => {
      assert.deepEqual(branches([agent('a', { status })]), expected)
    })
  }

  test('returns a line for a running teammate', () => {
    assert.deepEqual(branches([agent('a', { teammateId: 'a@team', kind: 'in_process_teammate' })]), ['Task a'])
  })

  test('returns agents in the order they started', () => {
    const agents = [agent('a', { startTime: NOW - 1 }), agent('b'), agent('c', { startTime: NOW - 2 })]
    assert.deepEqual(branches(agents), ['Task c', 'Task a', 'Task b'])
  })

  test('does not change the agents it is given', () => {
    const agents = Object.freeze([agent('b'), agent('a', { startTime: NOW - 1 })].map(item => Object.freeze(item)))
    assert.doesNotThrow(() => listAgents(agents, {}, NOW))
  })

  const nameCases = [
    ['the type when there is no description', { description: '' }, 'Explore'],
    ['the type when the description is only spaces', { description: '  ' }, 'Explore'],
    ['one line for a description with line breaks', { description: 'Read\n  the docs\n' }, 'Read the docs'],
  ]

  for (const [name, changes, expected] of nameCases) {
    test(`returns ${name}`, () => {
      assert.equal(listAgents([agent('a', changes)], {}, NOW)[0].name, expected)
    })
  }

  const doingCases = [
    ['"working" before its first tool call', 'running', {}, 'working'],
    ['"working" for an agent that has not started', 'pending', {}, 'working'],
    ['"waiting" in place of its last tool call', 'waiting', { a: 'reading load.py' }, 'waiting'],
  ]

  for (const [name, status, doing, expected] of doingCases) {
    test(`returns ${name}`, () => {
      assert.equal(listAgents([agent('a', { status })], doing, NOW)[0].doing, expected)
    })
  }

  const timeCases = [
    ['before the start', -SECOND, '0s'],
    ['at the start', 0, '0s'],
    ['just under a second', SECOND - 1, '0s'],
    ['a second', SECOND, '1s'],
    ['just under a minute', MINUTE - 1, '59s'],
    ['a minute', MINUTE, '1m'],
    ['just under two minutes', 2 * MINUTE - 1, '1m'],
    ['just under an hour', HOUR - 1, '59m'],
    ['an hour', HOUR, '1h 0m'],
    ['just under two hours', 2 * HOUR - 1, '1h 59m'],
    ['a day', 24 * HOUR, '24h 0m'],
  ]

  for (const [name, elapsed, expected] of timeCases) {
    test(`returns "${expected}" ${name}`, () => {
      assert.equal(listAgents([agent('a', { startTime: NOW - elapsed })], {}, NOW)[0].time, expected)
    })
  }

  test('returns a longer time when it is later', () => {
    assert.equal(listAgents([agent('a')], {}, NOW + 2 * MINUTE)[0].time, '2m')
  })

  for (const [tokenCount, expected] of [
    [0, '0 tokens'],
    [999, '999 tokens'],
    [1000, '1k tokens'],
    [1499, '1k tokens'],
    [1500, '2k tokens'],
    [1_200_000, '1200k tokens'],
  ]) {
    test(`returns "${expected}" for ${tokenCount}`, () => {
      assert.equal(listAgents([agent('a', { tokenCount })], {}, NOW)[0].tokens, expected)
    })
  }

  const treeCases = [
    ['one nested agent', [agent('a'), agent('b', { parentId: 'a' })], ['Task a', '└─ Task b']],
    [
      'a nested agent under one that started after it',
      [agent('b', { parentId: 'a', startTime: NOW - 1 }), agent('a')],
      ['Task a', '└─ Task b'],
    ],
    [
      'nested agents in the order they started',
      [agent('a', { startTime: NOW - 2 }), agent('b', { parentId: 'a' }), agent('c', { parentId: 'a', startTime: NOW - 1 })],
      ['Task a', '├─ Task c', '└─ Task b'],
    ],
    [
      'several levels',
      [
        agent('a'),
        agent('b', { parentId: 'a' }),
        agent('c', { parentId: 'a' }),
        agent('d', { parentId: 'b' }),
        agent('e', { parentId: 'b' }),
        agent('f', { parentId: 'c' }),
        agent('g', { parentId: 'd' }),
        agent('h', { parentId: 'f' }),
        agent('i'),
      ],
      [
        'Task a',
        '├─ Task b',
        '│  ├─ Task d',
        '│  │  └─ Task g',
        '│  └─ Task e',
        '└─ Task c',
        '   └─ Task f',
        '      └─ Task h',
        'Task i',
      ],
    ],
    [
      'an agent at the top level when the one that started it is not known',
      [agent('b', { parentId: 'a' }), agent('c', { parentId: 'b' })],
      ['Task b', '└─ Task c'],
    ],
    [
      'a last branch when the agent after it has finished',
      [agent('a'), agent('b', { parentId: 'a' }), agent('c', { parentId: 'a', status: 'completed' })],
      ['Task a', '└─ Task b'],
    ],
  ]

  for (const [name, agents, expected] of treeCases) {
    test(`returns ${name}`, () => {
      assert.deepEqual(branches(agents), expected)
    })
  }

  const finished = { status: 'completed' }
  const finishedCases = [
    [
      'agents in the same place, with nothing joining them, when the top agent has finished',
      [agent('a', finished), agent('b', { parentId: 'a' }), agent('c', { parentId: 'a' }), agent('d', { parentId: 'b' })],
      [' ─ Task b', '   └─ Task d', ' ─ Task c'],
    ],
    [
      'the line past a finished agent to a later one',
      [agent('a'), agent('b', { parentId: 'a', ...finished }), agent('c', { parentId: 'a' }), agent('d', { parentId: 'b' })],
      ['Task a', '│   ─ Task d', '└─ Task c'],
    ],
    [
      'no line past a finished agent when nothing comes after it',
      [agent('a'), agent('b', { parentId: 'a' }), agent('c', { parentId: 'a', ...finished }), agent('d', { parentId: 'c' })],
      ['Task a', '└─ Task b', '    ─ Task d'],
    ],
    [
      'the same depth when several agents above have finished',
      [
        agent('a'),
        agent('b', { parentId: 'a', ...finished }),
        agent('c', { parentId: 'b', ...finished }),
        agent('d', { parentId: 'c' }),
      ],
      ['Task a', '       ─ Task d'],
    ],
    [
      'nothing when every agent has finished',
      [agent('a', finished), agent('b', { parentId: 'a', ...finished })],
      [],
    ],
  ]

  for (const [name, agents, expected] of finishedCases) {
    test(`returns ${name}`, () => {
      assert.deepEqual(branches(agents), expected)
    })
  }
})

describe('withFinished', () => {
  const cases = [
    ['the agents when none are known yet', [], [agent('a')], [agent('a')]],
    ['the newest details of a known agent', [agent('a')], [agent('a', { tokenCount: 5 })], [agent('a', { tokenCount: 5 })]],
    [
      'a known agent that was dropped as finished',
      [agent('a', { tokenCount: 5 }), agent('b')],
      [agent('b')],
      [agent('a', { tokenCount: 5, status: 'completed' }), agent('b')],
    ],
    ['a finished agent that runs again as running', [agent('a', { status: 'completed' })], [agent('a')], [agent('a')]],
    ['every known agent as finished when the list is empty', [agent('a')], [], [agent('a', { status: 'completed' })]],
  ]

  for (const [name, known, agents, expected] of cases) {
    test(`returns ${name}`, () => {
      assert.deepEqual(withFinished(known, agents), expected)
    })
  }
})
