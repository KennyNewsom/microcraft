'use strict'
// Standalone offline-server probe. For an authenticated bridge, use:
// node host/server.js --playit --test-player (no second account needed).
const { startTestPlayer } = require('../host/test-player')
const client = startTestPlayer({ onFailure: error => { console.error(error.message); process.exitCode = 1 } })
process.on('SIGINT', () => { client.stopTest('Test player stopped'); process.exitCode = 0 })
