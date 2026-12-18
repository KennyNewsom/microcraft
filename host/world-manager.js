'use strict'
function worldManager (rpc, game, initial = { active: 'default', worlds: ['default'], canSwitch: false }) {
  let current = initial
  let switching = false
  return {
    state: () => ({ ...current, switching }),
    async switch (name, create = false) {
      if (switching) throw new Error('A world switch is already in progress')
      if (!current.canSwitch) throw new Error('Reflash firmware revision 8 to enable world switching')
      if (!/^[a-z0-9][a-z0-9_-]{0,31}$/.test(name) || /^(con|prn|aux|nul|com[0-9]|lpt[0-9])$/.test(name)) {
        throw new Error('Use 1–32 lowercase letters, numbers, hyphens or underscores for the world name')
      }
      if (!create && !current.worlds.includes(name)) throw new Error('World does not exist')
      if (create && current.worlds.includes(name)) throw new Error('World already exists')
      if (!create && name === current.active) return
      switching = true
      try {
        current = JSON.parse((await game.changeWorld(() => rpc(24, Buffer.from(JSON.stringify({ name, create }))))).toString())
      } finally { switching = false }
    }
  }
}
module.exports = { worldManager }
