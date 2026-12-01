import { AuthPage } from '../../components/auth/AuthPage'
import { LoginForm } from '../../components/auth/LoginForm'
import { ROLES } from '../../constants/domain'

// /login/tech: log in as a Technician (-> /forum, Technician view).
export function LoginTechPage() {
  return (
    <AuthPage>
      <LoginForm role={ROLES.TECHNICIAN} />
    </AuthPage>
  )
}
