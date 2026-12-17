import { useId, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { ROLE_LABELS } from '../../constants/domain'
import { useCurrentUser } from '../../hooks/useCurrentUser'
import { PasswordInput } from './PasswordInput'
import styles from './LoginForm.module.css'

// Log in form shared by /login/req, /login/tech and /login/admin.
// Only accounts with this `role` can log in on the page.
// After a successful login, GuestOnly (RouteGuards.jsx) opens the forum.
export function LoginForm({ role }) {
  const { login } = useCurrentUser()
  const { state } = useLocation()
  const formRef = useRef(null)
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const [showReset, setShowReset] = useState(false)
  const titleId = useId()
  const emailId = useId()
  const passwordId = useId()
  const errorId = useId()

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (sending) return
    const { email, password } = formRef.current.elements
    const identifier = email.value.trim()

    if (!identifier || !password.value) {
      setError('Please enter your email or username and your password.')
      ;(identifier ? password : email).focus()
      return
    }

    setError('')
    setSending(true)
    try {
      await login(identifier, password.value, role)
    } catch (failure) {
      setError(failure.fields?.nonFieldErrors?.[0] ?? failure.message)
      setSending(false)
      password.focus()
    }
  }

  const invalid = error ? { 'aria-invalid': true, 'aria-describedby': errorId } : {}

  return (
    <section className={styles.card} aria-labelledby={titleId}>
      <header className={styles.header}>
        <Link to="/login" state={state} className={styles.back}>
          ← Back to selection
        </Link>
        <h1 id={titleId}>Log in as {ROLE_LABELS[role]}</h1>
      </header>

      <form ref={formRef} className={styles.form} onSubmit={handleSubmit} noValidate>
        <div className={styles.field}>
          <label htmlFor={emailId} className={styles.label}>
            Email or username
          </label>
          <input
            id={emailId}
            name="email"
            type="text"
            className={styles.input}
            autoComplete="username"
            {...invalid}
          />
        </div>

        <div className={styles.field}>
          <label htmlFor={passwordId} className={styles.label}>
            Password
          </label>
          <PasswordInput id={passwordId} {...invalid} />
          {/* The API has no password reset: accounts are managed in Django admin. */}
          <button type="button" className={styles.forgot} onClick={() => setShowReset(true)}>
            Forgot password?
          </button>
          <p className={styles.hint} role="status">
            {showReset && 'Please ask an administrator to reset your password.'}
          </p>
        </div>

        {error && (
          <p id={errorId} className={styles.error} role="alert">
            {error}
          </p>
        )}

        <button type="submit" className={styles.submit} disabled={sending}>
          {sending ? 'Logging in…' : 'Log in'}
        </button>
      </form>
    </section>
  )
}
