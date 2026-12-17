import { Link, useLocation } from 'react-router-dom'
import { AuthPage } from '../../components/auth/AuthPage'
import styles from './LoginPage.module.css'

// /login: choose which role to log in as. Each button leads to its own form.
export function LoginPage() {
  // Keeps the page that was asked for, so the form can return to it.
  const { state } = useLocation()
  return (
    <AuthPage>
      <section className={styles.card} aria-labelledby="login-title">
        <h1 id="login-title">Log in to InfraLine</h1>
        <p>Choose your role to continue.</p>
        <Link to="/login/req" state={state} className={`${styles.button} ${styles.secondary}`}>
          Log in as Requester
        </Link>
        <Link to="/login/tech" state={state} className={`${styles.button} ${styles.secondary}`}>
          Log in as Technician
        </Link>
        <Link to="/login/admin" state={state} className={`${styles.button} ${styles.secondary}`}>
          Log in as Administrator
        </Link>
      </section>
    </AuthPage>
  )
}
