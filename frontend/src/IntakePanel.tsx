
import { useState } from 'react'
import Papa from 'papaparse'

type IntakeRowInput = {
  source: string
  external_record_id: string
  source_revision: string
  values: Record<string, unknown>
}

type IntakeRowResult = {
  id: string
  row_number: number
  status: string
  validation_errors?: string[]
  row_version?: number
  lead_id?: string | null
}

type ReviewRow = {
  id: string
  batch_id: string
  row_number: number
  source: string
  external_record_id: string
  source_revision: string
  status: string
  row_version: number
  requested_values: Record<string, unknown>
  validation_errors: string[]
}

type BatchResult = {
  id: string
  status: string
  row_count: number
  rows: IntakeRowResult[]
}

const API_BASE = '/api/v1/intake-batches'

function formatValidationError(error: unknown): string {
  if (typeof error === 'string') return error

  if (error && typeof error === 'object') {
    const item = error as Record<string, unknown>
    const field = typeof item.field === 'string' ? item.field : ''
    const message = typeof item.message === 'string' ? item.message : ''
    const code = typeof item.code === 'string' ? item.code : ''
    const detail = [field, message].filter(Boolean).join(': ')
    return detail || code || JSON.stringify(item)
  }

  return String(error)
}


const OPTIONAL_FIELDS = [
  'declared_need',
  'last_contact_at',
  'contact_available',
  'pending_follow_up',
  'follow_up_due_at',
  'received_at',
  'source_occurred_at',
]

function parseBoolean(value: unknown): unknown {
  if (typeof value !== 'string') return value
  const normalized = value.trim().toLowerCase()
  if (normalized === '') return undefined
  if (normalized === 'true') return true
  if (normalized === 'false') return false
  return value
}

function cleanValues(input: Record<string, unknown>) {
  const values: Record<string, unknown> = {}

  for (const [key, rawValue] of Object.entries(input)) {
    if (rawValue === undefined || rawValue === null) continue

    if (typeof rawValue === 'string' && rawValue.trim() === '') {
      continue
    }

    values[key] =
      key === 'contact_available' || key === 'pending_follow_up'
        ? parseBoolean(rawValue)
        : typeof rawValue === 'string'
          ? rawValue.trim()
          : rawValue
  }

  return values
}

function makeIdempotencyKey() {
  return crypto.randomUUID()
}

function getErrorMessage(data: unknown): string {
  if (typeof data === 'string') return data

  if (data && typeof data === 'object' && 'detail' in data) {
    const detail = (data as { detail: unknown }).detail

    if (typeof detail === 'string') return detail
    return JSON.stringify(detail)
  }

  return 'The request could not be completed.'
}

export default function IntakePanel() {
  const [token, setToken] = useState('')
  const [source, setSource] = useState('manual')
  const [externalRecordId, setExternalRecordId] = useState('')
  const [sourceRevision, setSourceRevision] = useState('1')
  const [leadId, setLeadId] = useState('')
  const [contactName, setContactName] = useState('')
  const [contactEmail, setContactEmail] = useState('')
  const [stage, setStage] = useState('new')
  const [declaredNeed, setDeclaredNeed] = useState('')
  const [lastContactAt, setLastContactAt] = useState('')
  const [contactAvailable, setContactAvailable] = useState('')
  const [pendingFollowUp, setPendingFollowUp] = useState('')
  const [followUpDueAt, setFollowUpDueAt] = useState('')

  const [csvRows, setCsvRows] = useState<IntakeRowInput[]>([])
  const [csvFilename, setCsvFilename] = useState('')
  const [batch, setBatch] = useState<BatchResult | null>(null)
  const [reviewRows, setReviewRows] = useState<ReviewRow[]>([])
  const [correctionRowId, setCorrectionRowId] = useState('')
  const [correctionJson, setCorrectionJson] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function apiRequest(
    path: string,
    method = 'GET',
    body?: unknown,
  ): Promise<Record<string, unknown>> {
    const response = await fetch(path, {
      method,
      headers: {
        Authorization: `Bearer ${token.trim()}`,
        ...(body ? { 'Content-Type': 'application/json' } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
    })

    const data = await response.json().catch(() => ({}))

    if (!response.ok) {
      throw new Error(getErrorMessage(data))
    }

    return data as Record<string, unknown>
  }

  function buildManualRow(): IntakeRowInput {
    const values = cleanValues({
      lead_id: leadId,
      contact_name: contactName,
      contact_email: contactEmail,
      source,
      stage,
      declared_need: declaredNeed,
      last_contact_at: lastContactAt,
      contact_available: contactAvailable,
      pending_follow_up: pendingFollowUp,
      follow_up_due_at: followUpDueAt,
    })

    return {
      source: source.trim(),
      external_record_id: externalRecordId.trim(),
      source_revision: sourceRevision.trim(),
      values,
    }
  }

  async function stageRows(
    rows: IntakeRowInput[],
    intakeType: 'manual' | 'csv',
    filename?: string,
  ) {
    if (!token.trim()) {
      setError('Enter an authorized staff bearer token first.')
      return
    }

    if (rows.length === 0) {
      setError('There are no rows to stage.')
      return
    }

    setBusy(true)
    setError('')
    setMessage('')
    setBatch(null)

    try {
      const result = await apiRequest(API_BASE, 'POST', {
        intake_type: intakeType,
        idempotency_key: makeIdempotencyKey(),
        source: intakeType === 'manual' ? rows[0].source : 'csv-import',
        filename: filename || undefined,
        rows,
      })

      setBatch({
        id: String(result.batch_id ?? ''),
        status: String(result.status ?? ''),
        row_count: Number(result.row_count ?? 0),
        rows: Array.isArray(result.rows)
          ? result.rows.map((item) => {
              const row = item as Record<string, unknown>
              return {
                id: String(row.row_id ?? ''),
                row_number: Number(row.row_number ?? 0),
                status: String(row.status ?? ''),
                validation_errors: Array.isArray(row.validation_errors)
                  ? row.validation_errors.map(formatValidationError)
                  : [],
                row_version: Number(row.row_version ?? 1),
                lead_id: row.lead_id ? String(row.lead_id) : null,
              }
            })
          : [],
      })
      setMessage(
        `Batch staged. Review the row statuses and validation results below.`,
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to stage intake.')
    } finally {
      setBusy(false)
    }
  }

  async function handleManualSubmit() {
    const row = buildManualRow()

    if (!row.source || !row.external_record_id || !row.source_revision) {
      setError('Source, external record ID, and source revision are required.')
      return
    }

    await stageRows([row], 'manual')
  }

  function handleCsvFile(file?: File) {
    if (!file) return

    setError('')
    setMessage('')
    setBatch(null)
    setCsvFilename(file.name)

    Papa.parse<Record<string, string>>(file, {
      header: true,
      skipEmptyLines: 'greedy',
      transformHeader: (header) => header.trim(),
      complete: (results) => {
        if (results.errors.length > 0) {
          setError(
            `CSV parsing issue: ${results.errors[0].message}`,
          )
        }

        const parsedRows: IntakeRowInput[] = results.data.map((record) => {
          const values: Record<string, unknown> = {
            lead_id: record.lead_id,
            contact_name: record.contact_name,
            contact_email: record.contact_email,
            source: record.source,
            stage: record.stage,
          }

          for (const field of OPTIONAL_FIELDS) {
            if (record[field] !== undefined && record[field] !== '') {
              values[field] = record[field]
            }
          }

          return {
            source: record.source?.trim() || '',
            external_record_id: record.external_record_id?.trim() || '',
            source_revision: record.source_revision?.trim() || '',
            values: cleanValues(values),
          }
        })

        setCsvRows(parsedRows)
        setMessage(
          `Loaded ${parsedRows.length} CSV row(s). Review the preview before staging.`,
        )
      },
      error: (parseError) => {
        setError(parseError.message)
      },
    })
  }

  async function processBatch() {
    if (!batch?.id) return

    setBusy(true)
    setError('')
    setMessage('')

    try {
      const result = await apiRequest(
        `${API_BASE}/${batch.id}/process`,
        'POST',
        {},
      )

      setBatch((current) =>
        current
          ? {
              ...current,
              status: String(result.status ?? current.status),
              id: String(result.batch_id ?? current.id),
              rows: Array.isArray(result.rows)
                ? result.rows.map((item) => {
                    const row = item as Record<string, unknown>
                    return {
                      id: String(row.row_id ?? ''),
                      row_number: Number(row.row_number ?? 0),
                      status: String(row.status ?? ''),
                      validation_errors: Array.isArray(row.validation_errors)
                        ? row.validation_errors.map(formatValidationError)
                        : [],
                      lead_id: row.lead_id ? String(row.lead_id) : null,
                    }
                  })
                : current.rows,
            }
          : current,
      )

      setMessage('Batch processing finished. Check each row status below.')
      await loadReviewQueue()
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to process this batch.',
      )
    } finally {
      setBusy(false)
    }
  }

  async function loadReviewQueue() {
    if (!token.trim()) {
      setError('Enter an authorized staff bearer token first.')
      return
    }

    setBusy(true)
    setError('')

    try {
      const result = await apiRequest(`${API_BASE}/review-queue`)
      setReviewRows(
        Array.isArray(result.rows)
          ? result.rows.map((item) => {
              const row = item as Record<string, unknown>
              return {
                id: String(row.row_id ?? ''),
                batch_id: String(row.batch_id ?? ''),
                row_number: Number(row.row_number ?? 0),
                source: String(row.source ?? ''),
                external_record_id: String(row.external_record_id ?? ''),
                source_revision: String(row.source_revision ?? ''),
                status: String(row.status ?? ''),
                row_version: Number(row.row_version ?? 1),
                requested_values: (row.requested_values ?? {}) as Record<string, unknown>,
                validation_errors: Array.isArray(row.validation_errors)
                  ? row.validation_errors.map(formatValidationError)
                  : [],
              }
            })
          : [],
      )
      setMessage('Review queue refreshed.')
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to load review queue.',
      )
    } finally {
      setBusy(false)
    }
  }

  function beginCorrection(row: ReviewRow) {
    setCorrectionRowId(row.id)
    setCorrectionJson(JSON.stringify(row.requested_values, null, 2))
    setError('')
    setMessage(
      'Edit the values for this invalid row. The original row will remain unchanged.',
    )
  }

  async function submitCorrection(row: ReviewRow) {
    let correctedValues: Record<string, unknown>

    try {
      const parsed: unknown = JSON.parse(correctionJson)

      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
        throw new Error('Correction must be a JSON object.')
      }

      correctedValues = cleanValues(parsed as Record<string, unknown>)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Enter valid JSON for the correction.',
      )
      return
    }

    setBusy(true)
    setError('')
    setMessage('')

    try {
      const result = await apiRequest(
        `${API_BASE}/rows/${row.id}/corrections`,
        'POST',
        {
          idempotency_key: makeIdempotencyKey(),
          expected_row_version: row.row_version,
          corrected_values: correctedValues,
        },
      )

      setMessage(
        `Correction recorded. Original row: ${String(
          result.original_row_id,
        )}. Corrected row: ${String(result.corrected_row_id)}. The corrected row must be processed separately.`,
      )

      setCorrectionRowId('')
      setCorrectionJson('')
      await loadReviewQueue()
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to submit correction.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="scenario-panel intake-panel">
      <div className="intake-heading">
        <div>
          <h2>Manual &amp; CSV Lead Intake</h2>
          <p>
            Stage incoming lead records, validate them, process accepted rows,
            and review records requiring attention.
          </p>
        </div>
      </div>

      <div className="intake-token">
        <label htmlFor="intake-token">Authorized staff bearer token</label>
        <input
          id="intake-token"
          type="password"
          value={token}
          onChange={(event) => setToken(event.target.value)}
          placeholder="Paste your pre-provisioned API token"
          autoComplete="off"
        />
        <small>
          The token is kept only in this component's memory and is not saved
          in browser storage.
        </small>
      </div>

      {error && <div className="error-message">{error}</div>}
      {message && <div className="validation-message">{message}</div>}

      <div className="intake-section">
        <h3>1. Manual lead entry</h3>
        <p>
          Enter the stable source identity and the lead information. Required
          fields are validated by the backend during staging.
        </p>

        <div className="intake-grid">
          <label>
            Source
            <input
              value={source}
              onChange={(event) => setSource(event.target.value)}
              placeholder="website"
            />
          </label>

          <label>
            External record ID
            <input
              value={externalRecordId}
              onChange={(event) => setExternalRecordId(event.target.value)}
              placeholder="WEB-1001"
            />
          </label>

          <label>
            Source revision
            <input
              value={sourceRevision}
              onChange={(event) => setSourceRevision(event.target.value)}
              placeholder="1"
            />
          </label>

          <label>
            Lead ID
            <input
              value={leadId}
              onChange={(event) => setLeadId(event.target.value)}
              placeholder="LEAD-1001"
            />
          </label>

          <label>
            Contact name
            <input
              value={contactName}
              onChange={(event) => setContactName(event.target.value)}
              placeholder="Alex Morgan"
            />
          </label>

          <label>
            Contact email
            <input
              type="email"
              value={contactEmail}
              onChange={(event) => setContactEmail(event.target.value)}
              placeholder="alex@example.com"
            />
          </label>

          <label>
            Stage
            <input
              value={stage}
              onChange={(event) => setStage(event.target.value)}
              placeholder="new"
            />
          </label>

          <label>
            Declared need
            <input
              value={declaredNeed}
              onChange={(event) => setDeclaredNeed(event.target.value)}
              placeholder="Optional"
            />
          </label>

          <label>
            Last contact at (ISO date/time)
            <input
              value={lastContactAt}
              onChange={(event) => setLastContactAt(event.target.value)}
              placeholder="2026-12-14T10:00:00Z"
            />
          </label>

          <label>
            Contact available
            <select
              value={contactAvailable}
              onChange={(event) => setContactAvailable(event.target.value)}
            >
              <option value="">Not supplied</option>
              <option value="true">True</option>
              <option value="false">False</option>
            </select>
          </label>

          <label>
            Pending follow-up
            <select
              value={pendingFollowUp}
              onChange={(event) => setPendingFollowUp(event.target.value)}
            >
              <option value="">Not supplied</option>
              <option value="true">True</option>
              <option value="false">False</option>
            </select>
          </label>

          <label>
            Follow-up due at (ISO date/time)
            <input
              value={followUpDueAt}
              onChange={(event) => setFollowUpDueAt(event.target.value)}
              placeholder="2026-12-15T10:00:00Z"
            />
          </label>
        </div>

        <button
          className="run-button"
          type="button"
          onClick={handleManualSubmit}
          disabled={busy}
        >
          {busy ? 'Please wait...' : 'Stage manual lead'}
        </button>
      </div>

      <div className="intake-section">
        <h3>2. CSV import</h3>
        <p>
          CSV headers must use these exact names:
        </p>
        <code className="intake-headers">
          source, external_record_id, source_revision, lead_id, contact_name,
          contact_email, stage, declared_need, last_contact_at,
          contact_available, pending_follow_up, follow_up_due_at, received_at,
          source_occurred_at
        </code>

        <label className="intake-file-label">
          Select CSV file
          <input
            type="file"
            accept=".csv,text/csv"
            onChange={(event) => handleCsvFile(event.target.files?.[0])}
          />
        </label>

        {csvFilename && (
          <p>
            Selected file: <strong>{csvFilename}</strong>
          </p>
        )}

        {csvRows.length > 0 && (
          <>
            <h4>CSV preview ({csvRows.length} rows)</h4>
            <div className="intake-table-wrap">
              <table className="intake-table">
                <thead>
                  <tr>
                    <th>Row</th>
                    <th>Source</th>
                    <th>External ID</th>
                    <th>Revision</th>
                    <th>Lead ID</th>
                    <th>Contact</th>
                    <th>Email</th>
                  </tr>
                </thead>
                <tbody>
                  {csvRows.slice(0, 20).map((row, index) => (
                    <tr key={`${row.external_record_id}-${index}`}>
                      <td>{index + 1}</td>
                      <td>{row.source || '—'}</td>
                      <td>{row.external_record_id || '—'}</td>
                      <td>{row.source_revision || '—'}</td>
                      <td>{String(row.values.lead_id ?? '—')}</td>
                      <td>{String(row.values.contact_name ?? '—')}</td>
                      <td>{String(row.values.contact_email ?? '—')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {csvRows.length > 20 && (
                <small>Showing the first 20 rows in the preview.</small>
              )}
            </div>

            <button
              className="run-button"
              type="button"
              onClick={() => stageRows(csvRows, 'csv', csvFilename)}
              disabled={busy}
            >
              {busy ? 'Please wait...' : 'Stage CSV batch'}
            </button>
          </>
        )}
      </div>

      {batch && (
        <div className="intake-section">
          <h3>3. Staged batch results</h3>
          <p>
            <strong>Batch ID:</strong> {batch.id}
          </p>
          <p>
            <strong>Status:</strong> {batch.status}
          </p>
          <p>
            <strong>Rows:</strong> {batch.rows?.length ?? batch.row_count}
          </p>

          <div className="intake-table-wrap">
            <table className="intake-table">
              <thead>
                <tr>
                  <th>Row</th>
                  <th>Status</th>
                  <th>Row ID</th>
                  <th>Validation errors</th>
                </tr>
              </thead>
              <tbody>
                {(batch.rows ?? []).map((row) => (
                  <tr key={row.id}>
                    <td>{row.row_number}</td>
                    <td>{row.status}</td>
                    <td>{row.id}</td>
                    <td>{row.validation_errors?.join('; ') || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <button
            className="run-button"
            type="button"
            onClick={processBatch}
            disabled={busy || !batch.id}
          >
            Process staged rows
          </button>
        </div>
      )}

      <div className="intake-section">
        <h3>4. Review queue</h3>
        <p>
          Review rows flagged for identity or source conflicts. Rows requiring
          identity resolution are not automatically merged or overwritten.
        </p>

        <button
          className="run-button"
          type="button"
          onClick={loadReviewQueue}
          disabled={busy}
        >
          Refresh review queue
        </button>

        {reviewRows.length === 0 ? (
          <p>No review rows are currently displayed.</p>
        ) : (
          <div className="intake-table-wrap">
            <table className="intake-table">
              <thead>
                <tr>
                  <th>Row</th>
                  <th>Source</th>
                  <th>External ID</th>
                  <th>Revision</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {reviewRows.map((row) => (
                  <tr key={row.id}>
                    <td>{row.row_number}</td>
                    <td>{row.source}</td>
                    <td>{row.external_record_id}</td>
                    <td>{row.source_revision}</td>
                    <td>{row.status}</td>
                    <td>
                      {row.status === 'invalid' ? (
                        <button
                          type="button"
                          onClick={() => beginCorrection(row)}
                        >
                          Correct invalid row
                        </button>
                      ) : (
                        'Identity review required'
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {correctionRowId && (
          <div className="intake-correction">
            <h4>Correct invalid row</h4>
            <p>
              The correction creates a linked row. It does not overwrite the
              original row.
            </p>
            <textarea
              rows={12}
              value={correctionJson}
              onChange={(event) => setCorrectionJson(event.target.value)}
              spellCheck={false}
            />
            <div className="intake-actions">
              <button
                className="run-button"
                type="button"
                onClick={() => {
                  const row = reviewRows.find(
                    (item) => item.id === correctionRowId,
                  )
                  if (row) void submitCorrection(row)
                }}
                disabled={busy}
              >
                Submit correction
              </button>
              <button
                type="button"
                onClick={() => {
                  setCorrectionRowId('')
                  setCorrectionJson('')
                }}
                disabled={busy}
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </div>
    </section>
  )
}