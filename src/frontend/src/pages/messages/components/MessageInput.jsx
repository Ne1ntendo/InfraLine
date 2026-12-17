import { useId, useRef, useState } from 'react'
import buttons from '../../../components/common/buttons.module.css'
import { FieldError } from '../../../components/common/FieldError'
import fields from '../../../components/common/fields.module.css'
import styles from './MessageInput.module.css'

const MESSAGE_MAX = 2000

function validate(content) {
  if (!content) return 'Please enter a message.'
  if ([...content].length > MESSAGE_MAX) {
    return `The message is too long (max ${MESSAGE_MAX} characters).`
  }
  return null
}

/**
 * Text box and Send. Enter sends, Shift+Enter starts a new line.
 * @param {(content: string) => Promise<void>} props.onSend  a rejected promise keeps the text
 */
export function MessageInput({ onSend }) {
  const [text, setText] = useState('')
  const [error, setError] = useState(null)
  const [sending, setSending] = useState(false)
  const inputRef = useRef(null)
  const id = useId()

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (sending) return
    const content = text.trim()
    const found = validate(content)
    setError(found)
    inputRef.current.focus()
    if (found) return

    setSending(true)
    try {
      await onSend(content)
      setText('')
    } catch (failure) {
      setError(failure.fields?.content?.[0] ?? 'The message could not be sent. Please try again.')
    }
    setSending(false)
  }

  const handleKeyDown = (event) => {
    // isComposing: Enter only confirms the word in some keyboards (e.g. Vietnamese).
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      handleSubmit(event)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className={styles.row}>
        <textarea
          ref={inputRef}
          rows={1}
          className={`${fields.control} ${styles.input}`}
          aria-label="Message"
          placeholder="Type a message…"
          value={text}
          readOnly={sending}
          onChange={(event) => {
            setText(event.target.value)
            setError(null)
          }}
          onKeyDown={handleKeyDown}
          aria-invalid={error ? true : undefined}
          aria-describedby={`${id}-error`}
        />
        <button type="submit" className={buttons.primary} aria-disabled={sending || undefined}>
          Send
        </button>
      </div>
      <div role="alert">
        <FieldError id={`${id}-error`} messages={error ? [error] : undefined} />
      </div>
    </form>
  )
}
