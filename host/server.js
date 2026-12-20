'use strict'
const { spawn } = require('node:child_process')
const readline = require('node:readline')
const path = require('node:path')
const { createGame } = require('./minecraft')
const { networkSettings, readSettings } = require('./network')
const localSettings = readSettings()
const network = networkSettings(process.env, process.argv.slice(2), localSettings.playit)
const compatibility = require('./compatibility')
const useCompatibility = process.env.MICROCRAFT_COMPAT !== 'false'
if (useCompatibility) compatibility.checkInstalled()
const root = path.resolve(__dirname, '..')
const serialPort = process.env.MICROCRAFT_PORT || localSettings.serialPort
const boardId = process.env.MICROCRAFT_BOARD_ID || localSettings.boardId
const bridgeArgs = ['-u', path.join(__dirname, 'bridge.py')]
if (process.env.MICROCRAFT_BAUD) bridgeArgs.push('--baud', process.env.MICROCRAFT_BAUD)
if (process.env.MICROCRAFT_SELECTED_BOARD) {
  bridgeArgs.push('--selected-board', process.env.MICROCRAFT_SELECTED_BOARD)
} else {
  if (serialPort) bridgeArgs.push('--port', serialPort)
  if (boardId) bridgeArgs.push('--board-id', boardId)
}
const child = spawn(process.env.PYTHON || 'python', bridgeArgs,
  { cwd: root, windowsHide: true, stdio: ['pipe', 'pipe', 'inherit'] })
let game; let proxy; let identity; let testPlayer; let controlPanel; let nextId = 1; let stopped = false
const pending = new Map()
function stop (error) {
  if (stopped) return
  stopped = true
  console.error(error.message)
  for (const p of pending.values()) { clearTimeout(p.timer); p.reject(error) }
  pending.clear()
  controlPanel?.close()
  testPlayer?.stopTest('Bridge stopped')
  proxy?.kill()
  identity?.service.close()
  if (game) {
    for (const c of Object.values(game.clients)) c.end('Micro:bit link stopped')
    game.close()
  }
  child.kill()
  process.exitCode = 1
}
function rpc (op, payload = Buffer.alloc(0)) {
  if (stopped) return Promise.reject(new Error('Bridge stopped'))
  if (pending.size >= 32) return Promise.reject(new Error('Serial queue full'))
  return new Promise((resolve, reject) => {
    const id = nextId++
    const timer = setTimeout(() => stop(new Error('Serial worker timeout')), 120000)
    pending.set(id, { resolve, reject, timer })
    child.stdin.write(JSON.stringify({ id, op, payload: payload.toString('hex') }) + '\n')
  })
}
readline.createInterface({ input: child.stdout }).on('line', line => {
  try {
    const m = JSON.parse(line)
    if (m.event === 'serial') console.log(`Micro:bit detected at ${m.port}, ${m.baud} baud${m.boardId ? ' (board ' + m.boardId + ')' : ''}`)
    if (m.event === 'progress') console.log(`Startup: ${m.packets}/10000 exact echoes`)
    if (m.event === 'fatal') return stop(new Error(m.error))
    if (m.event === 'ready') {
      console.log('Startup gate PASSED:', m.report)
      startGame(m.report).catch(stop)
    }
    if (m.id) {
      const p = pending.get(m.id)
      if (!p) throw new Error('Unexpected worker response')
      clearTimeout(p.timer); pending.delete(m.id)
      if (m.error) p.reject(new Error(m.error)); else p.resolve(Buffer.from(m.payload, 'hex'))
    }
  } catch (err) { stop(err) }
})
child.on('error', stop)
child.on('exit', code => stop(new Error(`Serial worker exited (${code})`)))
child.stdin.on('error', stop)
process.on('SIGINT', () => { stop(new Error('Stopped by user')); process.exitCode = 0 })
async function startGame (report) {
  if (useCompatibility) identity = await compatibility.identityService(network.onlineMode)
  if (stopped) { identity?.service.close(); return }
  game = createGame(rpc, { host: useCompatibility ? '127.0.0.1' : network.host,
    port: useCompatibility ? 0 : network.port, 'online-mode': useCompatibility ? false : network.onlineMode,
    authenticatedProxy: useCompatibility && network.onlineMode,
    beforeLogin: useCompatibility ? client => {
      const p = client.forwardedProfile
      client.uuid = p.uuid; client.username = p.name; client.profile = { properties: p.properties }
      client.microcraftTestClient = p.localTest === true
    } : undefined })
  if (useCompatibility) compatibility.installIdentity(game, identity)
  const worlds = require('./world-manager').worldManager(rpc, game, report.worldState)
  game.on('listening', () => {
    if (useCompatibility) proxy = compatibility.startProxy(network, game.socketServer.address().port, identity, stop)
    console.log(`Java ${useCompatibility ? '26.1 / 26.2 / 26.3 compatibility starting' : '26.1 ready'} at ${network.host}:${network.port}; account verification ${network.onlineMode ? 'ON' : 'OFF'}`)
    if (!network.onlineMode) console.log('Offline mode: Minecraft cannot guarantee verified chat; its warning is expected.')
    if (identity) {
      const panelPort = Number(process.env.MICROCRAFT_CONTROL_PORT || 8787)
      require('./control-panel').startControlPanel({ game, identity, worlds, port: panelPort }).then(panel => {
        if (stopped) { panel.close(); return }
        controlPanel = panel
        console.log(`Test client control panel: ${panel.url}`)
        if (process.argv.includes('--test-player')) panel.add(true)
      }).catch(error => console.error('Control panel:', error.message))
    } else if (process.argv.includes('--test-player')) {
      testPlayer = require('./test-player').startTestPlayer({ port: game.socketServer.address().port,
        registerConnection: identity ? (socket, uuid) => identity.reserveTestClient(socket, uuid) : undefined,
        onFailure: error => console.error('Test player:', error.message) })
    }
    if (network.playit) {
      console.log(`playit: Minecraft Java/TCP tunnel -> ${network.host}:${network.port}; Proxy Protocol: None`)
      const address = localSettings.playit?.publicAddress
      if (address && address !== 'your-server.gg') console.log(`Join: ${address}`)
      else console.log('Use the public Java address from your playit dashboard.')
    }
  })
  game.on('error', stop)
  game.on('bridgeError', stop)
}
