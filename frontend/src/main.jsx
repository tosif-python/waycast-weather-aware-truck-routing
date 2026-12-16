import React, { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { createTheme, ThemeProvider } from '@mui/material/styles'
import 'leaflet/dist/leaflet.css'
import './style.css'
import Planner from './Planner'
import RouteMap from './RouteMap'
import Comparison from './Comparison'
import { fetchPlan, localTime, risks } from './trip'
import Icon from './Icon'

const theme = createTheme({
  palette: {
    mode: 'dark', primary: { main: '#00D9EF', contrastText: '#071521' },
    background: { default: '#071521', paper: '#102536' }, text: { primary: '#edf6fc' },
  },
  shape: { borderRadius: 8 },
  typography: {
    fontFamily: 'Inter, "Segoe UI", Arial, sans-serif',
    button: { textTransform: 'none', fontWeight: 650, letterSpacing: 0 },
  },
  components: { MuiButton: { defaultProps: { disableElevation: true } } },
})

function Header() {
  return <header><div className="wrap nav">
    <div className="brand">
      <svg width="40" height="34" viewBox="0 0 44 36" aria-hidden="true">
        <path d="M1 6h8l5 15 7-15h7L17 31h-7z" fill="#00d9ef"/>
        <path d="M21 25l4-9 3 6 8-17h7L31 31h-7z" fill="#78f5ff"/>
        <path d="M34 2h9v9" fill="none" stroke="#78f5ff" strokeWidth="2"/>
      </svg>Waycast
    </div>
    <span className="product">Weather-aware truck routing</span>
    <div className="mode"><Icon name="truck" size={18} />Truck mode</div>
  </div></header>
}

function App() {
  const [plan, setPlan] = useState(null)
  const [active, choose] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef(null)
  useEffect(() => () => {
    pending.current?.abort()
    pending.current = null
  }, [])

  function cancel() {
    pending.current?.abort()
    pending.current = null
    setBusy(false)
    setError('')
  }

  async function submit(trip) {
    if (pending.current) return
    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    setError('')
    setPlan(null)
    const timer = setTimeout(() => controller.abort(), 180000)
    try {
      const result = await fetchPlan(trip, controller.signal)
      if (pending.current !== controller) return
      if (controller.signal.aborted) throw Error()
      choose(result.recommendation.route_id ?? result.routes[0].id)
      setPlan({ ...result, trip })
    } catch (err) {
      if (pending.current === controller)
        setError(controller.signal.aborted ? 'Request timed out after 3 minutes. Try again.' : err.message)
    } finally {
      clearTimeout(timer)
      if (pending.current === controller) {
        pending.current = null
        setBusy(false)
      }
    }
  }

  return <ThemeProvider theme={theme}>
    <Header />
    <main className="wrap">
      <div className="workspace">
        <aside>
          <Planner submit={submit} busy={busy} cancel={cancel} error={error} />
          <section className="riskLegend panel" aria-label="Arrival risk legend">
            <h2><Icon name="shield" size={17} />Arrival risk</h2>
            <div>{Object.values(risks).map(([label, color]) =>
              <span key={label}><i style={{ background: color }} />{label}</span>)}</div>
          </section>
          {plan && <div className="snapshot">
            <strong>Planned trip</strong>
            <span>{plan.trip.origin} → {plan.trip.destination}</span>
            <span>{localTime(plan.trip.departure)}</span>
            <span>{plan.trip.load_lb.toLocaleString()} lb · {plan.trip.interval_mi} mi intervals</span>
          </div>}
        </aside>
        <RouteMap plan={plan} active={active} choose={choose} />
        {!busy && <Comparison plan={plan} active={active} choose={choose} />}
      </div>
      <footer>Assessment prototype · Risk estimates are not validated for driving decisions.
        {' '}Weather by <a href="https://open-meteo.com/">Open-Meteo</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · Units converted, corridor values interpolated.
        {' '}<a href="/assets/third-party-notices.txt">Third-party notices</a>
      </footer>
    </main>
  </ThemeProvider>
}

createRoot(document.getElementById('root')).render(<App />)
