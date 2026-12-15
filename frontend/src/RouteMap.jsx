import React, { memo, useEffect, useMemo, useState } from 'react'
import { MapContainer, Marker, Polyline, Popup, ZoomControl, useMap } from 'react-leaflet'
import { divIcon, latLngBounds, tileLayer } from 'leaflet'
import Button from '@mui/material/Button'
import Icon from './Icon'
import Forecast from './Forecast.jsx'
import BasemapSwitch from './BasemapSwitch'
import { colors, localTime, miles, riskInfo } from './trip'

const icons = new Map()
function markerIcon(label, color) {
  const key = label + color
  if (!icons.has(key)) icons.set(key, divIcon({
    className: 'pin', iconSize: label ? [32, 32] : [18, 18], popupAnchor: [0, -12],
    html: '<span style="background:' + color + '">' + label + '</span>',
  }))
  return icons.get(key)
}

function View({ routes, reset }) {
  const map = useMap()
  const bounds = useMemo(() => {
    const box = latLngBounds([])
    routes?.forEach(r => r.geometry.forEach(point => box.extend(point)))
    return box
  }, [routes])
  useEffect(() => {
    function fit() {
      map.invalidateSize({ pan: false })
      if (bounds.isValid()) map.fitBounds(bounds, { paddingTopLeft: [36, 74], paddingBottomRight: [62, 90], maxZoom: 14, animate: false })
      else map.fitBounds([[24, -125], [50, -66]], { animate: false })
    }
    fit()
    const observer = new ResizeObserver(fit)
    observer.observe(map.getContainer())
    return () => observer.disconnect()
  }, [map, bounds, reset])
  return null
}

const Path = memo(function Path({ route, index, selected, choose }) {
  const handlers = useMemo(() => ({ click: () => choose(route.id) }), [choose, route])
  const dashArray = selected ? null : '12 7'
  return <>
    <Polyline positions={route.geometry} interactive={false}
      pathOptions={{ color: '#071521', weight: selected ? 10 : 7, opacity: .85, dashArray }} />
    <Polyline positions={route.geometry} eventHandlers={handlers}
      pathOptions={{ color: colors[index], weight: selected ? 6 : 4, opacity: 1, dashArray }} />
  </>
})

function reading(value, unit) {
  return value == null ? 'Unavailable' : value.toFixed(2) + ' ' + unit
}

const Points = memo(function Points({ route, visible }) {
  return route.checkpoints.map((p, index, list) => {
    const label = index === 0 ? 'A' : index === list.length - 1 ? 'B' : ''
    if (!label && !visible) return null
    const title = label === 'A' ? 'Origin' : label === 'B' ? 'Destination' : 'Checkpoint ' + (index + 1)
    const [risk, color] = riskInfo(p.risk)
    const w = p.weather
    const name = title + ' · ' + risk + ' risk'
    return <Marker key={p.miles} position={[p.lat, p.lon]} icon={markerIcon(label, label ? '#102c45' : color)}
      zIndexOffset={label ? 500 : 0} title={name} alt={name} riseOnHover
      eventHandlers={{ add: e => e.target.getElement()?.setAttribute('aria-label', name) }}>
      <Popup maxWidth={245} autoPanPaddingTopLeft={[10, 68]} autoPanPaddingBottomRight={[10, 72]}>
        <div className="details"><strong>{title} · {miles(p.miles)} mi</strong>
          <span><i style={{ background: color }} />{risk} risk</span>
          <dl>
            <div><dt>ETA</dt><dd>{localTime(p.eta)}</dd></div>
            <div className="arrival"><dt>Arrival-time forecast</dt><dd>{w ? w.forecast_time.replace('T', ' ').replace('Z', ' UTC') : 'Unavailable'}</dd></div>
            <div><dt>Wind</dt><dd>{reading(w?.wind_mph, 'mph')}</dd></div>
            <div><dt>Rain</dt><dd>{reading(w?.rain_in_h, 'in/h')}</dd></div>
            <div><dt>Snow</dt><dd>{reading(w?.snow_in_h, 'in/h')}</dd></div>
          </dl>
        </div>
      </Popup>
    </Marker>
  })
})

export default memo(function RouteMap({ plan, active, choose }) {
  const [map, setMap] = useState(null)
  const [reset, setReset] = useState(0)
  const [visible, setVisible] = useState(true)
  const routes = plan?.routes
  const current = routes?.find(r => r.id === active)
  return <section className="panel mapPanel" aria-label="Route map">
    <div className="mapBody">
      <BasemapSwitch map={map} tileLayer={tileLayer} />
      <MapContainer ref={setMap} center={[39,-98]} zoom={3} minZoom={2} maxZoom={20} zoomControl={false} scrollWheelZoom={false}>
        <ZoomControl position="topright" />
        <View routes={routes} reset={reset} />
        {routes?.map((r, i) => r !== current &&
          <Path key={r.id} route={r} index={i} selected={false} choose={choose} />)}
        {current && <>
          <Path key={active} route={current} index={routes.indexOf(current)} selected choose={choose} />
          <Points key={'points-' + active} route={current} visible={visible} />
        </>}
      </MapContainer>
      <div className="tools floating">
        <Button aria-label="Fit map to routes" title="Fit map" onClick={() => setReset(r => r + 1)}>
          <Icon name="fit" size={19} />
        </Button>
        {current && <Button aria-pressed={visible} aria-label="Show checkpoints" title="Toggle checkpoints"
          onClick={() => setVisible(v => !v)}><Icon name="pin" size={19} /></Button>}
      </div>
      {routes && <div className="routeLegend floating" role="group" aria-label="Route legend">
        {routes.map((r, i) => <button type="button" key={r.id} aria-pressed={r === current}
          style={{ '--line': colors[i] }} onClick={() => choose(r.id)}>
          <span className="line" />Route {i+1}</button>)}
      </div>}
    </div>
    {plan && <Forecast map={map} slider={plan.slider} interval={plan.trip.interval_mi} />}
  </section>
})
