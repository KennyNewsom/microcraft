'use strict'
const data = require('minecraft-data')('26.1')
const SOLO_DISTANCE = 4
const SHARED_DISTANCE = 2
const biomeCount = data.loginPacket.dimensionCodec['minecraft:worldgen/biome'].entries.length

const viewDistance = players => players === 1 ? SOLO_DISTANCE : SHARED_DISTANCE
const viewBiome = distance => biomeCount + (distance === SOLO_DISTANCE ? 0 : 1)

function viewRegistry () {
  const codec = structuredClone(data.loginPacket.dimensionCodec)
  const biomes = codec['minecraft:worldgen/biome'].entries
  // Keep the existing terrain appearance; only fog changes with the view radius.
  for (const [name, start, end] of [['solo', 30, 46], ['shared', 6, 14]]) {
    const biome = structuredClone(biomes[0])
    biome.key = `microcraft:${name}`
    const attributes = biome.value.value.attributes.value
    attributes['minecraft:visual/fog_start_distance'] = { type: 'float', value: start }
    attributes['minecraft:visual/fog_end_distance'] = { type: 'float', value: end }
    biomes.push(biome)
  }
  return codec
}

function setViewBiome (chunk, distance) {
  const BiomeSection = chunk.biomes[0].constructor
  chunk.biomes = chunk.biomes.map(() => new BiomeSection({ noSizePrefix: true, singleValue: viewBiome(distance) }))
}

function biomeData (distance, sections) {
  // 26.1 single-value biome palette: zero bits per entry, then the ID VarInt.
  const palette = [0]
  let id = viewBiome(distance)
  do { const byte = id & 127; id >>>= 7; palette.push(byte | (id ? 128 : 0)) } while (id)
  return Buffer.concat(Array(sections).fill(Buffer.from(palette)))
}

module.exports = { viewDistance, viewRegistry, setViewBiome, biomeData }
