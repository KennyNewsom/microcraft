const test = require('node:test')
const assert = require('node:assert/strict')
const { once } = require('node:events')
const mc = require('minecraft-protocol')
const data = require('minecraft-data')('26.1')
const { createGame, index } = require('../host/minecraft')
const { fakeMCU } = require('./helpers/fake-mcu')
const states = require('../host/data/states.json')

test('pick block selects existing items, supplies missing items and maps functional states', { timeout: 15000 }, async () => {
  const fake = fakeMCU()
  const group = states.groups.find(g => g.name === 'redstone_wire')
  const rpc = async (op, payload) => {
    const reply = await fake.rpc(op, payload)
    if (op !== 22) return reply
    const wide = Buffer.alloc(65536)
    reply.forEach((value, i) => wide.writeUInt16LE(value, i * 2))
    wide.writeUInt16LE(group.start + 15, index(1, 8, 0) * 2)
    return wide
  }
  const server = createGame(rpc, { port: 0 })
  let client
  try {
    await once(server, 'listening')
    client = mc.createClient({ host: '127.0.0.1', port: server.socketServer.address().port,
      username: 'Picker', version: '26.1', auth: 'offline' })
    await once(client, 'position')
    const updates = []
    client.on('set_slot', p => updates.push(p))
    const pick = async position => {
      const changed = once(client, 'held_item_slot')
      client.write('pick_item_from_block', { position, includeData: false })
      return (await changed)[0]
    }
    assert.equal((await pick({ x: 16, y: 7, z: 16 })).slot, 0)
    assert.equal(updates[0].item.itemId, data.itemsByName.grass_block.id)
    assert.equal(updates[0].slot, 36)
    client.write('set_creative_slot', { slot: 39, item: { itemCount: 64,
      itemId: data.itemsByName.dirt.id, addedComponentCount: 0, removedComponentCount: 0, components: [], removeComponents: [] } })
    assert.equal((await pick({ x: 16, y: 6, z: 16 })).slot, 3)
    assert.equal(updates.length, 1, 'Existing hotbar item is selected without duplication')
    await pick({ x: 17, y: 8, z: 16 })
    assert.equal(updates.at(-1).item.itemId, data.itemsByName.redstone.id)
    const changed = once(client, 'block_change')
    client.write('block_place', { hand: 0, location: { x: 16, y: 7, z: 16 }, direction: 1,
      cursorX: .5, cursorY: 1, cursorZ: .5, insideBlock: false, worldBorderHit: false, sequence: 1 })
    await changed
    const edit = fake.calls.filter(([op]) => op === 5).at(-1)[2]
    assert.equal(edit.readUInt16LE(12), group.start, 'Server inventory uses the picked item for placement')
    const count = updates.length
    client.write('pick_item_from_block', { position: { x: 500, y: 7, z: 500 }, includeData: false })
    await pick({ x: 16, y: 6, z: 16 })
    assert.equal(updates.length, count, 'Out-of-reach picks do not create an item')
  } finally {
    client?.end('Done'); Object.values(server.clients).forEach(c => c.end('Done')); server.close()
  }
})
