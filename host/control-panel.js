'use strict'
const http = require('node:http')
const fs = require('node:fs')
const path = require('node:path')
const crypto = require('node:crypto')
const { startTestPlayer } = require('./test-player')

async function startControlPanel ({ game, identity, worlds, port = 8787 }) {
  const bots = new Map()
  const token = crypto.randomBytes(32).toString('hex')
  let nextClient = 1
  let closing = false
  const slots = () => game.getPlayerSlots()
  const usedSlots = () => {
    const players = slots()
    const uuids = new Set(players.map(p => p.uuid))
    for (const bot of bots.values()) if (bot.client && !bot.client.ended) uuids.add(bot.client.uuid)
    return uuids.size
  }
  function state () {
    const players = slots()
    return { used: usedSlots(), max: 4, players, worlds: worlds?.state(),
      clients: [...bots.values()].map(b => ({ name: b.name, status: b.status,
        moving: b.moving, distance: b.client?.viewDistance, error: b.error || '' })) }
  }
  function add (moving = false) {
    if (closing) throw new Error('Control panel is closing')
    if (worlds?.state().switching) throw new Error('Wait for the world switch to finish')
    if (usedSlots() >= 4) throw new Error('All four player slots are occupied. Remove a client or wait for a player to leave.')
    const occupied = new Set([...slots().map(p => p.name), ...bots.keys()])
    let name
    do { name = `Client${nextClient++}` } while (occupied.has(name))
    const bot = { name, moving, status: 'joining' }
    bots.set(name, bot)
    try {
      bot.client = startTestPlayer({ port: game.socketServer.address().port, username: name, moving,
        phase: (nextClient - 2) * Math.PI / 2,
        registerConnection: (socket, uuid, username) => identity.reserveTestClient(socket, uuid, username),
        onFailure: error => { bot.status = 'disconnected'; bot.error = error.message } })
      bot.client.once('position', () => { if (bot.status === 'joining') bot.status = 'connected' })
      bot.client.once('end', () => { if (bot.status === 'leaving') bots.delete(name) })
    } catch (error) { bots.delete(name); throw error }
    return name
  }
  function remove (name) {
    const bot = bots.get(name)
    if (!bot) throw new Error('Test client not found')
    bot.status = 'leaving'
    if (bot.client?.ended) bots.delete(name)
    else bot.client?.stopTest('Removed from the Microcraft control panel')
  }
  const page = fs.readFileSync(path.join(__dirname, 'control-panel.html'), 'utf8').replaceAll('__CONTROL_TOKEN__', token)
  const server = http.createServer(async (req, res) => {
    const origin = `http://127.0.0.1:${server.address().port}`
    const alternate = `http://localhost:${server.address().port}`
    const allowedHosts = [new URL(origin).host, new URL(alternate).host]
    res.setHeader('Cache-Control', 'no-store')
    res.setHeader('X-Content-Type-Options', 'nosniff')
    res.setHeader('Content-Security-Policy', `default-src 'self'; script-src 'nonce-${token}'; style-src 'unsafe-inline'; frame-ancestors 'none'`)
    const json = (code, value) => { res.writeHead(code, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(value)) }
    if (!allowedHosts.includes(req.headers.host) || (req.headers.origin && ![origin, alternate].includes(req.headers.origin))) {
      json(403, { error: 'Local control panel requests only' }); return
    }
    if (req.method === 'GET' && req.url === '/') {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(page); return
    }
    if (req.method === 'GET' && req.url === '/api/state') { json(200, state()); return }
    if (req.method !== 'POST' || req.headers['x-microcraft-control'] !== token) {
      json(403, { error: 'Invalid control request' }); return
    }
    try {
      if (req.url.startsWith('/api/world/')) {
        if (!worlds) throw new Error('World switching is unavailable')
        const match = req.url.match(/^\/api\/world\/(switch|create)\/([^/]+)$/)
        if (!match) throw new Error('Invalid world request')
        const name = decodeURIComponent(match[2])
        // Validate before removing clients, including for older firmware.
        if (!worlds.state().canSwitch) throw new Error('Reflash firmware revision 8 to enable world switching')
        if (!/^[a-z0-9][a-z0-9_-]{0,31}$/.test(name)) throw new Error('Invalid world name')
        await worlds.switch(name, match[1] === 'create')
        for (const bot of bots.values()) if (bot.client.ended) bots.delete(bot.name)
      }
      else if (req.url === '/api/add' || req.url === '/api/add-moving') add(req.url === '/api/add-moving')
      else if (req.url === '/api/remove-all') for (const name of [...bots.keys()]) remove(name)
      else if (req.url.startsWith('/api/remove/')) remove(decodeURIComponent(req.url.slice('/api/remove/'.length)))
      else { json(404, { error: 'Unknown control' }); return }
      json(200, state())
    } catch (error) { json(409, { error: error.message }) }
  })
  await new Promise((resolve, reject) => { server.once('error', reject); server.listen(port, '127.0.0.1', resolve) })
  const close = () => {
    if (closing) return
    closing = true
    for (const name of [...bots.keys()]) remove(name)
    server.closeAllConnections(); server.close()
  }
  game.once('close', close)
  return { server, url: `http://127.0.0.1:${server.address().port}`, state, add, remove, close }
}

module.exports = { startControlPanel }
