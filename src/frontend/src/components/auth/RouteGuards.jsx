import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useCurrentUser } from '../../hooks/useCurrentUser'

// The server checks permissions too; these guards only keep people off screens
// that would not work for them.

/** Wraps the screens that need a login. `roles` limits them to some roles. */
export function RequireUser({ roles }) {
  const { user, loggedOut } = useCurrentUser()
  const location = useLocation()

  if (!user) {
    return <Navigate to="/login" replace state={loggedOut ? null : { from: location }} />
  }
  if (roles && !roles.includes(user.role)) return <Navigate to="/forum" replace />
  return <Outlet />
}

/** Wraps the log in pages: once logged in, go back to the page that was asked for. */
export function GuestOnly() {
  const { user } = useCurrentUser()
  const { state } = useLocation()
  return user ? <Navigate to={state?.from ?? '/forum'} replace /> : <Outlet />
}
