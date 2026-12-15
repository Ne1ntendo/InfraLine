import { AuthPage } from '../../components/auth/AuthPage'
import { LoginForm } from '../../components/auth/LoginForm'

// /login/req: log in as a Requester (-> /forum, Requester view).
export function LoginReqPage() {
  return (
    <AuthPage>
      <LoginForm />
    </AuthPage>
  )
}
