import { AuthPage } from '../../components/auth/AuthPage'
import { LoginForm } from '../../components/auth/LoginForm'

// /login/tech: log in as a Technician (-> /forum, Technician view).
export function LoginTechPage() {
  return (
    <AuthPage>
      <LoginForm />
    </AuthPage>
  )
}
