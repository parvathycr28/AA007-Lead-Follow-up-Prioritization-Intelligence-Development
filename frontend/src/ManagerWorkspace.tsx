import { useCallback, useState } from 'react'
import P06ReportPanel from './P06ReportPanel'

type QueueItem = {
  obligation_id: string
  lead_id: string
  external_lead_id: string
  kind: string
  status: string
  assigned_user_id: string | null
  assigned_username: string | null
  due_at: string
  due_state: string
  row_version: number
}

type Representative = {
  user_id: string
  username: string
}

type Escalation = {
  id: string
  obligation_id: string
  obligation_revision: number
  level: string
  status: string
  recipient_user_id: string
  created_at: string
  delivered_at: string | null
}

const formatDate = (value: string) => new Date(value).toLocaleString()

function ManagerWorkspace() {
  const [token, setToken] = useState('')
  const [authenticated, setAuthenticated] = useState(false)
  const [unassigned, setUnassigned] = useState<QueueItem[]>([])
  const [overdue, setOverdue] = useState<QueueItem[]>([])
  const [representatives, setRepresentatives] = useState<Representative[]>([])
  const [escalations, setEscalations] = useState<Escalation[]>([])
  const [selectedRep, setSelectedRep] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const request = useCallback(async (path: string, options: RequestInit = {}) => {
    const response = await fetch(path, {
      ...options,
      headers: {
        Authorization: `Bearer ${token}`,
        ...(options.headers || {}),
      },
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
  }, [token])

  const refresh = async () => {
    const [unassignedData, overdueData, repsData, alertsData] =
      await Promise.all([
        request('/api/v1/manager/queues/unassigned'),
        request('/api/v1/manager/queues/overdue'),
        request('/api/v1/manager/team-representatives'),
        request('/api/v1/manager/escalations'),
      ])

    setUnassigned(unassignedData)
    setOverdue(overdueData)
    setRepresentatives(repsData)
    setEscalations(alertsData)
    setAuthenticated(true)

  }

  const connect = async () => {
    setLoading(true)
    setError('')
    setMessage('')
    try {
      await refresh()
      setMessage('Manager workspace connected. Team queues refreshed.')
    } catch (err) {
      setAuthenticated(false)
      setError(err instanceof Error ? err.message : 'Unable to connect.')
    } finally {
      setLoading(false)
    }
  }

  const reassign = async (item: QueueItem) => {
    const recipient = selectedRep[item.obligation_id]
    if (!recipient) {
      setError('Select a representative before reassigning.')
      return
    }

    setLoading(true)
    setError('')
    setMessage('')
    try {
      await request(
        `/api/v1/manager/obligations/${item.obligation_id}/reassign`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            assigned_user_id: recipient,
            expected_row_version: item.row_version,
            idempotency_key: crypto.randomUUID(),
          }),
        },
      )
      await refresh()
      setMessage(`Ownership updated for ${item.external_lead_id}. Its original deadline was preserved.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Reassignment failed.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="manager-workspace">
      <div className="manager-heading">
        <div>
          <p className="eyebrow">P05 / MANAGER WORKSPACE</p>
          <h2>Team Ownership & Escalations</h2>
          <p>Monitor unassigned and overdue obligations, manage ownership, and review durable escalation alerts.</p>
        </div>
        <span className="scenario-count">P05</span>
      </div>

      <div className="manager-auth-panel">
        <label htmlFor="manager-token">Manager API bearer token</label>
        <div className="manager-auth-controls">
          <input
            id="manager-token"
            type="password"
            autoComplete="off"
            value={token}
            onChange={(event) => {
              setToken(event.target.value)
              setAuthenticated(false)
              setUnassigned([])
              setOverdue([])
              setEscalations([])
            }}
            placeholder="Enter your manager token"
          />
          <button type="button" onClick={connect} disabled={!token.trim() || loading}>
            {loading ? 'Loading…' : 'Connect & load workspace'}
          </button>
          <button type="button" className="rep-secondary-button" onClick={connect} disabled={!authenticated || loading}>
            Refresh
          </button>
        </div>
        <p className="muted-text">Token is held in component memory only and is not saved to browser storage.</p>
      </div>

      {error && <div className="rep-alert rep-error" role="alert">{error}</div>}
      {message && <div className="rep-alert rep-success" role="status">{message}</div>}

      {authenticated && (
        <>
          <P06ReportPanel token={token} />

          <div className="manager-metrics">
            <div><span>Unassigned</span><strong>{unassigned.length}</strong></div>
            <div><span>Overdue</span><strong>{overdue.length}</strong></div>
            <div><span>Team representatives</span><strong>{representatives.length}</strong></div>
            <div><span>Escalation alerts</span><strong>{escalations.length}</strong></div>
          </div>

          <div className="manager-queues">
            <section className="manager-panel">
              <h3>Unassigned obligations</h3>
              {unassigned.length === 0 ? (
                <p className="muted-text">No unassigned active obligations.</p>
              ) : unassigned.map((item) => (
                <article className="manager-obligation" key={item.obligation_id}>
                  <strong>{item.external_lead_id}</strong>
                  <span>{item.kind} · {item.status}</span>
                  <span>Due: {formatDate(item.due_at)}</span>
                  <span>Version: {item.row_version}</span>
                  <div className="manager-action-row">
                    <select
                      aria-label={`Representative for ${item.external_lead_id}`}
                      value={selectedRep[item.obligation_id] || ''}
                      onChange={(event) => setSelectedRep((old) => ({ ...old, [item.obligation_id]: event.target.value }))}
                    >
                      <option value="">Select representative</option>
                      {representatives.map((rep) => <option key={rep.user_id} value={rep.user_id}>{rep.username}</option>)}
                    </select>
                    <button type="button" disabled={loading || !selectedRep[item.obligation_id]} onClick={() => reassign(item)}>
                      Reassign
                    </button>
                  </div>
                </article>
              ))}
            </section>

            <section className="manager-panel">
              <h3>Overdue obligations</h3>
              {overdue.length === 0 ? (
                <p className="muted-text">No overdue active obligations.</p>
              ) : overdue.map((item) => (
                <article className="manager-obligation" key={item.obligation_id}>
                  <strong>{item.external_lead_id}</strong>
                  <span>{item.kind} · {item.status}</span>
                  <span>Due: {formatDate(item.due_at)}</span>
                  <span>Owner: {item.assigned_username || 'Unassigned'}</span>
                  <span>Version: {item.row_version}</span>
                  <div className="manager-action-row">
                    <select
                      aria-label={`New representative for ${item.external_lead_id}`}
                      value={selectedRep[item.obligation_id] || ''}
                      onChange={(event) => setSelectedRep((old) => ({ ...old, [item.obligation_id]: event.target.value }))}
                    >
                      <option value="">Select representative</option>
                      {representatives.map((rep) => <option key={rep.user_id} value={rep.user_id}>{rep.username}</option>)}
                    </select>
                    <button type="button" disabled={loading || !selectedRep[item.obligation_id]} onClick={() => reassign(item)}>
                      Reassign
                    </button>
                  </div>
                </article>
              ))}
            </section>
          </div>

          <section className="manager-panel">
            <h3>Escalation creation unavailable</h3>
            <p className="muted-text">
              New escalation alerts are disabled until the customer approves
              escalation levels, thresholds, and recipient-routing rules.
              Existing team escalation alerts remain available below.
            </p>
          </section>

          <section className="manager-panel">
            <h3>Team escalation alerts</h3>
            {escalations.length === 0 ? (
              <p className="muted-text">No escalation alerts recorded.</p>
            ) : (
              <div className="manager-alert-list">
                {escalations.map((alert) => (
                  <article className="manager-obligation" key={alert.id}>
                    <strong>{alert.level}</strong>
                    <span>Obligation: {alert.obligation_id}</span>
                    <span>Revision: {alert.obligation_revision}</span>
                    <span>Status: {alert.status}</span>
                    <span>Created: {formatDate(alert.created_at)}</span>
                    <span>Recipient: {alert.recipient_user_id}</span>
                  </article>
                ))}
              </div>
            )}
          </section>

          <div className="manager-policy-notice" role="note">
            <strong>Pending customer policy decisions</strong>
            <p>Permitted deferral durations and limits, escalation thresholds, and escalation recipient-routing rules have not yet been approved. Automated policy-driven actions remain inactive. No deferral action is exposed until its limits are governed.</p>
          </div>
        </>
      )}
    </section>
  )
}

export default ManagerWorkspace
