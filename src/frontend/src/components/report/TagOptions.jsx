import { getTags } from '../../api/catalog'
import { useAsyncData } from '../../hooks/useAsyncData'
import fields from '../common/fields.module.css'
import styles from './TagOptions.module.css'

// All tags, shown as buttons with a ✓ when selected. They are real checkboxes, so
// they work with the keyboard and screen readers. Put them in a <fieldset>.
export function TagOptions({ selectedIds, onChange, disabled = false }) {
  const { data: tags, error, reload } = useAsyncData(getTags)

  const toggle = (id) =>
    onChange(
      selectedIds.includes(id)
        ? selectedIds.filter((selected) => selected !== id)
        : [...selectedIds, id],
    )

  if (error) {
    return (
      <p className={fields.loadError} role="alert">
        The tags could not be loaded.{' '}
        <button type="button" onClick={reload}>
          Try again
        </button>
      </p>
    )
  }
  if (!tags) return <p>Loading…</p>

  return (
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
              disabled={disabled}
            />
            {selected && <span aria-hidden="true">✓ </span>}
            {tag.name}
          </label>
        )
      })}
    </div>
  )
}
