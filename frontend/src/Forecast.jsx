import React, { memo, useEffect, useMemo, useRef, useState } from 'react'
import { mountForecast } from './forecastCanvas.js'
import Icon from './Icon'
import { indexForecast, layers, palette, selectFrame } from './forecastData.js'
import './forecast.css'

const timeLabel = new Intl.DateTimeFormat('en-GB', {
  day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'UTC',
})

function HeatCanvas({ map, points, interval, frame }) {
  const overlay = useRef(null)
  useEffect(() => {
    if (!map) return
    overlay.current = mountForecast(map, points, interval)
    return () => {
      overlay.current.remove()
      overlay.current = null
    }
  }, [map, points, interval])
  useEffect(() => {
    overlay.current?.update(frame)
  }, [map, points, interval, frame])
  return null
}

function Timeline({ map, index, interval }) {
  const [visible, show] = useState(true)
  const [hour, setHour] = useState(0)
  const [layer, setLayer] = useState('wind')
  const frame = useMemo(() => selectFrame(index, layer, hour), [index, layer, hour])
  const { name, unit, stops } = layers[layer]
  const timestamp = timeLabel.format(new Date(frame.time)) + ' UTC'
  const format = n => n.toFixed(layer === 'wind' ? 1 : 3)
  const range = !frame.available ? 'Unavailable' : (frame.min === frame.max
    ? format(frame.min) : format(frame.min) + '–' + format(frame.max)) + ' ' + unit
  return <section className="forecast" aria-label="Corridor weather forecast">
    {visible && <HeatCanvas map={map} points={index.points} interval={interval} frame={frame} />}
    <div className="weatherTools floating">
      <button className="heatSwitch" type="button" title="Toggle weather heatmap"
        aria-label="Weather heatmap" aria-pressed={visible} onClick={() => show(!visible)}>
        <Icon name="eye" size={18} />
      </button>
      <div className="layers" role="group" aria-label="Weather layer">
        {Object.entries(layers).map(([key, option]) =>
          <button key={key} type="button" aria-pressed={layer === key}
            onClick={() => { setLayer(key); show(true) }}><Icon name={key} size={16} />{option.name}</button>)}
      </div>
    </div>
    <div className="weatherInfo">
      <div className="reading"><strong>{name} · {range}</strong>
        <small>{frame.available} of {index.points.length} locations available{!visible && ' · Map layer off'}</small>
      </div>
      <div className="scale" aria-label={name + ' scale in ' + unit}>
        <div className="spectrum" style={{ background: 'linear-gradient(to right,' + palette.join(',') + ')' }} />
        <div className="ticks">{stops.map((stop, i) =>
          <span key={stop}>{stop}{i === stops.length - 1 ? '+' : ''}</span>)}</div>
        <small>{unit}</small>
      </div>
    </div>
    <div className="forecastTrack">
    <div className="weatherRow">
      <label htmlFor="forecast-hour"><Icon name="clock" size={15} />Forecast <b>+{hour}h</b></label>
      <time dateTime={frame.time}>{timestamp}</time>
    </div>
    <div className="timeline">
      <button type="button" aria-label="Previous forecast hour" disabled={!hour}
        onClick={() => setHour(hour - 1)}>−</button>
      <div>
        <input id="forecast-hour" type="range" min="0" max="48" step="1" value={hour} style={{ "--progress": (hour / 48 * 100) + "%" }}
          aria-describedby="forecast-note" aria-valuetext={'Plus ' + hour + ' hours, ' + timestamp + ', ' + name + ' ' + range}
          onChange={e => setHour(Number(e.target.value))} />
        <div className="ticks" aria-hidden="true"><span>0h</span><span>12h</span><span>24h</span><span>36h</span><span>48h</span></div>
      </div>
      <button type="button" aria-label="Next forecast hour" disabled={hour === 48}
        onClick={() => setHour(hour + 1)}>+</button>
    </div>
    </div>
    <div id="forecast-note">
      Hour 0 is the UTC planning hour, independent of departure. Shading estimates corridor forecasts.
      Gaps indicate missing coverage. Arrival risks stay fixed.
    </div>
  </section>
}

export default memo(function Forecast({ map, slider, interval }) {
  const index = useMemo(() => indexForecast(slider), [slider])
  if (!index?.points.length) return <p className="forecast">Corridor forecast unavailable for this plan.</p>
  return <Timeline map={map} index={index} interval={interval} />
})
