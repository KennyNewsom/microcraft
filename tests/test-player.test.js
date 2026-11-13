const test = require('node:test')
const assert = require('node:assert/strict')
const { once } = require('node:events')
const { createGame } = require('../host/minecraft')
const { identityService, installIdentity } = require('../host/compatibility')
const { startTestPlayer } = require('../host/test-player')
const { fakeMCU } = require('./helpers/fake-mcu')

test('private test bot moves through secure backend and cannot send chat', { timeout: 15000 }, async () => {
  const identity = await identityService(true)
  const fake = fakeMCU()
  const server = createGame(fake.rpc, { port: 0, authenticatedProxy: true, beforeLogin: c => {
    c.uuid = c.forwardedProfile.uuid
    c.microcraftTestClient = c.forwardedProfile.localTest === true
  } })
  installIdentity(server, identity)
  let bot
  const errors = []
  try {
    await once(server, 'listening')
    assert.throws(() => identity.reserveTestClient({ remoteAddress: '192.168.1.5' }, 'ignored'), /loopback/)
    bot = startTestPlayer({ port: server.socketServer.address().port,
      registerConnection: (socket, uuid) => identity.reserveTestClient(socket, uuid),
      onFailure: error => errors.push(error) })
    const login = once(bot, 'login')
    await once(bot, 'position')
    assert.equal((await login)[0].enforcesSecureChat, true)
    await once(bot, 'chunk_batch_finished')
    assert.ok(fake.calls.some(([op]) => op === 8), 'Movement reaches the MCU')
    assert.equal(errors.length, 0)
    const kick = once(bot, 'kick_disconnect')
    bot.write('chat_message', { message: 'not allowed', timestamp: BigInt(Date.now()), salt: 0n,
      signature: null, offset: 0, acknowledged: Buffer.alloc(3), checksum: 1 })
    assert.match(JSON.stringify((await kick)[0]), /local test player cannot send chat/)
  } finally {
    bot?.end('Done')
    Object.values(server.clients).forEach(c => c.end('Done'))
    server.close()
    identity.service.closeAllConnections(); identity.service.close()
  }
})
