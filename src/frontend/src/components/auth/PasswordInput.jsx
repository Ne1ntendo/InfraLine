import { useState } from 'react'
import styles from './PasswordInput.module.css'

function EyeIcon() {
  return (
    <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">
      <path
        d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <circle cx="12" cy="12" r="3" fill="none" stroke="currentColor" strokeWidth="1.6" />
    </svg>
  )
}

function EyeOffIcon() {
  return (
    <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">
      <path
        d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <circle cx="12" cy="12" r="3" fill="none" stroke="currentColor" strokeWidth="1.6" />
      <path d="M4 4l16 16" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  )
}

// Password field with a show/hide (eye) button.
//
// The eye button is a flex sibling of the <input>, NOT positioned on top of it.
// Password managers (LastPass, Bitwarden, ...) draw their own icon inside the
// right edge of the <input>; because our button sits outside the input's box,
// that icon can never cover it.
// Other props (aria-invalid, ...) go to the <input>.
export function PasswordInput({
  id,
  name = 'password',
  autoComplete = 'current-password',
  ...inputProps
}) {
  const [visible, setVisible] = useState(false)

  return (
    <div className={styles.field}>
      <input
        id={id}
        name={name}
        type={visible ? 'text' : 'password'}
        className={styles.input}
        autoComplete={autoComplete}
        {...inputProps}
      />
      <button
        type="button"
        className={styles.toggle}
        onClick={() => setVisible((current) => !current)}
        aria-label={visible ? 'Hide password' : 'Show password'}
        aria-pressed={visible}
      >
        {visible ? <EyeOffIcon /> : <EyeIcon />}
      </button>
    </div>
  )
}
