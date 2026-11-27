import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { fetchInventoryHealth, type InventoryHealth } from './api'

export function InventoryHealthPage() {
  const [data, setData] = useState<InventoryHealth | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    fetchInventoryHealth().then(setData).catch((err: Error) => setError(err.message))
  }, [])

  return (
    <div className="app-shell">
      <header className="app-header">
        <div>
          <p className="app-brand">CMDB · Inventory health</p>
          <p className="app-tagline">Data quality, lifecycle reviews, and references that need attention.</p>
        </div>
        <Link className="btn btn-secondary" to="/">Back to browse</Link>
      </header>
      <main id="main">
        {error ? <div className="error-state">{error}</div> : null}
        {!data && !error ? <div className="loading-state">Checking inventory…</div> : null}
        {data ? (
          <section className="panel">
            <div className="panel-header">
              <h2>{data.finding_count} findings across {data.item_count} CIs</h2>
              <div className="meta-strip">
                <span>{data.counts.error || 0} errors</span>
                <span>{data.counts.warning || 0} warnings</span>
                <span>{data.counts.info || 0} notes</span>
              </div>
            </div>
            {data.findings.length ? (
              <ul className="ci-list">
                {data.findings.map((finding, index) => (
                  <li key={`${finding.code}-${finding.item_id}-${index}`} className="ci-row">
                    <div className="ci-row-title">
                      <span>{finding.message}</span>
                      <span className={`health-severity health-${finding.severity}`}>{finding.severity}</span>
                    </div>
                    <div className="ci-row-meta">
                      <span className="mono">{finding.code}</span>
                      {finding.item_id ? <Link to={`/ci/${encodeURIComponent(finding.item_id)}`}>{finding.item_id}</Link> : null}
                    </div>
                  </li>
                ))}
              </ul>
            ) : <div className="empty-state">No inventory health findings.</div>}
          </section>
        ) : null}
      </main>
    </div>
  )
}
