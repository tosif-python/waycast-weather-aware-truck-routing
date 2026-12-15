// Public raster styles for local development. Keep credits tied to each layer.
const credit = (href, label) => '&copy; <a href="' + href + '" target="_blank" rel="noopener noreferrer">' + label + '</a>'
const osm = credit('https://www.openstreetmap.org/copyright', 'OpenStreetMap contributors')
const stadia = credit('https://stadiamaps.com/attribution/', 'Stadia Maps')
const stamen = credit('https://stamen.com/', 'Stamen Design')
const data = credit('https://openmaptiles.org/', 'OpenMapTiles') + ' ' + osm
const imagery = '© CNES, Distribution Airbus DS, © Airbus DS, © PlanetObserver (Contains Copernicus Data)'
export const styles = {
  terrain: {
    name: 'Terrain', icon: 'mountain',
    url: 'https://tiles.stadiamaps.com/tiles/stamen_terrain/{z}/{x}/{y}.png',
    attribution: [stadia, stamen, data].join(' '),
  },
  satellite: {
    name: 'Satellite', icon: 'globe',
    url: 'https://tiles.stadiamaps.com/tiles/alidade_satellite/{z}/{x}/{y}.jpg',
    attribution: imagery + ' | ' + stadia + ' ' + data,
  },
  dark: {
    name: 'Dark', icon: 'moon',
    url: 'https://tiles.stadiamaps.com/tiles/alidade_smooth_dark/{z}/{x}/{y}.png',
    attribution: stadia + ' ' + data,
  },
  streets: {
    name: 'OpenStreetMap', icon: 'map',
    url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
    attribution: osm,
  },
}

// Only replace the tile layer. Map position, overlays and trip state belong to the caller.
export function mountBasemap(map, mode, tileLayer, onFailure) {
  const style = styles[mode]
  const tiles = tileLayer(style.url, {
    attribution: style.attribution,
    maxNativeZoom: mode === 'streets' ? 19 : 20,
    maxZoom: 20, updateWhenIdle: true,
  })
  let errors = 0
  let successes = 0
  let disposed = false
  const events = {
    loading() { errors = 0; successes = 0 },
    tileerror() { errors++ },
    tileload() { successes++ },
    load() {
      // Ignore an isolated tile failure. Don't change the user's view or retry in a loop.
      if (!disposed && errors && !successes) onFailure(mode)
    },
  }
  tiles.on(events)
  tiles.addTo(map)
  return () => {
    disposed = true
    tiles.off(events)
    tiles.remove()
  }
}
