import { useId, useState } from 'react'
import { setReportPriority } from '../../../api/reports'
import buttons from '../../../components/common/buttons.module.css'
import { FieldError } from '../../../components/common/FieldError'
import fields from '../../../components/common/fields.module.css'
import { SectionTitle } from '../../../components/report/SectionTitle'
import { PRIORITIES } from '../../../constants/domain'
import { useFlash } from '../../../hooks/useFlash'
import styles from '../ReportDetailPage.module.css'

// Administrator: change the priority. `onFailed` reloads the report, because it
// may have changed in the meantime.
export function PriorityControl({ report, onUpdated, onFailed }) {
  const showFlash = useFlash()
  const [choice, setChoice] = useState(null) // null = not touched
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)
  const id = useId()

  const value = choice ?? report.priority ?? ''
  const changed = value !== '' && value !== report.priority

  const save = async () => {
    setSaving(true)
    setError(null)
    try {
      onUpdated(await setReportPriority(report.id, value))
      setChoice(null)
      showFlash('Priority updated.')
    } catch (failure) {
      if (failure.status === 409) {
        showFlash(failure.message) // this control may disappear after reloading
        onFailed()
      } else {
        setError(failure.message)
      }
    } finally {
      setSaving(false)
    }
  }

  return (
    <div>
      <SectionTitle>
        <label htmlFor={id}>Set priority</label>
      </SectionTitle>
      <select
        id={id}
        className={fields.control}
        value={value}
        onChange={(e) => setChoice(e.target.value)}
        disabled={saving}
      >
        {!report.priority && (
          <option value="" disabled>
            Select priority
          </option>
        )}
        {PRIORITIES.map((priority) => (
          <option key={priority}>{priority}</option>
        ))}
      </select>
      <p className={fields.hint}>{PRIORITIES.join(' · ')}</p>
      <div role="alert">
        <FieldError messages={error && [error]} />
      </div>
      <button
        type="button"
        className={`${buttons.primary} ${styles.wideButton}`}
        onClick={save}
        disabled={!changed || saving}
      >
        {saving ? 'Saving…' : 'Save changes'}
      </button>
    </div>
  )
}
