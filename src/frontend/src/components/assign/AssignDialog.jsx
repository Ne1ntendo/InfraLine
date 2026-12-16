import { useId, useLayoutEffect, useRef, useState } from 'react'
import { getTechnicians } from '../../api/users'
import { useAsyncData } from '../../hooks/useAsyncData'
import buttons from '../common/buttons.module.css'
import { FieldError } from '../common/FieldError'
import fields from '../common/fields.module.css'
import styles from './AssignDialog.module.css'

const NOTES_MAX = 500

/**
 * S07 – Assign work order (pop-up, PA3 §6.2.4). Opens when it is rendered.
 * @param {{title: string, location: object}} props.report
 * @param {{id: number, fullName: string}[]} props.technicians  already chosen ones
 * @param {string} [props.notes]  current notes
 * @param {(result: {technicians: object[], notes: string}) => Promise<void>|void} props.onAssign
 *   closing the pop-up afterwards is up to the caller; a rejected promise shows its errors
 */
export function AssignDialog({ report, technicians, notes: currentNotes, onAssign, onClose }) {
  const { data: allTechnicians, error: loadError, reload } = useAsyncData(getTechnicians)
  const [chosen, setChosen] = useState(technicians)
  const [notes, setNotes] = useState(currentNotes ?? '')
  const [errors, setErrors] = useState({})
  const [sending, setSending] = useState(false)

  const dialogRef = useRef(null)
  const selectRef = useRef(null)
  const notesRef = useRef(null)
  const id = useId()

  // Layout effect: closing before the element is removed gives the focus back.
  useLayoutEffect(() => {
    const dialog = dialogRef.current
    if (!dialog.open) dialog.showModal() // also handles Esc and keeps the focus inside
    return () => dialog.close()
  }, [])

  const close = () => {
    if (!sending) onClose()
  }

  const add = (technicianId) => {
    const technician = allTechnicians.find((item) => item.id === technicianId)
    if (technician) setChosen([...chosen, { id: technician.id, fullName: technician.fullName }])
    setErrors({ ...errors, technicianIds: undefined })
  }

  const remove = (technicianId) => {
    setChosen(chosen.filter((item) => item.id !== technicianId))
    selectRef.current?.focus() // the × that had the focus is gone
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    event.stopPropagation()
    if (sending) return

    const found = {}
    if (chosen.length === 0) found.technicianIds = ['Please select at least one technician.']
    if ([...notes.trim()].length > NOTES_MAX) {
      found.notes = [`Notes are too long (max ${NOTES_MAX} characters).`]
    }
    setErrors(found)
    if (found.technicianIds) selectRef.current.focus()
    else if (found.notes) notesRef.current.focus()
    if (Object.keys(found).length > 0) return

    setSending(true)
    try {
      await onAssign({ technicians: chosen, notes: notes.trim() })
    } catch (error) {
      setErrors(
        error.code === 'validation_error' ? error.fields : { nonFieldErrors: [error.message] },
      )
      setSending(false)
    }
  }

  const available = (allTechnicians ?? []).filter(
    (technician) => !chosen.some((item) => item.id === technician.id),
  )
  let placeholder = 'Select a technician'
  if (!allTechnicians) placeholder = loadError ? 'Not available' : 'Loading…'
  else if (available.length === 0) placeholder = 'No more technicians'

  return (
    <dialog
      ref={dialogRef}
      className={styles.dialog}
      aria-labelledby={`${id}-title`}
      onCancel={(event) => {
        event.preventDefault() // closing is done by removing the component
        close()
      }}
      // Browsers close it on a second Esc whatever onCancel says, e.g. while sending.
      onClose={() => dialogRef.current?.showModal()}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) close() // the area around the pop-up
      }}
    >
      <form className={styles.form} onSubmit={handleSubmit} noValidate>
        <header className={styles.header}>
          <div>
            <h2 id={`${id}-title`}>Assign work order</h2>
            <p>
              {report.title} · {report.location.room ?? report.location.path}
            </p>
          </div>
          <button type="button" className={styles.close} onClick={close} aria-label="Close">
            ×
          </button>
        </header>

        <div>
          <label htmlFor={`${id}-technician`} className={fields.label}>
            Technician(s) *
          </label>
          <select
            id={`${id}-technician`}
            ref={selectRef}
            className={fields.control}
            value=""
            onChange={(e) => add(Number(e.target.value))}
            aria-required="true"
            aria-invalid={errors.technicianIds ? true : undefined}
            aria-describedby={`${id}-hint ${id}-technician-error`}
          >
            <option value="">{placeholder}</option>
            {available.map((technician) => (
              <option key={technician.id} value={technician.id}>
                {technician.fullName}
              </option>
            ))}
          </select>
          {loadError && (
            <p className={fields.loadError} role="alert">
              The technicians could not be loaded.{' '}
              <button type="button" onClick={reload}>
                Try again
              </button>
            </p>
          )}
          {chosen.length > 0 && (
            <ul className={styles.chosen} aria-label="Chosen technicians">
              {chosen.map((technician) => (
                <li key={technician.id}>
                  {technician.fullName}
                  <button
                    type="button"
                    onClick={() => remove(technician.id)}
                    aria-label={`Remove ${technician.fullName}`}
                  >
                    ×
                  </button>
                </li>
              ))}
            </ul>
          )}
          <p id={`${id}-hint`} className={fields.hint}>
            Pick from the dropdown again to add more technicians.
          </p>
          <FieldError id={`${id}-technician-error`} messages={errors.technicianIds} />
        </div>

        <div>
          <label htmlFor={`${id}-notes`} className={fields.label}>
            Notes for technician(s)
          </label>
          <textarea
            id={`${id}-notes`}
            ref={notesRef}
            className={`${fields.control} ${fields.textarea}`}
            placeholder="e.g. Bring a spare power cable"
            value={notes}
            onChange={(e) => {
              setNotes(e.target.value)
              setErrors({ ...errors, notes: undefined })
            }}
            aria-invalid={errors.notes ? true : undefined}
            aria-describedby={`${id}-notes-error`}
          />
          <FieldError id={`${id}-notes-error`} messages={errors.notes} />
        </div>

        <div role="alert">
          <FieldError messages={errors.nonFieldErrors} />
        </div>

        <footer className={styles.footer}>
          <button type="button" className={buttons.secondary} onClick={close} disabled={sending}>
            Cancel
          </button>
          <button type="submit" className={buttons.primary} disabled={sending}>
            {sending ? 'Assigning…' : 'Assign'}
          </button>
        </footer>
      </form>
    </dialog>
  )
}
