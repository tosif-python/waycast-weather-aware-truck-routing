import React, { memo, useEffect, useState } from 'react'
import { mountBasemap, styles } from './basemaps'
import Icon from './Icon'

export default memo(function BasemapSwitch({ map, tileLayer }) {
  const [mode, setMode] = useState('terrain')
  const [failed, setFailed] = useState(null)
  useEffect(() => {
    if (!map) return
    return mountBasemap(map, mode, tileLayer, source => {
      setFailed(source)
      setMode('streets')
    })
  }, [map, mode, tileLayer])

  return <>
    <div className="baseSwitch floating" role="group" aria-label="Basemap">
      {['terrain', 'satellite', 'dark'].map(key =>
        <button key={key} type="button" aria-pressed={key === mode}
          onClick={() => { setFailed(null); setMode(key) }}>
          <Icon name={styles[key].icon} size={16} />{styles[key].name}
        </button>)}
    </div>
    {failed && <div role="status" className="tileWarning">
      {failed === 'streets' ? 'Map tiles unavailable. Check your connection.' :
        styles[failed].name + ' unavailable. Showing OpenStreetMap.'}
    </div>}
  </>
})
