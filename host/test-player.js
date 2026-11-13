'use strict'
const mc = require('minecraft-protocol')
const net = require('node:net')

// Movement-only probe. A one-use private connection keeps public account verification on.
function startTestPlayer ({ port = 25565, registerConnection, onFailure = console.error } = {}) {
  let timer; let active = false; let stopped = false; let ticks = 0
  let chunks = 0; let unloads = 0; let keepalives = 0
  const client = mc.createClient({ host: '127.0.0.1', port, version: '26.1', username: 'MicroBot', auth: 'offline',
    ...(registerConnection ? { connect: c => {
      const socket = net.connect(port, '127.0.0.1')
      socket.once('connect', () => registerConnection(socket, c.uuid))
      c.setSocket(socket)
    } } : {}) })
  const startup = setTimeout(() => fail(new Error('Test player did not join within 120 seconds')), 120000)
  function fail (error) {
    if (stopped) return
    stopped = true
    clearTimeout(startup); clearInterval(timer)
    onFailure(error)
    client.end(error.message)
  }
  client.on('login', p => console.log(`MicroBot: secure chat ${p.enforcesSecureChat ? 'ON' : 'OFF'}; initial view ${p.viewDistance}`))
  client.on('update_view_distance', p => console.log(`MicroBot: view distance ${p.viewDistance}`))
  client.on('map_chunk', () => { chunks++ })
  client.on('unload_chunk', () => { unloads++ })
  client.on('keep_alive', () => { keepalives++ })
  client.on('position', p => {
    client.write('teleport_confirm', { teleportId: p.teleportId })
    if (active) return
    clearTimeout(startup)
    active = true
    const started = performance.now()
    console.log('MicroBot joined; moving around spawn at y=60. No blocks or chat will be sent.')
    timer = setInterval(() => {
      const t = (performance.now() - started) / 1000 * 0.1
      client.write('position_look', { x: 16 + 24 * Math.cos(t), y: 60,
        z: 16 + 24 * Math.sin(t), yaw: -t * 180 / Math.PI, pitch: 15, flags: {} })
      if (++ticks % 300 === 0) console.log(`MicroBot healthy: ${ticks} movement updates; ${chunks} chunks received; ${unloads} unloaded; ${keepalives} keepalives.`)
    }, 100)
  })
  client.on('error', fail)
  client.on('kick_disconnect', p => fail(new Error('Test player kicked: ' + JSON.stringify(p))))
  client.on('end', reason => {
    clearTimeout(startup); clearInterval(timer)
    if (!stopped) { stopped = true; onFailure(new Error('Test player ended: ' + reason)) }
  })
  return client
}

module.exports = { startTestPlayer }
