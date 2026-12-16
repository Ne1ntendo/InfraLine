import styles from './StatusColumn.module.css'

// One status column of the checklist (S08 wireframes). Static for now: the
// counts are the wireframe's [N], and "Show more" does nothing yet.
export function StatusColumn({ id, title, hint, children }) {
  return (
    <section className={styles.column} aria-labelledby={id}>
      <header className={styles.header}>
        <h2 id={id}>
          {title} <span className={styles.count}>· [N]</span>
        </h2>
        <p>{hint}</p>
      </header>

      <ul className={styles.list}>{children}</ul>

      <button type="button" className={styles.more}>
        Show [N] more ▾
      </button>
      <p className={styles.footer}>Showing 3 of [N]</p>
    </section>
  )
}
