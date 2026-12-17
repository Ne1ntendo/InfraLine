import { useId, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Avatar } from '../../components/common/Avatar'
import buttons from '../../components/common/buttons.module.css'
import { FieldError } from '../../components/common/FieldError'
import fields from '../../components/common/fields.module.css'
import { ROLE_LABELS } from '../../constants/domain'
import { useCurrentUser } from '../../hooks/useCurrentUser'
import { useFlash } from '../../hooks/useFlash'
import { validateProfile } from '../../utils/profileValidation'
import styles from './ProfilePage.module.css'

// Profile: User.updateProfile() in PA3 §4.3.1. Not drawn in the wireframes. The
// username and role can only be changed by an administrator.
export function ProfilePage() {
  const { user, updateProfile } = useCurrentUser()
  const showFlash = useFlash()
  const from = useLocation().state?.from
  const [fullName, setFullName] = useState(user.fullName)
  const [email, setEmail] = useState(user.email)
  const [errors, setErrors] = useState({})
  const [failure, setFailure] = useState(null)
  const [saving, setSaving] = useState(false)
  const nameInput = useRef(null)
  const emailInput = useRef(null)
  const id = useId()

  const values = { fullName: fullName.trim(), email: email.trim() }
  const changed = values.fullName !== user.fullName || values.email !== user.email

  const showErrors = (found) => {
    setErrors(found)
    if (found.fullName) nameInput.current.focus()
    else if (found.email) emailInput.current.focus()
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (saving || !changed) return
    setFailure(null)
    const found = validateProfile(values)
    showErrors(found)
    if (Object.keys(found).length > 0) return

    setSaving(true)
    try {
      const saved = await updateProfile(values)
      setFullName(saved.fullName)
      setEmail(saved.email)
      showFlash('Your profile was updated.')
    } catch (error) {
      if (error.fields?.fullName || error.fields?.email) showErrors(error.fields)
      else setFailure('Your profile could not be saved. Please try again.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className={styles.page}>
      {from ? (
        <Link to={from.to} state={from.state}>
          ← Back
        </Link>
      ) : (
        <Link to="/forum">← Back to forum</Link>
      )}
      <h1>Your profile</h1>

      <form className={styles.card} onSubmit={handleSubmit} noValidate>
        <div className={styles.account}>
          <Avatar user={user} size={56} />
          <dl>
            <div>
              <dt>Username</dt>
              <dd>{user.username}</dd>
            </div>
            <div>
              <dt>Role</dt>
              <dd>{ROLE_LABELS[user.role]}</dd>
            </div>
          </dl>
        </div>

        <div>
          <label htmlFor={`${id}-name`} className={fields.label}>
            Full name *
          </label>
          <input
            ref={nameInput}
            id={`${id}-name`}
            className={fields.control}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            readOnly={saving}
            autoComplete="name"
            aria-required="true"
            aria-invalid={errors.fullName ? true : undefined}
            aria-describedby={`${id}-name-error`}
          />
          <FieldError id={`${id}-name-error`} messages={errors.fullName} />
        </div>

        <div>
          <label htmlFor={`${id}-email`} className={fields.label}>
            Email *
          </label>
          <input
            ref={emailInput}
            id={`${id}-email`}
            type="email"
            className={fields.control}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            readOnly={saving}
            autoComplete="email"
            aria-required="true"
            aria-invalid={errors.email ? true : undefined}
            aria-describedby={`${id}-email-hint ${id}-email-error`}
          />
          <p id={`${id}-email-hint`} className={fields.hint}>
            You can log in with this email or your username.
          </p>
          <FieldError id={`${id}-email-error`} messages={errors.email} />
        </div>

        <div role="alert">
          <FieldError messages={failure && [failure]} />
        </div>

        <div className={styles.footer}>
          <p className={styles.note}>
            To change your username, role or password, please ask an administrator.
          </p>
          <button type="submit" className={buttons.primary} disabled={!changed || saving}>
            {saving ? 'Saving…' : 'Save changes'}
          </button>
        </div>
      </form>
    </div>
  )
}
