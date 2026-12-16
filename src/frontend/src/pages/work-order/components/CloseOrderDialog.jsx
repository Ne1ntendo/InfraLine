import { useId, useLayoutEffect, useRef, useState } from 'react'
import dialogFrame from '../../../components/assign/AssignDialog.module.css'
import buttons from '../../../components/common/buttons.module.css'
import { FieldError } from '../../../components/common/FieldError'
import fields from '../../../components/common/fields.module.css'
import { validateCloseOrder } from '../../../utils/closeOrderValidation'
import styles from './CloseOrderDialog.module.css'

/**
 * S10 – Close work order (pop-up, PA3 §6.2.6). Opens when it is rendered.
 * @param {{id: string, title: string}} props.order
 * @param {(result: {reason: string, resolved: boolean, files: File[]}) => Promise<void>} props.onSubmit
 *   closing the pop-up afterwards is up to the caller; a rejected promise shows its errors
 * @param {() => void} props.onClose   Cancel, ×, Esc or a click outside; nothing is saved
 */
export function CloseOrderDialog({ order, onSubmit, onClose }) {
  const [reason, setReason] = useState('')
  const [resolved, setResolved] = useState(true) // Yes is selected by default
  const [files, setFiles] = useState([])
  const [errors, setErrors] = useState({})
  const [sending, setSending] = useState(false)

  const dialogRef = useRef(null)
  const reasonRef = useRef(null)
  const addFileRef = useRef(null)
  const inputRef = useRef(null)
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

  const addFiles = (list) => {
    if (list.length === 0) return
    setFiles([...files, ...list])
    setErrors({ ...errors, files: undefined })
  }

  // After removing, the × that had the focus is gone: move it to "+ Add file".
  const removeFile = (index) => {
    setFiles(files.filter((_, i) => i !== index))
    setErrors({ ...errors, files: undefined })
    addFileRef.current?.focus()
  }

  const showErrors = (found) => {
    setErrors(found)
    if (found.reason) reasonRef.current.focus()
    else if (found.files) addFileRef.current.focus()
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    event.stopPropagation()
    if (sending) return

    const found = validateCloseOrder({ reason, resolved, files })
    showErrors(found)
    if (Object.keys(found).length > 0) return

    setSending(true)
    try {
      await onSubmit({ reason: reason.trim(), resolved, files })
    } catch (error) {
      showErrors(
        error.code === 'validation_error'
          ? error.fields
          : { nonFieldErrors: ['The work order could not be closed. Please try again.'] },
      )
      setSending(false)
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className={dialogFrame.dialog}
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
      <form className={dialogFrame.form} onSubmit={handleSubmit} noValidate>
        <header className={dialogFrame.header}>
          <div>
            <h2 id={`${id}-title`}>Close work order</h2>
            <p>
              {order.id} · {order.title}
            </p>
          </div>
          <button type="button" className={dialogFrame.close} onClick={close} aria-label="Close">
            ×
          </button>
        </header>

        <div>
          <label htmlFor={`${id}-reason`} className={fields.label}>
            Reason for closure *
          </label>
          <textarea
            id={`${id}-reason`}
            ref={reasonRef}
            className={`${fields.control} ${fields.textarea}`}
            placeholder="What was done, or why the order is closed"
            value={reason}
            onChange={(event) => {
              setReason(event.target.value)
              setErrors({ ...errors, reason: undefined })
            }}
            aria-required="true"
            aria-invalid={errors.reason ? true : undefined}
            aria-describedby={`${id}-reason-error`}
          />
          <FieldError id={`${id}-reason-error`} messages={errors.reason} />
        </div>

        <fieldset className={styles.group}>
          <legend className={fields.label}>Has the issue been resolved? *</legend>
          <div className={styles.options}>
            <label>
              <input
                type="radio"
                name={`${id}-resolved`}
                checked={resolved}
                onChange={() => {
                  setResolved(true)
                  setErrors({ ...errors, files: undefined })
                }}
              />
              Yes
            </label>
            <label>
              <input
                type="radio"
                name={`${id}-resolved`}
                checked={!resolved}
                onChange={() => {
                  setResolved(false)
                  setErrors({ ...errors, files: undefined })
                }}
              />
              No
            </label>
          </div>
          <FieldError messages={errors.resolved} />
        </fieldset>

        <div role="group" aria-labelledby={`${id}-files-label`}>
          <p id={`${id}-files-label`} className={fields.label}>
            Attachments{' '}
            <span className={styles.labelNote}>(required if Yes, max 10 MB each)</span>
          </p>
          <button
            type="button"
            ref={addFileRef}
            className={styles.addFile}
            onClick={() => inputRef.current.click()}
            aria-describedby={`${id}-files-hint ${id}-files-error`}
          >
            + Add file
          </button>
          <input
            ref={inputRef}
            type="file"
            multiple
            hidden
            accept=".jpg,.jpeg,.png,.pdf"
            onChange={(event) => {
              addFiles(Array.from(event.target.files))
              event.target.value = '' // so the same file can be chosen again
            }}
          />
          <p id={`${id}-files-hint`} className={fields.hint}>
            JPG, PNG or PDF
          </p>
          <FieldError id={`${id}-files-error`} messages={errors.files} />
          {files.length > 0 && (
            <ul className={styles.files} aria-label="Attached files">
              {files.map((file, index) => (
                <li key={`${index}-${file.name}-${file.lastModified}`}>
                  <span title={file.name}>{file.name}</span>
                  <button
                    type="button"
                    onClick={() => removeFile(index)}
                    aria-label={`Remove ${file.name}`}
                  >
                    ×
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <p className={styles.note}>Once closed, this work order moves to History.</p>

        <div role="alert">
          <FieldError messages={errors.nonFieldErrors} />
        </div>

        <footer className={dialogFrame.footer}>
          <button type="button" className={buttons.secondary} onClick={close} disabled={sending}>
            Cancel
          </button>
          <button type="submit" className={buttons.primary} disabled={sending}>
            {sending ? 'Closing…' : 'Close Order'}
          </button>
        </footer>
      </form>
    </dialog>
  )
}
