// ─── Covemind desktop shell ────────────────────────────────────────────────────
// Starts the Covemind backend as a private child process, shows the app window, lives in the
// system tray, and shuts the backend down when you quit.
import { app, BrowserWindow, dialog, globalShortcut, ipcMain, Tray, Menu, nativeImage, shell } from 'electron'
import path from 'path'
import fs from 'fs'
import net from 'net'
import crypto from 'crypto'
import { spawn, execFile } from 'child_process'
import { fileURLToPath } from 'url'
import { argsForVisibleRestart, createAutostart, startedHidden } from './autostart.js'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const isDev = process.env.NODE_ENV === 'development'
const API_PORT = 7799
const HOTKEY = process.env.JARVIS_HOTKEY || 'CommandOrControl+Shift+J'
// Per-launch secret shared only between this process, the backend it spawns and our own
// window (over IPC). Lets the app sign in without a PIN; web pages can never read it.
const LOCAL_TOKEN = crypto.randomBytes(32).toString('hex')

if (process.env.JARVIS_DISABLE_GPU === '1') app.disableHardwareAcceleration()
// Tests run each app copy in its own sandbox (Electron resolves %APPDATA% via the Windows API,
// so the APPDATA variable alone does not redirect it).
if (process.env.JARVIS_USER_DATA_DIR) app.setPath('userData', process.env.JARVIS_USER_DATA_DIR)

// ─── Compatibility mode ──────────────────────────────────────────────────────
// On some PCs (certain security software or drivers, and unsigned builds installed under
// AppData) Chromium's sandboxed GPU/renderer processes crash at start-up and Electron exits.
// When that happens we remember it and relaunch once without the sandbox. The window only
// ever loads our own local files and blocks navigation, which limits the impact.
const compatFile = () => path.join(app.getPath('userData'), 'compat.json')
function readCompat() {
  try {
    return JSON.parse(fs.readFileSync(compatFile(), 'utf8'))
  } catch {
    return {}
  }
}
const compat = readCompat()
if (compat.noSandbox || process.env.JARVIS_NO_SANDBOX === '1') app.commandLine.appendSwitch('no-sandbox')

let relaunching = false
function relaunchInCompatMode(details) {
  if (relaunching || compat.noSandbox) return
  relaunching = true
  try {
    fs.mkdirSync(app.getPath('userData'), { recursive: true })
    fs.writeFileSync(compatFile(), JSON.stringify({ noSandbox: true, reason: details, at: new Date().toISOString() }, null, 2))
  } catch {
    /* still relaunch */
  }
  isQuitting = true
  stopBackend()
  app.relaunch()
  app.exit(0)
}
const FATAL_REASONS = new Set(['crashed', 'launch-failed', 'abnormal-exit'])
app.on('child-process-gone', (_event, details) => {
  if (details.type === 'GPU' && FATAL_REASONS.has(details.reason)) relaunchInCompatMode({ process: 'GPU', reason: details.reason })
})
app.on('render-process-gone', (_event, _contents, details) => {
  if (FATAL_REASONS.has(details.reason)) relaunchInCompatMode({ process: 'renderer', reason: details.reason })
})

let mainWindow = null
let tray = null
let backend = null
let isQuitting = false
let shownTrayHint = false

// ─── Single instance ─────────────────────────────────────────────────────────
if (!app.requestSingleInstanceLock()) {
  app.quit()
} else {
  // Windows starting us a second time (--hidden) is no wish to see the window
  app.on('second-instance', (_event, argv) => {
    if (!startedHidden(argv)) showWindow()
  })
}

const iconPath = () => path.join(__dirname, '..', 'assets', 'icon.png')
const logsDir = () => path.join(app.getPath('userData'), 'logs')

// ─── Backend process ─────────────────────────────────────────────────────────
function backendCommand() {
  if (app.isPackaged) {
    const exe = path.join(process.resourcesPath, 'backend', 'covemind-backend.exe')
    return { cmd: exe, args: [], cwd: path.dirname(exe) }
  }
  const root = path.resolve(__dirname, '..', '..')
  // JARVIS_BACKEND_PYTHON: CI and E2E tests point this at their own environment (e.g. uv's .venv).
  const py = process.env.JARVIS_BACKEND_PYTHON ||
    (process.platform === 'win32' ? path.join(root, 'venv', 'Scripts', 'python.exe') : path.join(root, 'venv', 'bin', 'python'))
  return {
    cmd: fs.existsSync(py) ? py : 'python',
    args: ['-m', 'uvicorn', 'api.server:app', '--host', '127.0.0.1', '--port', String(API_PORT)],
    cwd: root,
  }
}

function portInUse(port) {
  return new Promise((resolve) => {
    const socket = net.connect(port, '127.0.0.1')
    socket.once('connect', () => {
      socket.destroy()
      resolve(true)
    })
    socket.once('error', () => resolve(false))
  })
}

async function startBackend() {
  if (await portInUse(API_PORT)) {
    // Development: a backend started by hand (Start_Jarvis.bat) is fine, it needs a PIN to sign in.
    // Installed app: never talk to a process we did not start; it could be anything listening there.
    return app.isPackaged ? 'blocked' : 'external'
  }
  const { cmd, args, cwd } = backendCommand()
  fs.mkdirSync(logsDir(), { recursive: true })
  const log = fs.createWriteStream(path.join(logsDir(), 'backend.log'), { flags: 'a' })
  log.write(`\n=== ${new Date().toISOString()} starting backend ===\n`)
  backend = spawn(cmd, args, {
    cwd,
    env: {
      ...process.env,
      JARVIS_LOCAL_TOKEN: LOCAL_TOKEN,
      JARVIS_PARENT_PID: String(process.pid), // backend exits if the app disappears without stopping it
      PYTHONUNBUFFERED: '1',
      PYTHONIOENCODING: 'utf-8',
    },
    windowsHide: true,
  })
  backend.stdout.pipe(log)
  backend.stderr.pipe(log)
  backend.on('error', (err) => log.write(`backend failed to start: ${err.message}\n`))
  const child = backend
  backend.on('exit', (code) => {
    log.write(`backend exited with code ${code}\n`)
    if (backend === child) backend = null
    // Crashed on its own (not stopped by us): bring it back, backing off if it keeps failing.
    if (!isQuitting && !child.stoppedByUs) scheduleBackendRestart()
  })
  return 'spawned'
}

let restartAttempts = 0
let restartTimer = null
function scheduleBackendRestart() {
  if (restartTimer || restartAttempts >= 5) return // after 5 quick failures, leave it to "Restart Covemind"
  const delay = Math.min(30000, 1000 * 2 ** restartAttempts)
  restartAttempts += 1
  restartTimer = setTimeout(async () => {
    restartTimer = null
    if (!isQuitting && !backend) await startBackend()
  }, delay)
  // A backend that stays up for a minute counts as healthy again.
  setTimeout(() => {
    if (backend) restartAttempts = 0
  }, delay + 60000)
}

function stopBackend() {
  if (!backend) return
  const pid = backend.pid
  backend.stoppedByUs = true
  backend = null
  // Stop only our own backend process tree.
  if (process.platform === 'win32') execFile('taskkill', ['/PID', String(pid), '/T', '/F'], () => {})
  else process.kill(pid, 'SIGTERM')
}

// ─── Window ──────────────────────────────────────────────────────────────────
function isOwnPage(url) {
  return url.startsWith('file://') || (isDev && url.startsWith('http://localhost:3000'))
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    minWidth: 900,
    minHeight: 620,
    frame: false,
    transparent: true,
    show: false,
    icon: iconPath(),
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  })
  mainWindow.once('ready-to-show', () => {
    if (!startedHidden()) mainWindow.show()
  })

  if (isDev) mainWindow.loadURL('http://localhost:3000')
  else mainWindow.loadFile(path.join(__dirname, '..', 'dist', 'index.html'))

  // Links open in the user's browser, never inside the app window.
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https:\/\//.test(url)) shell.openExternal(url)
    return { action: 'deny' }
  })
  mainWindow.webContents.on('will-navigate', (event, url) => {
    if (!isOwnPage(url)) event.preventDefault()
  })

  // Closing hides to the tray; "Quit Covemind" in the tray menu really exits.
  mainWindow.on('close', (event) => {
    if (isQuitting) return
    event.preventDefault()
    mainWindow.hide()
    if (!shownTrayHint && tray && process.platform === 'win32') {
      shownTrayHint = true
      tray.displayBalloon({
        iconType: 'info',
        title: 'Covemind is still running',
        content: `Open it again from the tray icon or with ${HOTKEY.replace('CommandOrControl', 'Ctrl')}.`,
      })
    }
  })
}

function showWindow() {
  if (!mainWindow) return
  if (mainWindow.isMinimized()) mainWindow.restore()
  mainWindow.show()
  mainWindow.focus()
}

function toggleWindow() {
  if (!mainWindow) return
  if (mainWindow.isVisible() && mainWindow.isFocused()) mainWindow.hide()
  else showWindow()
}

function quitApp() {
  isQuitting = true
  app.quit()
}

// Full restart (window + backend). Closing the window only hides it to the tray, so people need
// a real way to restart when something gets stuck.
function restartApp() {
  isQuitting = true
  app.relaunch({ args: argsForVisibleRestart() })
  app.quit()
}

function createTray() {
  tray = new Tray(nativeImage.createFromPath(iconPath()).resize({ width: 16, height: 16 }))
  tray.setToolTip('Covemind')
  tray.setContextMenu(
    Menu.buildFromTemplate([
      { label: 'Open Covemind', click: showWindow },
      { label: `Show / hide  (${HOTKEY.replace('CommandOrControl', 'Ctrl')})`, click: toggleWindow },
      { type: 'separator' },
      { label: 'Open logs folder', click: () => shell.openPath(logsDir()) },
      { label: 'Restart Covemind', click: restartApp },
      { label: 'Quit Covemind', click: quitApp },
    ])
  )
  tray.on('click', toggleWindow)
}

function registerHotkey() {
  try {
    if (!globalShortcut.register(HOTKEY, toggleWindow)) console.warn(`Hotkey ${HOTKEY} is taken by another app.`)
  } catch (err) {
    console.warn(`Could not register hotkey ${HOTKEY}:`, err)
  }
}

async function setupAutoUpdate() {
  if (!app.isPackaged) return
  try {
    const { default: updater } = await import('electron-updater')
    updater.autoUpdater.checkForUpdatesAndNotify()
  } catch (err) {
    console.warn('Auto-update unavailable:', err.message)
  }
}

// ─── IPC (only for our own window) ───────────────────────────────────────────
function fromOwnWindow(event) {
  return mainWindow && event.sender === mainWindow.webContents && isOwnPage(event.senderFrame.url)
}

ipcMain.handle('jarvis:get-local-token', (event) => (fromOwnWindow(event) ? LOCAL_TOKEN : null))
ipcMain.handle('jarvis:open-external', (event, url) => {
  if (fromOwnWindow(event) && typeof url === 'string' && /^https:\/\//.test(url)) shell.openExternal(url)
})
ipcMain.handle('jarvis:restart-app', (event) => {
  if (fromOwnWindow(event)) restartApp()
})
ipcMain.handle('jarvis:get-autostart', (event) => (fromOwnWindow(event) ? createAutostart(app).get() : null))
ipcMain.handle('jarvis:set-autostart', (event, on) => (fromOwnWindow(event) ? createAutostart(app).set(on) : null))
ipcMain.handle('jarvis:open-logs', (event) => {
  if (fromOwnWindow(event)) shell.openPath(logsDir())
})
ipcMain.on('window-minimize', () => mainWindow?.minimize())
ipcMain.on('window-maximize', () => {
  if (!mainWindow) return
  if (mainWindow.isMaximized()) mainWindow.restore()
  else mainWindow.maximize()
})
ipcMain.on('window-close', () => mainWindow?.close())
ipcMain.on('app-quit', (event) => {
  if (fromOwnWindow(event)) quitApp()
})

// ─── Lifecycle ───────────────────────────────────────────────────────────────
app.whenReady().then(async () => {
  let mode = await startBackend()
  while (mode === 'blocked') {
    const { response } = await dialog.showMessageBox({
      type: 'warning',
      title: 'Covemind can’t start',
      message: `Another program is already using port ${API_PORT}, which Covemind needs.`,
      detail: 'This is usually an older copy of Covemind that did not close properly. Close it in Task Manager (or restart your PC), then choose Try again.',
      buttons: ['Try again', 'Quit'],
      defaultId: 0,
      cancelId: 1,
    })
    if (response === 1) {
      app.quit()
      return
    }
    mode = await startBackend()
  }
  createWindow()
  createTray()
  if (createAutostart(app).enableOnce()) {
    tray.displayBalloon({
      iconType: 'info',
      title: 'Covemind now starts with Windows',
      content: 'So your reminders still ring after a restart. You can turn this off in Settings.',
    })
  }
  registerHotkey()
  setupAutoUpdate()
})

app.on('before-quit', () => {
  isQuitting = true
  stopBackend()
})
app.on('window-all-closed', () => {
  /* keep running in the tray */
})
app.on('will-quit', () => globalShortcut.unregisterAll())
