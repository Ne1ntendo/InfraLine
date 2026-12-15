import { useEffect, useId, useRef, useState } from 'react'
import buttons from '../../../components/common/buttons.module.css'
import { FieldError } from '../../../components/common/FieldError'
import fields from '../../../components/common/fields.module.css'
import styles from './ReviewPanel.module.css'

const REASON_MAX = 500

function validate(reason) {
  if (!reason) return 'Please enter a reason for rejection.'
  if ([...reason].length > REASON_MAX) {
    return `The reason is too long (max ${REASON_MAX} characters).`
  }
  return null
}

/** Shown after "Reject". `serverError` has messages about the reason from the API. */
export function RejectForm({ sending, disabled, serverError, onReject }) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState(null)
  const textareaRef = useRef(null)
  const fieldId = useId()
  const messages = error ? [error] : serverError

  useEffect(() => textareaRef.current.focus(), [])

  const handleSubmit = (event) => {
    event.preventDefault()
    const found = validate(reason.trim())
    setError(found)
    if (found) textareaRef.current.focus()
    else onReject(reason.trim())
  }

  return (
    <form className={styles.rejectForm} onSubmit={handleSubmit} noValidate>
      <label htmlFor={fieldId} className={fields.label}>
        Reason for rejection *
      </label>
      <textarea
        id={fieldId}
        ref={textareaRef}
        className={`${fields.control} ${fields.textarea}`}
        placeholder="e.g. Duplicate report, outside maintenance scope"
        value={reason}
        onChange={(e) => {
          setReason(e.target.value)
          setError(null)
        }}
        aria-required="true"
        aria-invalid={messages ? true : undefined}
        aria-describedby={`${fieldId}-error ${fieldId}-hint`}
      />
      <FieldError id={`${fieldId}-error`} messages={messages} />
      <p id={`${fieldId}-hint`} className={fields.hint}>
        The requester is notified with the reason.
      </p>
      <button
        type="submit"
        className={`${buttons.primary} ${styles.wideButton}`}
        disabled={disabled}
      >
        {sending ? 'Rejecting…' : 'Reject report'}
      </button>
    </form>
  )
}
