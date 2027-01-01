// ─── Start with Windows ───────────────────────────────────────────────────────
// Reminders can only ring while Covemind runs, so the installed app starts (hidden in the tray)
// when the user signs in. It is switched on once; after that only the user changes it.
import path from 'path'
import fs from 'fs'

const HIDDEN_ARG = '--hidden'

export const startedHidden = (argv = process.argv) => argv.includes(HIDDEN_ARG)
// A restart the user asked for must bring the window back.
export const argsForVisibleRestart = (argv = process.argv) => argv.slice(1).filter((a) => a !== HIDDEN_ARG)

export function createAutostart(app, platform = process.platform) {
  const available = app.isPackaged && platform === 'win32' // never register a development copy
  const marker = path.join(app.getPath('userData'), 'autostart.json')

  // Not `openAtLogin`: on Windows it ignores entries saved under a custom name. This one also
  // knows when the user switched Covemind off in Task Manager.
  const get = () => (available ? app.getLoginItemSettings({ args: [HIDDEN_ARG] }).executableWillLaunchAtLogin : null)

  const set = (on) => {
    if (!available) return null
    app.setLoginItemSettings({ openAtLogin: on === true, name: 'Covemind', args: [HIDDEN_ARG] })
    return get()
  }

  /** Switch it on the first time the installed app runs. Returns true only that once. */
  const enableOnce = () => {
    if (!available || fs.existsSync(marker)) return false
    try {
      // Marker first: if it can't be saved, we would override the user's choice at every start.
      fs.writeFileSync(marker, JSON.stringify({ enabledOnceAt: new Date().toISOString() }))
    } catch {
      return false
    }
    return set(true) === true
  }

  return { get, set, enableOnce }
}
