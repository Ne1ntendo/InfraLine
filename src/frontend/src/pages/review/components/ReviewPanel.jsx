import { useId, useRef, useState } from 'react'
import { approveReport, rejectReport } from '../../../api/moderation'
import { AssignDialog } from '../../../components/assign/AssignDialog'
import { Avatar } from '../../../components/common/Avatar'
import buttons from '../../../components/common/buttons.module.css'
import { FieldError } from '../../../components/common/FieldError'
import fields from '../../../components/common/fields.module.css'
import { SectionTitle } from '../../../components/report/SectionTitle'
import { PRIORITIES } from '../../../constants/domain'
import { RejectForm } from './RejectForm'
import styles from './ReviewPanel.module.css'

/**
 * Right column: priority, technicians, approve or reject. An edited report starts
 * with its current priority, technicians and notes.
 * @param {string} [props.currentNotes]  notes of the existing work order
 * @param {(message: string) => void} props.onApproved
 * @param {(message: string) => void} props.onDone  it was rejected, or someone else reviewed it
 */
export function ReviewPanel({ report, currentNotes, onApproved, onDone }) {
  const [priority, setPriority] = useState(report.priority ?? '')
  const [technicians, setTechnicians] = useState(report.technicians)
  const [notes, setNotes] = useState(undefined) // undefined = not touched
  const [assigning, setAssigning] = useState(false)
  const [rejecting, setRejecting] = useState(false)
  const [sending, setSending] = useState(null) // 'approve' | 'reject'
  const [errors, setErrors] = useState({})
  const assignRef = useRef(null)
  const id = useId()

  const { isEdited } = report

  const send = async (action, call, onSuccess, failureText) => {
    setSending(action)
    setErrors({})
    try {
      await call()
    } catch (failure) {
      if (failure.status === 409) {
        onDone(failure.message) // another administrator was faster
        return
      }
      setErrors(
        failure.code === 'validation_error' ? failure.fields : { nonFieldErrors: [failureText] },
      )
      setSending(null)
      return
    }
    onSuccess()
  }

  const approve = () =>
    send(
      'approve',
      () =>
        approveReport(report.id, {
          priority,
          technicianIds: technicians.map((technician) => technician.id),
          notes,
        }),
      () => onApproved(isEdited ? 'Edit approved.' : 'Report approved.'),
      'The report could not be approved. Please try again.',
    )

  const reject = (reason) =>
    send(
      'reject',
      () => rejectReport(report.id, reason),
      () =>
        onDone(
          isEdited ? 'Edit rejected. The old version is back on the forum.' : 'Report rejected.',
        ),
      'The report could not be rejected. Please try again.',
    )

  const removeTechnician = (technicianId) => {
    setTechnicians(technicians.filter((technician) => technician.id !== technicianId))
    assignRef.current.focus() // the × that had the focus is gone
  }

  return (
    <aside className={styles.panel} aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>Review</h2>

      <section>
        <SectionTitle as="h3">
          <label htmlFor={`${id}-priority`}>1 · Set priority *</label>
        </SectionTitle>
        <select
          id={`${id}-priority`}
          className={fields.control}
          value={priority}
          onChange={(e) => setPriority(e.target.value)}
          disabled={sending !== null}
          aria-required="true"
          aria-describedby={`${id}-priority-error`}
        >
          <option value="" disabled>
            Select priority
          </option>
          {PRIORITIES.map((value) => (
            <option key={value}>{value}</option>
          ))}
        </select>
        <p className={fields.hint}>{PRIORITIES.join(' · ')}</p>
        <FieldError id={`${id}-priority-error`} messages={errors.priority} />
      </section>

      <section>
        <SectionTitle as="h3">2 · Technician(s) *</SectionTitle>
        {technicians.length > 0 && (
          <ul className={styles.technicians} aria-label="Chosen technicians">
            {technicians.map((technician) => (
              <li key={technician.id}>
                <Avatar user={technician} size={26} />
                <span>{technician.fullName}</span>
                <button
                  type="button"
                  onClick={() => removeTechnician(technician.id)}
                  disabled={sending !== null}
                  aria-label={`Remove ${technician.fullName}`}
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        )}
        <button
          type="button"
          ref={assignRef}
          className={`${buttons.secondary} ${styles.wideButton}`}
          onClick={() => setAssigning(true)}
          disabled={sending !== null}
        >
          + Assign technician(s)
        </button>
        <FieldError messages={errors.technicianIds} />
        <FieldError messages={errors.notes} />
      </section>

      <section>
        <button
          type="button"
          className={`${buttons.primary} ${styles.wideButton}`}
          onClick={approve}
          disabled={!priority || technicians.length === 0 || sending !== null}
          aria-describedby={`${id}-approve-hint`}
        >
          {sending === 'approve' ? 'Approving…' : 'Approve & send work order'}
        </button>
        <p id={`${id}-approve-hint`} className={fields.hint}>
          Needs a priority and at least one technician.
        </p>
        <button
          type="button"
          className={`${buttons.secondary} ${styles.wideButton} ${styles.reject}`}
          onClick={() => setRejecting(!rejecting)}
          disabled={sending !== null}
          aria-expanded={rejecting}
        >
          Reject
        </button>
        <div role="alert">
          <FieldError messages={errors.nonFieldErrors} />
        </div>
        {rejecting && (
          <RejectForm
            sending={sending === 'reject'}
            disabled={sending !== null}
            serverError={errors.reason}
            onReject={reject}
          />
        )}
      </section>

      {assigning && (
        <AssignDialog
          report={report.pendingRevision ?? report}
          technicians={technicians}
          notes={notes ?? currentNotes}
          onAssign={(result) => {
            setTechnicians(result.technicians)
            setNotes(result.notes)
            setErrors({})
            setAssigning(false)
          }}
          onClose={() => setAssigning(false)}
        />
      )}
    </aside>
  )
}
