'use strict'
const mc = require('minecraft-protocol')
const net = require('node:net')

// Movement-only probe. A one-use private connection keeps public account verification on.
function startTestPlayer ({ port = 25565, username = 'MicroBot', moving = true, phase = 0,
  registerConnection, onFailure = console.error } = {}) {
  if (!/^[A-Za-z0-9_]{1,16}$/.test(username)) throw new Error('Invalid test player name')
  let timer; let active = false; let stopped = false; let ticks = 0
  let chunks = 0; let unloads = 0; let keepalives = 0
  const client = mc.createClient({ host: '127.0.0.1', port, version: '26.1', username, auth: 'offline',
    ...(registerConnection ? { connect: c => {
      const socket = net.connect(port, '127.0.0.1')
      socket.once('connect', () => {
        try { registerConnection(socket, c.uuid, username) } catch (error) { c.emit('error', error) }
      })
      c.setSocket(socket)
    } } : {}) })
  const startup = setTimeout(() => fail(new Error('Test player did not join within 120 seconds')), 120000)
  client.stopTest = (reason = 'Test player removed') => {
    stopped = true
    clearTimeout(startup); clearInterval(timer)
    client.end(reason)
  }
  function fail (error) {
    if (stopped) return
    stopped = true
    clearTimeout(startup); clearInterval(timer)
    onFailure(error)
    client.end(error.message)
  }
  client.on('login', p => console.log(`${username}: secure chat ${p.enforcesSecureChat ? 'ON' : 'OFF'}; initial view ${p.viewDistance}`))
  client.on('update_view_distance', p => { client.viewDistance = p.viewDistance; console.log(`${username}: view distance ${p.viewDistance}`) })
  client.on('map_chunk', () => { chunks++ })
  client.on('unload_chunk', () => { unloads++ })
  client.on('keep_alive', () => { keepalives++ })
  client.on('position', p => {
    client.write('teleport_confirm', { teleportId: p.teleportId })
    if (active) return
    clearTimeout(startup)
    active = true
    const started = performance.now()
    console.log(`${username} joined; ${moving ? 'exploring around spawn' : 'standing at spawn'}. No blocks or chat will be sent.`)
    if (!moving) return
    timer = setInterval(() => {
      const t = (performance.now() - started) / 1000 * 0.1 + phase
      client.write('position_look', { x: 16 + 24 * Math.cos(t), y: 60,
        z: 16 + 24 * Math.sin(t), yaw: -t * 180 / Math.PI, pitch: 15, flags: {} })
      if (++ticks % 300 === 0) console.log(`${username} healthy: ${ticks} movement updates; ${chunks} chunks received; ${unloads} unloaded; ${keepalives} keepalives.`)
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
