import { AuthPage } from '../../components/auth/AuthPage'
import { LoginForm } from '../../components/auth/LoginForm'

// /login/admin: log in as an Administrator (-> /forum, Administrator view).
export function LoginAdminPage() {
  return (
    <AuthPage>
      <LoginForm />
    </AuthPage>
  )
}
