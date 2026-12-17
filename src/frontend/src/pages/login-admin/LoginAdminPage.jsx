import { AuthPage } from '../../components/auth/AuthPage'
import { LoginForm } from '../../components/auth/LoginForm'
import { ROLES } from '../../constants/domain'

// /login/admin: log in as an Administrator (-> /forum, Administrator view).
export function LoginAdminPage() {
  return (
    <AuthPage>
      <LoginForm role={ROLES.ADMINISTRATOR} />
    </AuthPage>
  )
}
