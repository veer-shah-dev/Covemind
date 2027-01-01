// "Start with Windows" rules, with a fake Electron app (the real registry needs an installed copy).
import { test, expect } from '@playwright/test'
import fs from 'fs'
import { argsForVisibleRestart, createAutostart, startedHidden } from '../electron/autostart.js'

function fakeApp(userData, isPackaged = true) {
  let item = null
  let exe = 'C:\\Covemind\\Covemind.exe'
  return {
    isPackaged,
    getPath: (name) => (name === 'exe' ? exe : userData),
    setLoginItemSettings: (s) => (item = s.openAtLogin ? { ...s, path: exe } : null),
    getLoginItemSettings: ({ path = exe }) => ({ openAtLogin: false, executableWillLaunchAtLogin: item?.path === path }),
    item: () => item,
    moveTo: (folder) => (exe = folder),
  }
}

test('is switched on once and then respects the user', ({}, testInfo) => {
  fs.mkdirSync(testInfo.outputDir, { recursive: true })
  const app = fakeApp(testInfo.outputDir)
  const autostart = createAutostart(app, 'win32')
  expect(autostart.enableOnce()).toBe(true)
  expect(app.item()).toMatchObject({ openAtLogin: true, args: ['--hidden'] })
  expect(autostart.set(false)).toBe(false)
  // next start of the app
  expect(createAutostart(app, 'win32').enableOnce()).toBe(false)
  expect(autostart.get()).toBe(false)
  expect(autostart.set(true)).toBe(true)
})

test('follows the app to another folder, but only if the user left it on', ({}, testInfo) => {
  fs.mkdirSync(testInfo.outputDir, { recursive: true })
  const app = fakeApp(testInfo.outputDir)
  const autostart = createAutostart(app, 'win32')
  autostart.enableOnce()
  app.moveTo('D:\\Covemind\\Covemind.exe')
  expect(autostart.get()).toBe(false)
  expect(autostart.enableOnce()).toBe(false) // no second welcome balloon
  expect(autostart.get()).toBe(true)
  autostart.set(false)
  app.moveTo('E:\\Covemind\\Covemind.exe')
  autostart.enableOnce()
  expect(autostart.get()).toBe(false)
})

test('does nothing when the choice cannot be remembered, in development or off Windows', ({}, testInfo) => {
  const missing = fakeApp(testInfo.outputDir + '/does/not/exist')
  expect(createAutostart(missing, 'win32').enableOnce()).toBe(false)
  for (const [packaged, platform] of [[false, 'win32'], [true, 'linux']]) {
    const app = fakeApp(testInfo.outputDir, packaged)
    const autostart = createAutostart(app, platform)
    expect(autostart.enableOnce()).toBe(false)
    expect(autostart.set(true)).toBe(null)
    expect(app.item()).toBe(null)
  }
})

test('a restart the user asked for shows the window', () => {
  expect(startedHidden(['Covemind.exe', '--hidden'])).toBe(true)
  expect(argsForVisibleRestart(['Covemind.exe', '--hidden', '--x'])).toEqual(['--x'])
})
