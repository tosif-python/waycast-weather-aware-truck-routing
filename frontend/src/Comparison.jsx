import React from 'react'
import Icon from './Icon'
import { colors, duration, localTime, miles, risks } from './trip'

function Card({ route, index, chosen, recommended, choose }) {
  const { summary } = route
  const categories = Object.entries(risks).map(([key, [name, color]]) => ({
    name, color, distance: key === 'UNKNOWN' ? summary.unknown_miles : summary.miles[key],
  }))
  return <article className={'card panel' + (chosen ? ' selected' : '')} style={{ '--line': colors[index] }}>
    <button className="pick" type="button" aria-pressed={chosen} onClick={() => choose(route.id)}>
      <span className="line" /> Route {index + 1}
      {recommended && <span className="badge"><Icon name="check" size={15} />Recommended</span>}
      <span className="radio">{chosen && <Icon name="check" size={13} />}</span>
    </button>
    {!summary.eligible && <div className="warning">{[summary.blocked && 'No travel', !summary.complete && 'Incomplete weather'].filter(Boolean).join(' · ')}</div>}
    <div className="stats">
      <div><small>Distance</small><b>{miles(route.distance_mi)} <span>mi</span></b></div>
      <div><small>Drive time</small><b>{duration(route.duration_seconds)}</b></div>
      <div><small>Avg. risk</small><b>{summary.average_risk?.toFixed(2) ?? '—'} <span>/ 4</span></b></div>
    </div>
    <div className="eta"><Icon name="clock" size={16} />ETA {localTime(route.eta)}</div>
    <div className="distribution" aria-hidden="true">
      {categories.map(({ name, color, distance }) => distance > 0 &&
        <span key={name} style={{ background: color, width: (distance / route.distance_mi * 100) + '%' }} />)}
    </div>
    <dl className="totals">
      {categories.map(({ name, color, distance }) =>
        <div key={name}><dt><i style={{ background: color }} />{name}</dt>
          <dd>{miles(distance)} mi</dd>
        </div>)}
    </dl>
  </article>
}

export default function Comparison({ plan, active, choose }) {
  const { routes, recommendation } = plan ?? {}
  const best = routes?.findIndex(r => r.id === recommendation.route_id)
  return <section className="comparison" aria-label="Route comparison">
    {!plan ? <div className="empty panel">
      <Icon name="truck" size={30} />
      <div><strong>Compare routes for your trip</strong>
        <p>Plan a trip to compare travel times, arrival forecasts and miles by risk level.</p></div>
    </div> : <>
      <div className="comparisonHeading">
      <h2><Icon name="compare" />Route comparison <span className="count">{routes.length}</span></h2>
      <div className={'reason' + (best < 0 ? ' warning' : '')} role="status">
        <strong>{best >= 0 ? 'Route ' + (best + 1) + ' recommended' : 'No eligible route'}</strong>
        {' · '}{recommendation.reason.replace(/\broute-(\d+)\b/g, 'Route $1')}
      </div>
      </div>
      {routes.length < 3 && <p>TomTom returned only {routes.length} distinct truck {routes.length === 1 ? 'route' : 'routes'} for this trip.</p>}
      <div className="cards">{routes.map((route, index) =>
        <Card key={route.id} route={route} index={index} chosen={route.id === active}
          recommended={index === best} choose={choose} />)}</div>
    </>}
  </section>
}
