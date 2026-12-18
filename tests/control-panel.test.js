const test = require('node:test')
const assert = require('node:assert/strict')
const { once } = require('node:events')
const { createGame } = require('../host/minecraft')
const { fakeMCU } = require('./helpers/fake-mcu')
const { identityService, installIdentity } = require('../host/compatibility')
const { startTestPlayer } = require('../host/test-player')
const { startControlPanel } = require('../host/control-panel')
const { worldManager } = require('../host/world-manager')

async function until (check) {
  const deadline = Date.now() + 10000
  while (!check()) {
    if (Date.now() > deadline) throw new Error('Timed out waiting for client state')
    await new Promise(resolve => setTimeout(resolve, 20))
  }
}

test('local panel adds unique clients, respects occupied slots and removes only its clients', { timeout: 20000 }, async () => {
  const identity = await identityService(true)
  const fake = fakeMCU()
  const game = createGame(fake.rpc, { port: 0, authenticatedProxy: true, beforeLogin: c => {
    c.uuid = c.forwardedProfile.uuid
    c.microcraftTestClient = c.forwardedProfile.localTest === true
  } })
  installIdentity(game, identity)
  let panel; let existing
  const errors = []
  try {
    await once(game, 'listening')
    existing = startTestPlayer({ port: game.socketServer.address().port, username: 'ExistingPlayer', moving: false,
      registerConnection: (socket, uuid, name) => identity.reserveTestClient(socket, uuid, name),
      onFailure: error => errors.push(error) })
    await once(existing, 'position')
    const worlds = worldManager(async (op, payload) => {
      assert.equal(op, 24)
      assert.equal(game.getPlayerSlots().length, 0)
      return Buffer.from(JSON.stringify({ active: JSON.parse(payload).name,
        worlds: ['default', 'creative'], canSwitch: true }))
    }, game, { active: 'default', worlds: ['default'], canSwitch: true })
    panel = await startControlPanel({ game, identity, worlds, port: 0 })
    assert.equal(panel.server.address().address, '127.0.0.1')
    const page = await (await fetch(panel.url)).text()
    const token = page.match(/const token = '([a-f0-9]+)'/)[1]
    const post = (path, headers = {}) => fetch(panel.url + path, { method: 'POST',
      headers: { 'X-Microcraft-Control': token, ...headers } })
    assert.equal((await fetch(panel.url + '/api/add', { method: 'POST' })).status, 403)
    assert.equal((await post('/api/add', { Origin: 'https://unrelated.example' })).status, 403)
    for (let i = 1; i <= 3; i++) assert.equal((await post('/api/add')).status, 200)
    assert.equal((await post('/api/add')).status, 409, 'Pending joins count toward the limit')
    await until(() => panel.state().clients.every(c => c.status === 'connected'))
    assert.deepEqual(panel.state().clients.map(c => c.name), ['Client1', 'Client2', 'Client3'])
    assert.equal(panel.state().used, 4)
    assert.equal(new Set(game.getPlayerSlots().map(p => p.uuid)).size, 4)
    assert.equal((await post('/api/remove/ExistingPlayer')).status, 409, 'Cannot remove an unmanaged player')
    assert.equal((await post('/api/remove/Client2')).status, 200)
    await until(() => panel.state().used === 3 && !panel.state().clients.some(c => c.name === 'Client2'))
    assert.equal((await post('/api/add-moving')).status, 200)
    await until(() => panel.state().clients.some(c => c.name === 'Client4' && c.status === 'connected'))
    assert.equal(panel.state().clients.find(c => c.name === 'Client4').moving, true)
    assert.equal((await post('/api/remove-all')).status, 200)
    await until(() => panel.state().used === 1 && panel.state().clients.length === 0)
    assert.equal(existing.ended, false)
    assert.equal(game.getPlayerSlots()[0].name, 'ExistingPlayer')
    assert.equal(errors.length, 0)
    assert.equal((await post('/api/world/create/con')).status, 409)
    assert.equal(existing.ended, false, 'Invalid world names do not kick existing players')
    assert.equal((await post('/api/world/create/creative')).status, 200)
    assert.equal(panel.state().worlds.active, 'creative')
    assert.equal(panel.state().used, 0, 'Switching worlds disconnects existing players')
    assert.equal((await post('/api/world/switch/default')).status, 200)
    assert.equal(panel.state().worlds.active, 'default')
  } finally {
    panel?.close()
    existing?.stopTest()
    Object.values(game.clients).forEach(c => c.end('Done'))
    game.close(); identity.service.closeAllConnections(); identity.service.close()
  }
})
