export type Doing = Record<string, string>

declare module 'claude-code' {
  interface PluginState {
    agents: { doing: Doing; isMinimised: boolean }
  }
}
