// Covemind desktop end-to-end tests.
//
// Each test starts a fresh, sandboxed copy of the real app (Electron window + Python backend)
// with its own data folders and a scripted mock "local AI" (mock_llm.py), so tests are
// deterministic, need no API key or internet, and never touch the developer's own data.
import { test, expect, _electron as electron } from '@playwright/test'
import { spawn } from 'child_process'
import fs from 'fs'
import net from 'net'
import os from 'os'
import path from 'path'
import { fileURLToPath } from 'url'

const here = path.dirname(fileURLToPath(import.meta.url))
const desktopDir = path.resolve(here, '..')
const repoRoot = path.resolve(desktopDir, '..')

function backendPython() {
  if (process.env.JARVIS_BACKEND_PYTHON) return process.env.JARVIS_BACKEND_PYTHON
  for (const dir of ['venv', '.venv']) {
    const candidate = path.join(repoRoot, dir, 'Scripts', 'python.exe')
    if (fs.existsSync(candidate)) return candidate
  }
  return 'python'
}

function freePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer()
    srv.once('error', reject)
    srv.listen(0, '127.0.0.1', () => {
      const { port } = srv.address()
      srv.close(() => resolve(port))
    })
  })
}

function portOpen(port) {
  return new Promise((resolve) => {
    const socket = net.connect(port, '127.0.0.1')
    socket.once('connect', () => {
      socket.destroy()
      resolve(true)
    })
    socket.once('error', () => resolve(false))
  })
}

async function waitFor(check, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    if (await check()) return
    await new Promise((r) => setTimeout(r, 250))
  }
  throw new Error(`Timed out waiting for ${label}`)
}

let electronApp
let page
let mock
let sandbox

test.beforeEach(async () => {
  // The previous test's backend must be gone before a new one can take port 7799.
  await waitFor(async () => !(await portOpen(7799)), 30_000, 'port 7799 to be free')

  sandbox = fs.mkdtempSync(path.join(os.tmpdir(), 'covemind-e2e-'))
  const mockPort = await freePort()
  mock = spawn(backendPython(), [path.join(here, 'mock_llm.py'), String(mockPort)], { stdio: 'ignore' })
  await waitFor(() => portOpen(mockPort), 15_000, 'mock AI to start')

  const env = {
    ...process.env,
    NODE_ENV: 'test',
    // Sandboxed per-user folders: Electron settings, backend data, logs and secrets.
    APPDATA: path.join(sandbox, 'Roaming'),
    LOCALAPPDATA: path.join(sandbox, 'Local'),
    JARVIS_DATA_DIR: path.join(sandbox, 'data'),
    JARVIS_LOG_DIR: path.join(sandbox, 'logs'),
    JARVIS_SECRET_BACKEND: 'memory',
    // Only the mock local AI: blank every cloud key (an empty value also beats a developer .env).
    OLLAMA_HOST: `http://127.0.0.1:${mockPort}`,
    OLLAMA_MODEL: 'mock-chat',
    GEMINI_API_KEY: '',
    GOOGLE_API_KEY: '',
    GROQ_API_KEY: '',
    OPENAI_API_KEY: '',
    OPENROUTER_API_KEY: '',
    JARVIS_BACKEND_PYTHON: backendPython(),
    JARVIS_USER_DATA_DIR: path.join(sandbox, 'electron'),
  }
  for (const dir of [env.APPDATA, env.LOCALAPPDATA]) fs.mkdirSync(dir, { recursive: true })

  // COVEMIND_APP_EXE: test an installed Covemind instead of the source code.
  const installed = process.env.COVEMIND_APP_EXE
  electronApp = await electron.launch(installed ? { executablePath: installed, env } : { args: [desktopDir], cwd: desktopDir, env })
  page = await electronApp.firstWindow()
  // The app is ready once the chat box is shown (the backend started and we signed in).
  await expect(page.getByLabel('Message Covemind')).toBeVisible({ timeout: 90_000 })
})

test.afterEach(async ({}, testInfo) => {
  if (testInfo.status !== testInfo.expectedStatus && page) {
    await page.screenshot({ path: testInfo.outputPath('failure.png') }).catch(() => {})
    const log = path.join(sandbox, 'electron', 'logs', 'backend.log')
    if (fs.existsSync(log)) fs.copyFileSync(log, testInfo.outputPath('backend.log'))
  }
  await electronApp?.close().catch(() => {})
  mock?.kill()
  try {
    fs.rmSync(sandbox, { recursive: true, force: true })
  } catch {
    /* Windows may still hold a file for a moment; the OS temp cleaner gets it */
  }
})

async function skipSetupIfShown() {
  const skip = page.getByRole('button', { name: 'Skip setup' })
  if (await skip.isVisible().catch(() => false)) await skip.click()
}

async function send(text) {
  const box = page.getByLabel('Message Covemind')
  await box.fill(text)
  await box.press('Enter')
}

const permissionCard = () => page.getByRole('alertdialog', { name: 'Permission request' })

test('first run: set up local AI in the wizard, then get an answer', async () => {
  const wizard = page.getByLabel('Covemind setup')
  await expect(wizard).toBeVisible()

  await page.getByPlaceholder('Your name').fill('Test User')
  await page.getByRole('button', { name: 'Next' }).click()

  await page.getByRole('button', { name: 'Local AI (Ollama)' }).click()
  const useLocal = page.getByRole('button', { name: 'Use local AI' })
  await expect(useLocal).toBeEnabled()
  await useLocal.click()
  await expect(page.getByText('Local AI will be used')).toBeVisible()

  await page.getByRole('button', { name: 'Next' }).click() // privacy
  await page.getByRole('button', { name: 'Next' }).click() // ready check
  const finish = page.getByRole('button', { name: 'Finish setup' })
  await expect(finish).toBeEnabled()
  await finish.click()
  await expect(wizard).toBeHidden()

  await send('Hello there')
  await expect(page.getByText('Hello from the mock AI.')).toBeVisible()
})

test('first run: finish setup without AI, then set a reminder', async () => {
  const wizard = page.getByLabel('Covemind setup')
  await page.getByPlaceholder('Your name').fill('Test User')
  await page.getByRole('button', { name: 'Next' }).click()
  await expect(wizard.getByText(/Google may use what you type/)).toBeVisible()

  // A key from another company is explained before anything is sent or saved.
  await page.getByLabel(/Google Gemini API key/).fill('gsk_made_up_key')
  await page.getByRole('button', { name: 'Save key' }).click()
  await expect(wizard.getByText(/looks like a Groq key/)).toBeVisible()

  await page.getByRole('button', { name: 'Next' }).click() // privacy
  await page.getByRole('button', { name: 'Next' }).click() // ready check
  await page.getByRole('button', { name: 'Finish setup' }).click()
  await expect(wizard).toBeHidden()
  await expect(page.getByText(/Welcome aboard, Test User! Try/)).toBeVisible()

  await send('remind me in 20 minutes to call mom')
  await expect(page.getByText(/remind you .*call mom/)).toBeVisible()
})

test('setup suggests a second AI, and adding it keeps the main one', async () => {
  // Pretend that a Gemini key is saved and that the new Groq key works; nothing leaves this PC.
  const changes = []
  const secrets = { GEMINI_API_KEY: true }
  await page.route(/\/settings(\/secrets|\/test-provider)?$/, async (route) => {
    const request = route.request()
    if (request.method() === 'GET') {
      const response = await route.fetch()
      return route.fulfill({ response, json: { ...(await response.json()), secrets_configured: secrets } })
    }
    if (request.method() === 'OPTIONS') return route.continue()
    changes.push(request.postDataJSON())
    if (request.url().endsWith('/secrets')) secrets.GROQ_API_KEY = true
    return route.fulfill({ json: { ok: true }, headers: { 'access-control-allow-origin': '*' } })
  })
  await page.reload()
  const wizard = page.getByLabel('Covemind setup')
  await page.getByRole('button', { name: 'Next' }).click()
  const tip = wizard.getByText(/add Groq too/)
  await expect(tip).toBeVisible()

  await wizard.getByRole('button', { name: 'Groq' }).click()
  await page.getByLabel(/Groq API key/).fill('gsk_made_up_key')
  await page.getByRole('button', { name: 'Save key' }).click()
  await expect(wizard.getByText(/Saved securely/)).toBeVisible()
  await expect(tip).toBeHidden()
  expect(changes.map((c) => Object.keys(c).sort().join())).toEqual(['api_key,provider', 'name,value'])
  await page.unrouteAll({ behavior: 'ignoreErrors' })
})

test('permission prompt: Allow lets the action run', async () => {
  await skipSetupIfShown()
  await send('E2E-ASK open my app')

  const card = permissionCard()
  await expect(card).toBeVisible()
  await expect(card.getByText(/Open the program .*missing-app\.exe/)).toBeVisible()
  await card.getByRole('button', { name: 'Allow', exact: true }).click()
  await expect(card).toBeHidden()

  // The tool really ran: the made-up program can't be found (reported by the tool itself or by
  // the result verifier), which proves it was attempted only after Allow.
  await expect(page.getByText(/Result: .*(Failed to open|No active process)/)).toBeVisible()
})

test('permission prompt: Don’t allow blocks the action', async () => {
  await skipSetupIfShown()
  await send('E2E-ASK open my app')

  const card = permissionCard()
  await expect(card).toBeVisible()
  await card.getByRole('button', { name: 'Don’t allow' }).click()
  await expect(card).toBeHidden()
  await expect(page.getByText(/Result: .*Denied/)).toBeVisible()
})

test('Stop answers a waiting permission prompt', async () => {
  await skipSetupIfShown()
  await send('E2E-ASK open my app')

  const card = permissionCard()
  await expect(card).toBeVisible()
  await page.getByRole('button', { name: 'Stop' }).click()
  await expect(card).toBeHidden()
  await expect(page.getByText('Stopped.', { exact: true })).toBeVisible()
})

test('reminders: asks when the time is unclear, then sets, shows and rings it', async () => {
  await skipSetupIfShown()
  await send('hey covemind can you remind me to take my medicine every day at nine')
  await expect(page.getByText('Is that 9:00 in the morning or 9:00 at night?')).toBeVisible()
  await send('night')
  await expect(page.getByText(/Okay, I'll remind you every day at 9:00 PM, starting (today|tomorrow).*: take my medicine\./)).toBeVisible()
  await expect(page.getByText(/^every day at 9:00 PM, next (today|tomorrow)/)).toBeVisible()

  await send('remind me to call mom')
  await expect(page.getByText(/^When should I remind you\?/)).toBeVisible()
  await send('never mind')
  await expect(page.getByText("Okay, I won't set that reminder.")).toBeVisible()

  await send('remind me in 2 seconds to stretch')
  await expect(page.getByText('⏰ Reminder: stretch', { exact: true })).toBeVisible()
})
