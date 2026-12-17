import styles from './ResolvedIcon.module.css'

// ✓ in a green circle, or ✕ in a red outlined one. Always next to the same text,
// so the icon itself is hidden from screen readers.
export function ResolvedIcon({ resolved }) {
  return (
    <span
      className={resolved ? `${styles.icon} ${styles.resolved}` : styles.icon}
      data-tone={resolved ? 'green' : 'red'}
      aria-hidden="true"
    >
      <svg viewBox="0 0 12 12" width="10" height="10">
        <path
          d={resolved ? 'M2 6.5 4.8 9 10 3.2' : 'M2.5 2.5l7 7m0-7-7 7'}
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
        />
      </svg>
    </span>
  )
}
