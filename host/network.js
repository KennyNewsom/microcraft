'use strict'

const fs = require('node:fs')
const path = require('node:path')
const { isIPv4 } = require('node:net')

function readSettings () {
  const file = path.resolve(__dirname, '..', 'microcraft.local.json')
  return fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '')) : {}
}

function networkSettings (env = process.env, args = process.argv.slice(2), config = {}) {
  if (!config || typeof config !== 'object' || Array.isArray(config)) throw new Error('playit must be an object')
  if (config.enabled !== undefined && typeof config.enabled !== 'boolean') throw new Error('playit.enabled must be true or false')
  if (config.localIP !== undefined && (typeof config.localIP !== 'string' || !isIPv4(config.localIP))) throw new Error('playit.localIP must be a local IPv4 address')
  if (config.publicAddress !== undefined && (typeof config.publicAddress !== 'string' || /\s|[\x00-\x1f]/.test(config.publicAddress))) throw new Error('Invalid playit.publicAddress')
  if (config.port !== undefined && !Number.isInteger(config.port)) throw new Error('playit.port must be an integer')
  const playit = args.includes('--playit') || env.MICROCRAFT_NETWORK === 'playit' || config.enabled === true
  const local = playit || args.includes('--launcher') || config.enabled === false
  const rawPort = env.MICROCRAFT_LISTEN_PORT || (config.port ?? 25565)
  if (!/^\d+$/.test(rawPort) || Number(rawPort) < 1 || Number(rawPort) > 65535) {
    throw new Error('MICROCRAFT_LISTEN_PORT must be an integer from 1 to 65535')
  }
  const auth = env.MICROCRAFT_ONLINE_MODE
  if (auth !== undefined && auth !== 'true' && auth !== 'false') {
    throw new Error('MICROCRAFT_ONLINE_MODE must be true or false')
  }
  return {
    playit,
    host: env.MICROCRAFT_HOST || config.localIP || (local ? '127.0.0.1' : '0.0.0.0'),
    port: Number(rawPort),
    onlineMode: auth === undefined || auth === 'true'
  }
}

if (require.main === module) {
  console.log(JSON.stringify(networkSettings(process.env, process.argv.slice(2), readSettings().playit)))
}

module.exports = { networkSettings, readSettings }
