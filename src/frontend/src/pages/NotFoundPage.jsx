import { Link } from 'react-router-dom'
import styles from './NotFoundPage.module.css'

// An address that does not exist, for somebody who is logged in.
export function NotFoundPage() {
  return (
    <section className={styles.page}>
      <h1>Page not found</h1>
      <p>This address does not exist. Please check it, or go back to the forum.</p>
      <Link to="/forum">← Back to forum</Link>
    </section>
  )
}
