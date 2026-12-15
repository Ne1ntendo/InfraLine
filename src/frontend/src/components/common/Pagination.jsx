import styles from './Pagination.module.css'

// All pages when there are few; otherwise the first, the last and those around
// the current one, with null where pages are skipped: [1, null, 6, 7, 8, null, 20].
function getVisiblePages(page, pageCount) {
  const all = Array.from({ length: pageCount }, (_, index) => index + 1)
  if (pageCount <= 7) return all
  const shown = all.filter((n) => n === 1 || n === pageCount || Math.abs(n - page) <= 1)
  return shown.flatMap((n, index) => (index > 0 && n - shown[index - 1] > 1 ? [null, n] : [n]))
}

export function Pagination({ page, pageCount, onPageChange, label }) {
  if (pageCount <= 1) return null

  return (
    <nav className={styles.pagination} aria-label={label}>
      <button
        type="button"
        className={styles.button}
        disabled={page === 1}
        onClick={() => onPageChange(page - 1)}
      >
        Previous
      </button>

      {getVisiblePages(page, pageCount).map((n, index) =>
        n === null ? (
          <span key={`gap-${index}`} className={styles.gap}>
            …
          </span>
        ) : (
          <button
            key={n}
            type="button"
            className={n === page ? `${styles.button} ${styles.current}` : styles.button}
            aria-current={n === page ? 'page' : undefined}
            aria-label={`Page ${n}`}
            onClick={() => onPageChange(n)}
          >
            {n}
          </button>
        ),
      )}

      <button
        type="button"
        className={styles.button}
        disabled={page === pageCount}
        onClick={() => onPageChange(page + 1)}
      >
        Next
      </button>
    </nav>
  )
}
