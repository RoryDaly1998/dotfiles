import assert from 'node:assert/strict'
import { describe, test } from 'node:test'

import { describeLimits } from '../../../../../../claude/skills/usage/hooks/limits.ts'

const NOW = Date.parse('2027-01-01T12:00:00Z')
const MINUTE = 60_000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

const limit = (kind, percentUsed, left) => ({
  kind,
  percentUsed,
  ...(left !== undefined && { resetsAt: new Date(NOW + left).toISOString() }),
})
const session = (percentUsed, left) => limit('five_hour', percentUsed, left)
const week = (percentUsed, left) => limit('seven_day', percentUsed, left)
const other = limit('spend_limit', 50)

describe('describeLimits', () => {
  const limitCases = [
    ['nothing without any limits', [], []],
    ['nothing for another kind of limit', [other], []],
    ['only the session when the week has no figures', [session(5)], [{ text: 'Session 5%', bar: 5 }]],
    ['only the week when the session has no figures', [week(5)], [{ text: 'Week 5%', bar: 5 }]],
    [
      'the session before the week, whatever their order',
      [other, week(69, 43 * HOUR), session(9, 221 * MINUTE)],
      [
        { text: 'Session 9% · resets in 3h 41m', bar: 9 },
        { text: 'Week 69% · resets in 1d 19h', bar: 69 },
      ],
    ],
    [
      'an empty bar only for the session when only it has reset',
      [session(90, -1), week(80, DAY)],
      [
        { text: 'Session has reset', bar: 0 },
        { text: 'Week 80% · resets in 1d 0h', bar: 80 },
      ],
    ],
    [
      'an empty bar only for the week when only it has reset',
      [session(90, HOUR), week(80, -1)],
      [
        { text: 'Session 90% · resets in 1h 0m', bar: 90 },
        { text: 'Week has reset', bar: 0 },
      ],
    ],
  ]

  for (const [name, limits, expected] of limitCases) {
    test(`returns ${name}`, () => {
      assert.deepEqual(describeLimits(limits, NOW), expected)
    })
  }

  test('does not change the limits it is given', () => {
    const limits = Object.freeze([Object.freeze(week(5)), Object.freeze(session(5))])
    assert.doesNotThrow(() => describeLimits(limits, NOW))
  })

  const percentCases = [
    [0, '0%', 0],
    [0.9, '0%', 0],
    [23.5, '23%', 23],
    [99.9, '99%', 99],
    [100, '100%', 100],
    [101, '101%', 100],
  ]

  for (const [percentUsed, percent, bar] of percentCases) {
    test(`returns ${percent} and a bar of ${bar} when ${percentUsed}% is used`, () => {
      assert.deepEqual(describeLimits([session(percentUsed)], NOW), [{ text: `Session ${percent}`, bar }])
    })
  }

  test('returns a full bar when more than 100% is used and there is a reset time', () => {
    assert.equal(describeLimits([session(101, HOUR)], NOW)[0].bar, 100)
  })

  const timeCases = [
    ['1 ms after the reset', -1, 'Session has reset'],
    ['at the reset', 0, 'Session has reset'],
    ['1 ms before the reset', 1, 'Session 5% · resets in 1m'],
    ['with a minute left', MINUTE, 'Session 5% · resets in 1m'],
    ['with just over a minute left', MINUTE + 1, 'Session 5% · resets in 2m'],
    ['with a minute less than an hour left', HOUR - MINUTE, 'Session 5% · resets in 59m'],
    ['with just under an hour left', HOUR - 1, 'Session 5% · resets in 1h 0m'],
    ['with an hour left', HOUR, 'Session 5% · resets in 1h 0m'],
    ['with a minute less than a day left', DAY - MINUTE, 'Session 5% · resets in 23h 59m'],
    ['with just under a day left', DAY - 1, 'Session 5% · resets in 1d 0h'],
    ['with a day left', DAY, 'Session 5% · resets in 1d 0h'],
    ['with a day and 59 minutes left', DAY + HOUR - MINUTE, 'Session 5% · resets in 1d 0h'],
    ['with a week left', 7 * DAY, 'Session 5% · resets in 7d 0h'],
  ]

  for (const [name, left, text] of timeCases) {
    test(`returns "${text}" ${name}`, () => {
      assert.equal(describeLimits([session(5, left)], NOW)[0].text, text)
    })
  }

  test('returns less time left when it is later', () => {
    assert.equal(describeLimits([session(5, HOUR)], NOW + MINUTE)[0].text, 'Session 5% · resets in 59m')
  })

  test('returns the time left for a reset time in another time zone', () => {
    const limits = [{ ...session(5), resetsAt: '2027-01-01T15:00:00+01:00' }]
    assert.equal(describeLimits(limits, NOW)[0].text, 'Session 5% · resets in 2h 0m')
  })
})
