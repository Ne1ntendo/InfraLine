import { useCallback, useId } from 'react'
import { getLocations } from '../../../api/catalog'
import { FieldError } from '../../../components/common/FieldError'
import fields from '../../../components/common/fields.module.css'
import { useAsyncData } from '../../../hooks/useAsyncData'
import form from '../ReportForm.module.css'
import styles from './LocationPicker.module.css'

const LEVELS = ['Campus', 'Block', 'Floor', 'Room']
const NONE = []

// One dropdown. Its options are the children of the location chosen one level up.
function LevelSelect({ level, parentId, value, onChange, selectRef, ...ariaProps }) {
  const id = useId()
  const label = LEVELS[level]
  const name = label.toLowerCase()
  const plural = level === 0 ? 'campuses' : `${name}s`
  const enabled = level === 0 || parentId !== undefined

  const fetchOptions = useCallback(
    () => (enabled ? getLocations(parentId) : Promise.resolve(NONE)),
    [enabled, parentId],
  )
  const { data, error, loading, reload } = useAsyncData(fetchOptions)
  const options = data ?? NONE
  const isEmpty = enabled && !loading && !error && options.length === 0

  let placeholder = `Select ${name}`
  if (enabled && loading) placeholder = 'Loading…'
  else if (isEmpty) placeholder = `No ${plural} here`

  return (
    <div className={styles.level}>
      <label htmlFor={id} className={fields.label}>
        {label}
      </label>
      <select
        id={id}
        ref={selectRef}
        className={fields.control}
        value={value ?? ''}
        disabled={!enabled || isEmpty}
        onChange={(e) => onChange(e.target.value ? Number(e.target.value) : null)}
        {...ariaProps}
      >
        <option value="">{placeholder}</option>
        {options.map((location) => (
          <option key={location.id} value={location.id}>
            {location.name}
          </option>
        ))}
      </select>
      {error && (
        <p className={fields.loadError} role="alert">
          The {plural} could not be loaded.{' '}
          <button type="button" onClick={reload}>
            Try again
          </button>
        </p>
      )}
    </div>
  )
}

/**
 * Campus › Block › Floor › Room. `path` holds the chosen ids from the campus
 * down, e.g. [1, 5]. A report can stop at any level.
 */
export function LocationPicker({ path, onChange, errors, focusRef }) {
  const errorId = useId()

  return (
    <fieldset className={form.panel}>
      <legend className={form.panelTitle}>Location *</legend>
      <div>
        {LEVELS.map((label, level) => (
          <LevelSelect
            // Start fresh when the location above changes.
            key={`${label}-${path[level - 1]}`}
            level={level}
            parentId={path[level - 1]}
            value={path[level]}
            onChange={(id) => onChange([...path.slice(0, level), ...(id ? [id] : [])])}
            selectRef={level === 0 ? focusRef : undefined}
            aria-required={level === 0 || undefined}
            aria-invalid={level === 0 && errors ? true : undefined}
            aria-describedby={level === 0 && errors ? errorId : undefined}
          />
        ))}
        <FieldError id={errorId} messages={errors} />
      </div>
    </fieldset>
  )
}
