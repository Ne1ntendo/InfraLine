import styles from './AuthPage.module.css'

// Centers a card in the middle of the screen. Used by every log in page.
export function AuthPage({ children }) {
  return <div className={styles.page}>{children}</div>
}
