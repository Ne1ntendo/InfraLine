import { getTags } from '../../../api/catalog'
import { FieldError } from '../../../components/common/FieldError'
import fields from '../../../components/common/fields.module.css'
import { useAsyncData } from '../../../hooks/useAsyncData'
import form from '../ReportForm.module.css'
import styles from './TagPicker.module.css'

// Optional tags, shown as buttons with a ✓ when selected. They are real
// checkboxes, so they work with the keyboard and screen readers.
export function TagPicker({ selectedIds, onChange, errors }) {
  const { data: tags, error, reload } = useAsyncData(getTags)

  const toggle = (id) =>
    onChange(
      selectedIds.includes(id)
        ? selectedIds.filter((selected) => selected !== id)
        : [...selectedIds, id],
    )

  return (
    <fieldset className={form.panel}>
      <legend className={form.panelTitle}>Tags</legend>
      <div>
        {error ? (
          <p className={fields.loadError} role="alert">
            The tags could not be loaded.{' '}
            <button type="button" onClick={reload}>
              Try again
            </button>
          </p>
        ) : !tags ? (
          <p>Loading…</p>
        ) : (
          <div className={styles.tags}>
            {tags.map((tag) => {
              const selected = selectedIds.includes(tag.id)
              return (
                <label key={tag.id} className={styles.tag} title={tag.description || undefined}>
                  <input
                    type="checkbox"
                    className="visually-hidden"
                    checked={selected}
                    onChange={() => toggle(tag.id)}
                  />
                  {selected && <span aria-hidden="true">✓ </span>}
                  {tag.name}
                </label>
              )
            })}
          </div>
        )}
        <FieldError messages={errors} />
      </div>
    </fieldset>
  )
}
