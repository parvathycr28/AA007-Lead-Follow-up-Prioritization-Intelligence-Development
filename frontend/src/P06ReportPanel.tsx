import { useState } from 'react'

type DrillDownRecord = {
  obligation_id: string
  obligation_kind: string
  status: string
  due_at: string
  resolved_at: string | null
  deadline_state: string
  response_minutes: number | null
  policy_version: string | null
  calendar_version: string | null
}

type TeamReport = {
  organization_scope: string
  team_scope: string
  cutoff: string
  generated_at: string
  policy_versions: string[]
  calendar_versions: string[]
  sla: {
    denominator: number
    confirmed_outcome_basis: number
    on_time: number
    late: number
    open_breaches: number
    on_time_percentage: number | null
    confirmed_response_count: number
    median_response_minutes: number | null
    p90_response_minutes: number | null
  }
  callbacks: {
    total: number
    pending: number
    overdue: number
    resolved: number
  }
  backlog: {
    snapshot_at: string
    total_open: number
    unassigned: number
    overdue: number
    at_risk: number | null
    historical_reconstruction: string
  }
  coverage: {
    eligible_records: number
    excluded_records: number
    unknown_eligibility_records: number
    missing_clock_records: number
    late_recorded_response_events: number
    exclusion_reason_counts: Record<string, number>
  }
  drill_down: DrillDownRecord[]
  evidence_limitations: string[]
}

function defaultCutoff() {
  const now = new Date()
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000)
  return local.toISOString().slice(0, 16)
}

const formatDate = (value: string) => new Date(value).toLocaleString()

function P06ReportPanel({ token }: { token: string }) {
  const [cutoff, setCutoff] = useState(defaultCutoff)
  const [report, setReport] = useState<TeamReport | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const request = async (path: string) => {
    const response = await fetch(path, {
      headers: { Authorization: `Bearer ${token}` },
    })
    const data = await response.json().catch(() => null)

    if (!response.ok) {
      const detail = data?.detail
      throw new Error(
        typeof detail === 'string'
          ? `[${response.status}] ${detail}`
          : `[${response.status}] ${detail?.message || JSON.stringify(detail) || 'Request failed.'}`,
      )
    }
    return data
  }

  const cutoffQuery = () => {
    if (!cutoff) throw new Error('Select a report cutoff first.')
    const parsed = new Date(cutoff)
    if (Number.isNaN(parsed.getTime())) {
      throw new Error('The selected cutoff is invalid.')
    }
    return encodeURIComponent(parsed.toISOString())
  }

  const loadReport = async () => {
    setLoading(true)
    setError('')
    setMessage('')
    try {
      const data = await request(
        `/api/v1/reports/team?cutoff=${cutoffQuery()}`,
      ) as TeamReport
      setReport(data)
      setMessage('Team report refreshed.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load report.')
    } finally {
      setLoading(false)
    }
  }

  const exportReport = async () => {
    setLoading(true)
    setError('')
    setMessage('')
    try {
      const data = await request(
        `/api/v1/reports/team/export?cutoff=${cutoffQuery()}`,
      )
      const blob = new Blob(
        [JSON.stringify(data, null, 2)],
        { type: 'application/json' },
      )
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `p06-team-report-${new Date().toISOString().replace(/[:.]/g, '-')}.json`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
      setMessage(`Exported ${data.count} PII-minimized obligation records. Export audit recorded.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to export report.')
    } finally {
      setLoading(false)
    }
  }

  const metric = (label: string, value: string | number) => (
    <div key={label}>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  )

  return (
    <section className="manager-panel p06-report-panel">
      <div className="p06-report-heading">
        <div>
          <p className="eyebrow">P06 / AX-08</p>
          <h3>Team reporting & evidence</h3>
          <p className="muted-text">
            SLA outcomes use the selected cutoff. Backlog and callback figures
            are current-state snapshots.
          </p>
        </div>
      </div>

      <div className="p06-report-controls">
        <label htmlFor="p06-report-cutoff">SLA evaluation cutoff</label>
        <input
          id="p06-report-cutoff"
          type="datetime-local"
          value={cutoff}
          onChange={(event) => setCutoff(event.target.value)}
        />
        <button type="button" onClick={loadReport} disabled={loading || !cutoff}>
          {loading ? 'Loading…' : 'Run team report'}
        </button>
        <button
          type="button"
          className="rep-secondary-button"
          onClick={exportReport}
          disabled={loading || !cutoff}
        >
          Export audited JSON
        </button>
      </div>

      {error && <div className="rep-alert rep-error" role="alert">{error}</div>}
      {message && <div className="rep-alert rep-success" role="status">{message}</div>}

      {!report && (
        <p className="muted-text">
          Select a cutoff and run the report to load scoped team evidence.
        </p>
      )}

      {report && (
        <>
          <p className="muted-text">
            Cutoff: {formatDate(report.cutoff)} · Generated: {formatDate(report.generated_at)}
          </p>

          <h4>SLA performance</h4>
          <div className="manager-metrics">
            {metric('Eligible obligations due', report.sla.denominator)}
            {metric(
              'On-time percentage',
              report.sla.on_time_percentage === null
                ? 'Undefined'
                : `${report.sla.on_time_percentage}%`,
            )}
            {metric('On time', report.sla.on_time)}
            {metric('Late', report.sla.late)}
            {metric('Open breaches', report.sla.open_breaches)}
            {metric('Confirmed outcome basis', report.sla.confirmed_outcome_basis)}
            {metric('Median response (minutes)', report.sla.median_response_minutes ?? '—')}
            {metric('P90 response (minutes)', report.sla.p90_response_minutes ?? '—')}
          </div>
          <p className="muted-text">
            Confirmed responses: {report.sla.confirmed_response_count}.
            Percentage is calculated over confirmed outcomes plus open breaches;
            ambiguous or invalid evidence is not counted as a confirmed outcome.
          </p>

          <h4>Callbacks</h4>
          <div className="manager-metrics">
            {metric('Total callbacks', report.callbacks.total)}
            {metric('Pending callbacks', report.callbacks.pending)}
            {metric('Overdue callbacks', report.callbacks.overdue)}
            {metric('Resolved callbacks', report.callbacks.resolved)}
          </div>

          <h4>Current backlog snapshot</h4>
          <div className="manager-metrics">
            {metric('Open obligations', report.backlog.total_open)}
            {metric('Unassigned', report.backlog.unassigned)}
            {metric('Overdue', report.backlog.overdue)}
            {metric('At risk', report.backlog.at_risk ?? 'Not configured')}
          </div>
          <p className="muted-text">
            Snapshot: {formatDate(report.backlog.snapshot_at)}.
            Historical reconstruction: {report.backlog.historical_reconstruction}.
          </p>

          <h4>Eligibility coverage</h4>
          <div className="manager-metrics">
            {metric('Eligible records', report.coverage.eligible_records)}
            {metric('Excluded records', report.coverage.excluded_records)}
            {metric('Unknown eligibility', report.coverage.unknown_eligibility_records)}
            {metric('Missing clock evidence', report.coverage.missing_clock_records)}
            {metric('Late-recorded responses', report.coverage.late_recorded_response_events)}
          </div>

          {Object.keys(report.coverage.exclusion_reason_counts).length > 0 && (
            <div className="p06-evidence-block">
              <strong>Exclusion reasons</strong>
              <ul>
                {Object.entries(report.coverage.exclusion_reason_counts).map(([reason, count]) => (
                  <li key={reason}>{reason}: {count}</li>
                ))}
              </ul>
            </div>
          )}

          <h4>Obligation drill-down</h4>
          {report.drill_down.length === 0 ? (
            <p className="muted-text">No eligible initial-response obligations were due by this cutoff.</p>
          ) : (
            <div className="p06-table-wrap">
              <table className="p06-report-table">
                <thead>
                  <tr>
                    <th>Obligation</th>
                    <th>Status</th>
                    <th>Due</th>
                    <th>Outcome</th>
                    <th>Response minutes</th>
                    <th>Policy / calendar</th>
                  </tr>
                </thead>
                <tbody>
                  {report.drill_down.map((item) => (
                    <tr key={item.obligation_id}>
                      <td>
                        <strong>{item.obligation_kind}</strong>
                        <span className="p06-id">{item.obligation_id}</span>
                      </td>
                      <td>{item.status}</td>
                      <td>{formatDate(item.due_at)}</td>
                      <td>{item.deadline_state}</td>
                      <td>{item.response_minutes ?? '—'}</td>
                      <td>{item.policy_version ?? '—'} / {item.calendar_version ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="p06-evidence-block">
            <strong>Evidence basis and limitations</strong>
            <p>Policy versions: {report.policy_versions.join(', ') || 'Not available'}</p>
            <p>Calendar versions: {report.calendar_versions.join(', ') || 'Not available'}</p>
            {report.evidence_limitations.length === 0 ? (
              <p>No additional limitations reported.</p>
            ) : (
              <ul>
                {report.evidence_limitations.map((item, index) => (
                  <li key={`${index}-${item}`}>{item}</li>
                ))}
              </ul>
            )}
          </div>
        </>
      )}
    </section>
  )
}

export default P06ReportPanel
