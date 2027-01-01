import type { SessionRateLimit } from 'claude-code'

const WINDOWS = [
  { kind: 'five_hour', label: 'Session' },
  { kind: 'seven_day', label: 'Week' },
]

const timeLeft = (milliseconds: number): string => {
  const minutes = Math.ceil(milliseconds / 60_000)
  const hours = Math.floor(minutes / 60)
  const days = Math.floor(hours / 24)

  if (days > 0) return `${days}d ${hours % 24}h`
  if (hours > 0) return `${hours}h ${minutes % 60}m`
  return `${minutes}m`
}

/** Return the text and the length of the bar, in percent, for each limit that has figures. */
export const describeLimits = (rateLimits: SessionRateLimit[], now: number): { text: string; bar: number }[] =>
  WINDOWS.flatMap(({ kind, label }) => {
    const limit = rateLimits.find(item => item.kind === kind)
    if (!limit) return []

    const used = Math.floor(limit.percentUsed)
    const text = `${label} ${used}%`
    const bar = Math.min(used, 100)
    if (limit.resetsAt === undefined) return [{ text, bar }]

    const left = Date.parse(limit.resetsAt) - now
    // The figures only change after a reply, so they are out of date once the limit has reset.
    if (left <= 0) return [{ text: `${label} has reset`, bar: 0 }]

    return [{ text: `${text} · resets in ${timeLeft(left)}`, bar }]
  })
