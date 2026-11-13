const test = require('node:test')
const assert = require('node:assert/strict')
const { once } = require('node:events')
const mc = require('minecraft-protocol')
const { createGame } = require('../host/minecraft')
const { fakeMCU } = require('./helpers/fake-mcu')

test('adaptive view follows negative and distant movement, unloads old chunks and tolerates movement bursts', { timeout: 15000 }, async () => {
  const fake = fakeMCU()
  const server = createGame(fake.rpc, { port: 0 })
  const clients = []
  try {
    await once(server, 'listening')
    const connect = name => {
      const c = mc.createClient({ host: '127.0.0.1', port: server.socketServer.address().port,
        username: name, auth: 'offline', version: '26.1' })
      c.distances = []; c.biomes = []
      c.on('login', p => c.distances.push(p.viewDistance))
      c.on('update_view_distance', p => c.distances.push(p.viewDistance))
      c.on('chunk_biomes', p => c.biomes.push(p))
      clients.push(c); return c
    }
    const a = connect('Walker'); const loaded = new Set(); let unloaded = 0
    a.on('map_chunk', p => loaded.add(`${p.x},${p.z}`))
    a.on('unload_chunk', p => { unloaded++; loaded.delete(`${p.chunkX},${p.chunkZ}`) })
    await once(a, 'position'); assert.equal(loaded.size, 81)
    const shrunk = once(a, 'chunk_batch_finished')
    const b = connect('Observer'); await Promise.all([once(b, 'position'), shrunk])
    assert.equal(loaded.size, 25, 'Stationary player loses the outer ring when a peer joins')
    assert.deepEqual([...new Set(a.distances)], [4, 2])
    assert.equal(b.distances.at(-1), 2)
    assert.equal(a.biomes.length, 1, 'Fog updates for chunks already on the client')
    assert.equal(a.biomes[0].biomes.length, 25)
    let changed = once(b, 'sync_entity_position')
    a.write('position', { x: -1, y: 60, z: 16, flags: {} })
    assert.equal((await changed)[0].x, -1)
    assert.equal(unloaded, 66); assert.equal(loaded.size, 25)
    assert.ok(loaded.has('-3,-1')); assert.ok(!loaded.has('3,1'))
    assert.deepEqual(fake.views.get(0), [-1, 1])
    assert.deepEqual(fake.views.get(1), [1, 1])
    changed = new Promise(resolve => b.on('sync_entity_position', p => { if (p.x === 1083) resolve(p) }))
    for (let i = 0; i < 60; i++) a.write('position', { x: 1024+i, y: 60, z: -1000, flags: {} })
    await changed
    assert.equal(loaded.size, 25)
    assert.deepEqual(fake.views.get(0), [67, -63])
    assert.deepEqual(fake.views.get(1), [1, 1])
    const expanded = once(a, 'chunk_batch_finished')
    b.end('Leaving')
    await expanded
    assert.equal(a.distances.at(-1), 4)
    assert.equal(loaded.size, 81, 'Stationary survivor expands without reconnecting or moving')
    assert.equal(a.biomes.length, 2)
    const left = require('minecraft-data')('26.1').loginPacket.dimensionCodec['minecraft:worldgen/biome'].entries.length
    for (const [i, id] of [left + 1, left].entries()) {
      const biomes = a.biomes[i].biomes
      assert.equal(biomes[0].data.length, 48)
      for (let offset = 0; offset < 48; offset += 2) {
        assert.equal(biomes[0].data[offset], 0)
        assert.equal(biomes[0].data[offset + 1], id)
      }
    }

  } finally {
    for (const c of clients) c.end('Test complete')
    for (const c of Object.values(server.clients)) c.end('Test complete')
    server.close()
  }
})
