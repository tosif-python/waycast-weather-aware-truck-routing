import React, { useState } from 'react'
import Button from '@mui/material/Button'
import IconButton from '@mui/material/IconButton'
import Alert from '@mui/material/Alert'
import CircularProgress from '@mui/material/CircularProgress'
import Icon from './Icon'
import { localInput, offset, tripRequest, zone } from './trip'

export default function Planner({ submit, busy, cancel, error }) {
  const [values, set] = useState(() => ({
    origin: 'Dallas, Texas, USA', destination: 'Houston, Texas, USA',
    departure: localInput(new Date(Date.now() + 7200000)), load: '32000', interval: '25',
  }))
  const [invalid, setInvalid] = useState('')
  function change(update) {
    setInvalid('')
    set({ ...values, ...update })
  }
  const bind = key => ({ value: values[key], onChange: e => change({ [key]: e.target.value }) })
  function plan(event) {
    event.preventDefault()
    try {
      submit(tripRequest(values))
    } catch (err) {
      setInvalid(err.message)
    }
  }
  return <form className="panel planner" onSubmit={plan}>
    <h1><Icon name="route" />Trip planner</h1>
    <fieldset disabled={busy} className="inputs">
      <div className="places">
        {['origin', 'destination'].map(key => <label key={key}>
          {key === 'origin' ? 'Origin' : 'Destination'}
          <span className="inputBox"><Icon name={key === 'origin' ? 'start' : 'pin'} size={18} />
            <input required type="text" maxLength="250" {...bind(key)} placeholder="City or address" />
          </span>
        </label>)}
        <IconButton className="swap" size="small" disabled={busy} aria-label="Swap origin and destination"
          onClick={() => change({ origin: values.destination, destination: values.origin })}>
          <Icon name="swap" size={17} />
        </IconButton>
      </div>
      <div>
        <label>Departure · local time <span className="inputBox">
          <input required type="datetime-local" {...bind('departure')} aria-describedby="zone" />
        </span></label>
        <small id="zone"><Icon name="clock" size={14} />{zone} · {offset(values.departure)}</small>
      </div>
      <label>Cargo weight<span className="inputBox">
        <Icon name="cargo" size={18} />
        <input required type="number" min="0" step="any" inputMode="decimal" {...bind('load')} />lb
      </span></label>
      <fieldset className="interval"><legend>Checkpoint interval</legend>
        <div>{['10', '25', '50'].map(mi => <label key={mi}>
          <input type="radio" name="interval" value={mi} checked={values.interval === mi}
            onChange={() => change({ interval: mi })} /><span>{mi} mi</span>
        </label>)}</div>
      </fieldset>
    </fieldset>
    {(invalid || error) && <Alert severity="error">{invalid || error}</Alert>}
    {busy ? <div className="pending">
      <span role="status"><CircularProgress size={17} /> Planning routes…</span>
      <Button onClick={cancel} variant="outlined">Cancel</Button>
    </div> : <Button type="submit" variant="contained" size="large" endIcon={<Icon name="arrow" />}>Plan Routes</Button>}
  </form>
}
