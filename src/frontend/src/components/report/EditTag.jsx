import styles from './EditTag.module.css'

// Small label after a title or heading: EDITED (outlined) or CHANGED (dark).
export function EditTag({ dark = false, children }) {
  return <span className={dark ? `${styles.tag} ${styles.dark}` : styles.tag}>{children}</span>
}
