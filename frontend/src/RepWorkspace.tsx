import { useCallback, useRef, useState } from 'react'

type QueueItem = {
  obligation_id: string
  lead_id: string
  external_lead_id: string
  kind: string
  status: string
  due_at: string
  due_state: string
  row_version: number
}

type LeadDetail = {
  lead_id: string
  external_lead_id: string
  lead_context: {
    external_lead_id: string
    source: string
    stage: string
    declared_need: string | null
    last_contact_at: string | null
    contact_available: boolean | null
    pending_follow_up: boolean
    follow_up_due_at: string | null
    received_at: string
    source_occurred_at: string | null
  }
  eligibility: {
    eligible: boolean
    reason_codes: string[]
  }
  recommendation: Record<string, unknown> | null
  obligation: {
    obligation_id: string
    kind: string
    status: string
    due_at: string
    due_state: string
    row_version: number
  }
  action_history: Array<{
    action_event_id: string
    action_type: string
    outcome: string
    channel: string
    occurred_at: string
    recorded_at: string
    row_version: number
  }>
}

const formatDate = (value: string | null | undefined) =>
  value ? new Date(value).toLocaleString() : 'Not recorded'

function RepWorkspace() {
  const actionInFlight = useRef(false)
  const [token, setToken] = useState('')
  const [authenticated, setAuthenticated] = useState(false)
  const [queue, setQueue] = useState<QueueItem[]>([])
  const [selected, setSelected] = useState<LeadDetail | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [actionType, setActionType] = useState<
    'attempt' | 'response' | 'callback' | 'disposition' | 'handoff'
  >('attempt')
  const [outcome, setOutcome] = useState('connected')
  const [channel, setChannel] = useState('phone')
  const [occurredAt, setOccurredAt] = useState('')
  const [callbackAt, setCallbackAt] = useState('')
  const [disposition, setDisposition] = useState('')
  const [qualifiesAsResponse, setQualifiesAsResponse] = useState('true')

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
      const code = typeof detail === 'object' && detail !== null
        ? detail.code
        : null
      const message = typeof detail === 'string'
        ? detail
        : typeof detail?.message === 'string'
          ? detail.message
          : detail
            ? JSON.stringify(detail)
            : 'The request could not be completed.'

      throw new Error(
        `[${response.status}]${code ? ` ${code}` : ''} ${message}`,
      )
    }

    return data
  }, [token])

  const loadQueue = async () => {
    setLoading(true)
    setError('')
    setMessage('')
    try {
      const data = await request('/api/v1/rep/queue')
      setQueue(data)
      setAuthenticated(true)
      setSelected(null)
      setMessage(`Queue loaded: ${data.length} assigned obligation(s).`)
    } catch (err) {
      setAuthenticated(false)
      setError(err instanceof Error ? err.message : 'Unable to load queue.')
    } finally {
      setLoading(false)
    }
  }

  const openLead = async (leadId: string) => {
    setLoading(true)
    setError('')
    setMessage('')
    try {
      const data = await request(`/api/v1/rep/leads/${encodeURIComponent(leadId)}`)
      setSelected(data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load lead.')
    } finally {
      setLoading(false)
    }
  }

  const saveAction = async () => {
    if (!selected || actionInFlight.current) return

    actionInFlight.current = true
    setLoading(true)
    setError('')
    setMessage('')

    const requestBody: Record<string, unknown> = {
      action_type: actionType,
      outcome: outcome.trim(),
      channel: channel.trim(),
      occurred_at: occurredAt ? new Date(occurredAt).toISOString() : new Date().toISOString(),
      expected_row_version: selected.obligation.row_version,
      idempotency_key: crypto.randomUUID(),
    }

    if (actionType === 'callback' || actionType === 'response') {
      if (actionType === 'callback' && !callbackAt) {
        setError('Choose a callback date and time.')
        setLoading(false)
        return
      }
      if (callbackAt && (actionType === 'callback' || qualifiesAsResponse === 'true')) {
        requestBody.callback_at = new Date(callbackAt).toISOString()
      }
    }

    if (actionType === 'disposition') {
      if (!disposition.trim()) {
        setError('Enter a disposition before saving.')
        setLoading(false)
        return
      }
      requestBody.disposition = disposition.trim()
    }

    if (actionType === 'response') {
      requestBody.qualifies_as_response = qualifiesAsResponse === 'true'
    }

    try {
      const result = await request(
        `/api/v1/rep/obligations/${selected.obligation.obligation_id}/actions`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(requestBody),
        },
      )

      const refreshed = await request(
        `/api/v1/rep/leads/${encodeURIComponent(selected.lead_id)}`,
      )
      setSelected(refreshed)
      const refreshedQueue = await request('/api/v1/rep/queue')
      setQueue(refreshedQueue)

      setMessage(
        `Action recorded: ${result.action_type}. Obligation version is now ${result.row_version}.`,
      )
      setCallbackAt('')
      setDisposition('')
    } catch (err) {
      const detail = err instanceof Error ? err.message : 'Unable to save action.'

      if (detail.includes('STALE_UPDATE')) {
        setError(
          `Stale update: ${detail} Refresh the queue, reopen this lead, and review its latest state before retrying.`,
        )
      } else if (detail.startsWith('[409]')) {
        setError(
          `Action conflict: ${detail} Refresh the queue and lead details before trying again. If the conflict remains, contact your administrator.`,
        )
      } else if (detail.startsWith('[403]')) {
        setError(
          `Permission denied: ${detail} Confirm that you are signed in with the correct representative account and that this obligation is assigned to you.`,
        )
      } else if (detail.startsWith('[422]')) {
        setError(
          `Action needs correction: ${detail} Review the action fields and correct the highlighted or invalid information before saving.`,
        )
      } else {
        setError(
          `Unable to save action: ${detail} Check the connection and entered information, then refresh and retry.`,
        )
      }
    } finally {
      actionInFlight.current = false
      setLoading(false)
    }
  }

  return (
    <section className="rep-workspace">
      <div className="rep-heading">
        <div>
          <p className="eyebrow">P04 / REPRESENTATIVE WORKSPACE</p>
          <h2>My Follow-up Queue</h2>
          <p>Review assigned eligible leads and record human actions.</p>
        </div>
        <span className="scenario-count">P04</span>
      </div>

      <div className="rep-auth-panel">
        <label htmlFor="rep-token">API bearer token</label>
        <div className="rep-auth-controls">
          <input
            id="rep-token"
            type="password"
            autoComplete="off"
            value={token}
            onChange={(event) => {
              setToken(event.target.value)
              setAuthenticated(false)
              setQueue([])
              setSelected(null)
            }}
            placeholder="Enter your representative token"
          />
          <button
            type="button"
            onClick={loadQueue}
            disabled={!token.trim() || loading}
          >
            {loading ? 'Loadingâ€¦' : 'Connect & load queue'}
          </button>
          <button
            type="button"
            className="rep-secondary-button"
            onClick={loadQueue}
            disabled={!authenticated || loading}
          >
            Refresh
          </button>
        </div>
        <p className="muted-text">
          Token is held in component memory only and is not saved to browser storage.
        </p>
      </div>

      {error && <div className="rep-alert rep-error" role="alert">{error}</div>}
      {message && <div className="rep-alert rep-success" role="status">{message}</div>}

      {authenticated && (
        <div className="rep-content">
          <div className="rep-queue-panel">
            <div className="rep-subheading">
              <h3>Assigned obligations</h3>
              <span>{queue.length} items</span>
            </div>

            {queue.length === 0 ? (
              <p className="muted-text">
                No assigned eligible obligations are currently available.
              </p>
            ) : (
              <div className="rep-queue-list">
                {queue.map((item) => (
                  <button
                    type="button"
                    className={`rep-queue-item ${
                      selected?.lead_id === item.lead_id ? 'selected' : ''
                    }`}
                    key={item.obligation_id}
                    onClick={() => openLead(item.lead_id)}
                  >
                    <span className="rep-queue-title">
                      {item.external_lead_id}
                    </span>
                    <span>{item.kind} Â· {item.status}</span>
                    <span>Due: {formatDate(item.due_at)}</span>
                    <span className="rep-due-state">{item.due_state}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="rep-detail-panel">
            {!selected ? (
              <div className="rep-empty-detail">
                <h3>Lead context</h3>
                <p>Select an assigned lead to review its evidence and action history.</p>
              </div>
            ) : (
              <>
                <div className="rep-subheading">
                  <div>
                    <p className="eyebrow">LEAD DETAILS</p>
                    <h3>{selected.external_lead_id}</h3>
                  </div>
                  <span className="scenario-count">
                    {selected.obligation.due_state}
                  </span>
                </div>

                <div className="rep-facts">
                  <div><span>Source</span><strong>{selected.lead_context.source}</strong></div>
                  <div><span>Stage</span><strong>{selected.lead_context.stage}</strong></div>
                  <div><span>Need</span><strong>{selected.lead_context.declared_need || 'Not recorded'}</strong></div>
                  <div><span>Contact available</span><strong>{selected.lead_context.contact_available === null ? 'Unknown' : selected.lead_context.contact_available ? 'Yes' : 'No'}</strong></div>
                  <div><span>Eligible</span><strong>{selected.eligibility.eligible ? 'Yes' : 'No'}</strong></div>
                  <div><span>Obligation</span><strong>{selected.obligation.kind} Â· {selected.obligation.status}</strong></div>
                  <div><span>Deadline</span><strong>{formatDate(selected.obligation.due_at)}</strong></div>
                  <div><span>Last contact</span><strong>{formatDate(selected.lead_context.last_contact_at)}</strong></div>
                </div>

                {selected.eligibility.reason_codes.length > 0 && (
                  <p className="muted-text">
                    Eligibility reasons: {selected.eligibility.reason_codes.join(', ')}
                  </p>
                )}

                <h4>Action history</h4>
                {selected.action_history.length === 0 ? (
                  <p className="muted-text">No actions have been recorded.</p>
                ) : (
                  <ol className="rep-history">
                    {selected.action_history.map((action) => (
                      <li key={action.action_event_id}>
                        <strong>{action.action_type}</strong>
                        <span>{action.outcome} Â· {action.channel}</span>
                        <span>{formatDate(action.occurred_at)}</span>
                      </li>
                    ))}
                  </ol>
                )}

                {selected.obligation.status === 'pending' ||
                selected.obligation.status === 'assigned' ||
                selected.obligation.status === 'in_progress' ? (
                  <div className="rep-action-panel">
                    <h4>Record representative action</h4>
                    <p className="muted-text">
                      Current obligation version: {selected.obligation.row_version}
                    </p>

                    <label htmlFor="rep-action-type">Action</label>
                    <select
                      id="rep-action-type"
                      value={actionType}
                      onChange={(event) => setActionType(event.target.value as typeof actionType)}
                    >
                      <option value="attempt">Attempt</option>
                      <option value="response">Response</option>
                      <option value="callback">Schedule callback</option>
                      <option value="disposition">Disposition</option>
                      <option value="handoff">Handoff</option>
                    </select>

                    <label htmlFor="rep-outcome">Outcome</label>
                    <input
                      id="rep-outcome"
                      value={outcome}
                      onChange={(event) => setOutcome(event.target.value)}
                      maxLength={100}
                    />

                    <label htmlFor="rep-channel">Contact channel</label>
                    <select
                      id="rep-channel"
                      value={channel}
                      onChange={(event) => setChannel(event.target.value)}
                    >
                      <option value="phone">Phone</option>
                      <option value="email">Email</option>
                      <option value="in_person">In person</option>
                      <option value="approved_other">Other approved channel</option>
                    </select>

                    <label htmlFor="rep-occurred-at">Action date and time</label>
                    <input
                      id="rep-occurred-at"
                      type="datetime-local"
                      value={occurredAt}
                      onChange={(event) => setOccurredAt(event.target.value)}
                    />

                    {actionType === 'callback' && (
                      <>
                        <label htmlFor="rep-callback-at">Committed callback date and time</label>
                        <input
                          id="rep-callback-at"
                          type="datetime-local"
                          value={callbackAt}
                          onChange={(event) => setCallbackAt(event.target.value)}
                        />
                      </>
                    )}

                    {actionType === 'disposition' && (
                      <>
                        <label htmlFor="rep-disposition">Disposition</label>
                        <input
                          id="rep-disposition"
                          value={disposition}
                          onChange={(event) => setDisposition(event.target.value)}
                          maxLength={100}
                          placeholder="Enter disposition"
                        />
                      </>
                    )}

                    {actionType === 'response' && (
                      <>
                        <label htmlFor="rep-qualifies">Does this qualify as a response?</label>
                        <select
                          id="rep-qualifies"
                          value={qualifiesAsResponse}
                          onChange={(event) => setQualifiesAsResponse(event.target.value)}
                        >
                          <option value="true">Yes — qualifying human response</option>
                          <option value="false">No — does not qualify</option>
                        </select>
                        {qualifiesAsResponse === 'true' && (
                          <>
                            <label htmlFor="rep-response-callback-at">
                              Schedule a follow-up callback (optional)
                            </label>
                            <input
                              id="rep-response-callback-at"
                              type="datetime-local"
                              value={callbackAt}
                              onChange={(event) => setCallbackAt(event.target.value)}
                            />
                          </>
                        )}
                      </>
                    )}

                    <button
                      type="button"
                      onClick={saveAction}
                      disabled={
                        loading ||
                        !outcome.trim() ||
                        !channel.trim() ||
                        !occurredAt ||
                        (actionType === 'callback' && !callbackAt) ||
                        (actionType === 'disposition' && !disposition.trim())
                      }
                    >
                      {loading ? 'Saving…' : 'Save action'}
                    </button>
                    <p className="muted-text">
                      A save uses the displayed obligation version. If another update
                      has changed it, the server will reject this save and require a refresh.
                    </p>
                  </div>
                ) : (
                  <p className="muted-text" role="status">
                    {selected.obligation.status === 'held'
                      ? 'This obligation is on hold. No representative action can be recorded until an authorized user releases the hold.'
                      : `This obligation is ${selected.obligation.status}. No further actions can be recorded.`}
                  </p>
                )}
              </>
            )}
          </div>
        </div>
      )}
    </section>
  )
}

export default RepWorkspace
