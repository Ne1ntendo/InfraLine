import { useEffect, useRef } from 'react'
import buttons from '../../../components/common/buttons.module.css'
import styles from './StatusColumn.module.css'

/**
 * One status column of the checklist (S08 wireframes).
 * @param {object} props.column  useAsyncData result of { items, total }, plus `step`
 *   (how many more "Show more" adds) and `showMore`
 * @param {(workOrder: object) => ReactNode} props.renderCard
 */
export function StatusColumn({ id, title, hint, column, renderCard }) {
  const { data, error, loading, reload, step, showMore } = column
  const listRef = useRef(null)
  const focusIndex = useRef(null)

  // "Show more" moves down or disappears: go on from the first card it added.
  useEffect(() => {
    if (loading || focusIndex.current === null) return
    const card = listRef.current?.children[focusIndex.current]
    focusIndex.current = null
    card?.querySelector('a')?.focus({ preventScroll: true })
  }, [loading])

  const handleShowMore = () => {
    if (loading) return
    focusIndex.current = data.items.length
    showMore()
  }

  let content
  if (error) {
    content = (
      <div className={styles.message} role="alert">
        <p>The work orders could not be loaded. Please try again.</p>
        <button type="button" className={buttons.secondary} onClick={reload}>
          Try again
        </button>
      </div>
    )
  } else if (!data) {
    content = <p className={styles.message}>Loading work orders…</p>
  } else if (data.items.length === 0) {
    content = <p className={styles.message}>No work orders here.</p>
  } else {
    const hidden = data.total - data.items.length
    content = (
      <>
        <ul ref={listRef} className={styles.list} aria-busy={loading}>
          {data.items.map((workOrder) => (
            <li key={workOrder.id}>{renderCard(workOrder)}</li>
          ))}
        </ul>
        <div className={styles.bottom}>
          {hidden > 0 && (
            <button
              type="button"
              className={styles.more}
              onClick={handleShowMore}
              aria-disabled={loading || undefined}
            >
              Show {Math.min(step, hidden)} more ▾
            </button>
          )}
          <p className={styles.footer}>
            Showing {data.items.length} of {data.total}
          </p>
        </div>
      </>
    )
  }

  return (
    <section className={styles.column} aria-labelledby={id} data-loading={loading || undefined}>
      <header className={styles.header}>
        <h2 id={id}>
          {title} {data && !error && <span className={styles.count}>· {data.total}</span>}
        </h2>
        <p>{hint}</p>
      </header>
      {content}
    </section>
  )
}
