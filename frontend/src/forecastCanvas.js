import { raster } from './forecastData.js'

function project(map, points, interval, step) {
  // Local Web Mercator ground scale, evaluated separately at each sample latitude.
  const world = map.options.crs.scale(map.getZoom())
  return points.map(({ lat, lon }) => {
    const point = map.latLngToContainerPoint([lat, lon])
    const milesPerPixel = 2 * Math.PI * 3958.76 * Math.cos(Math.min(85.05113, Math.abs(lat)) * Math.PI / 180) / world
    return { x: point.x / step - .5, y: point.y / step - .5, radius: .7 * interval / milesPerPixel / step }
  })
}

export function mountForecast(map, points, interval) {
  let frame
  const canvas = document.createElement('canvas')
  canvas.className = 'corridor leaflet-zoom-hide'
  map.getPane('mapPane').appendChild(canvas)
  canvas.setAttribute('aria-hidden', 'true')
  const ctx = canvas.getContext('2d')
  let pending = 0
  let projected = null
  function draw() {
    pending = 0
    const size = map.getSize()
    if (!frame || !size.x || !size.y) return
    const step = Math.max(1, Math.ceil(Math.sqrt(size.x * size.y / 250000)))
    const width = Math.ceil(size.x / step)
    const height = Math.ceil(size.y / step)
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width
      canvas.height = height
      canvas.style.width = width * step + 'px'
      canvas.style.height = height * step + 'px'
    }
    const origin = map.containerPointToLayerPoint([0, 0])
    canvas.style.transform = `translate(${origin.x}px, ${origin.y}px)`
    projected ??= project(map, points, interval, step)
    const pixels = raster(width, height, projected, frame)
    ctx.putImageData(new ImageData(pixels, width, height), 0, 0)
  }
  function schedule() {
    if (!pending) pending = requestAnimationFrame(draw)
  }
  function invalidate() {
    projected = null
    schedule()
  }
  const events = 'moveend zoomend resize viewreset'
  map.on(events, invalidate)
  return {
    update(next) {
      frame = next
      schedule()
    },
    remove() {
      cancelAnimationFrame(pending)
      map.off(events, invalidate)
      canvas.remove()
    },
  }
}
