import { useId } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useCurrentUser } from '../../hooks/useCurrentUser'
import { PasswordInput } from './PasswordInput'
import styles from './LoginForm.module.css'

// Log in form shared by /login/req, /login/tech and /login/admin.
// `role` is one of ROLES (constants/domain.js) and decides which view of the
// forum is shown after "Log in".
export function LoginForm({ role }) {
  const navigate = useNavigate()
  const { setRole } = useCurrentUser()
  const titleId = useId()
  const emailId = useId()
  const passwordId = useId()

  const handleSubmit = (event) => {
    event.preventDefault()
    // TODO (auth task): send email/username + password to the backend, show errors,
    // and only continue when the login succeeds. For now, nothing is checked:
    // we only pick the role to preview and go to the forum.
    setRole(role)
    navigate('/forum')
  }

  // noValidate: no input validation yet, so empty fields can still be submitted.
  return (
    <section className={styles.card} aria-labelledby={titleId}>
      <header className={styles.header}>
        <Link to="/login" className={styles.back}>
          ← Back to selection
        </Link>
        <h1 id={titleId}>Log In</h1>
      </header>

      <form className={styles.form} onSubmit={handleSubmit} noValidate>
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
          />
        </div>

        <div className={styles.field}>
          <label htmlFor={passwordId} className={styles.label}>
            Password
          </label>
          <PasswordInput id={passwordId} />
          {/* TODO (password reset task): route to the reset flow. Does nothing for now. */}
          <button type="button" className={styles.forgot}>
            Forgot password?
          </button>
        </div>

        <button type="submit" className={styles.submit}>
          Log in
        </button>
      </form>
    </section>
  )
}
