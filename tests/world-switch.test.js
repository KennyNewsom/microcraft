const test = require('node:test')
const assert = require('node:assert/strict')
const { once } = require('node:events')
const mc = require('minecraft-protocol')
const { createGame } = require('../host/minecraft')
const { fakeMCU } = require('./helpers/fake-mcu')
const { worldManager } = require('../host/world-manager')

test('world switch disconnects clients and completes MCU leaves before changing save', { timeout: 15000 }, async () => {
  const fake = fakeMCU()
  const server = createGame(fake.rpc, { port: 0 })
  let client
  try {
    await once(server, 'listening')
    const worlds = worldManager(async (op, payload) => {
      assert.equal(op, 24)
      assert.equal(server.getPlayerSlots().length, 0)
      assert.ok(fake.players.every(p => p === null))
      return Buffer.from(JSON.stringify({ active: JSON.parse(payload).name, canSwitch: true, worlds: ['default', 'creative'] }))
    }, server, { active: 'default', worlds: ['default'], canSwitch: true })
    client = mc.createClient({ host: '127.0.0.1', port: server.socketServer.address().port,
      username: 'WorldSwitcher', version: '26.1', auth: 'offline' })
    await once(client, 'position')
    await assert.rejects(worlds.switch('../escape', true), /world name/)
    assert.equal(client.ended, false, 'Invalid requests do not disconnect players')
    await worlds.switch('creative', true)
    assert.equal(worlds.state().active, 'creative')
    assert.equal(worlds.state().switching, false)
    assert.ok(fake.calls.some(([op]) => op === 10))
  } finally { client?.end('Done'); Object.values(server.clients).forEach(c => c.end('Done')); server.close() }
})
