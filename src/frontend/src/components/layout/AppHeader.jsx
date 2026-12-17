import { Link, NavLink, useLocation } from 'react-router-dom'
import { ROLE_LABELS, ROLES } from '../../constants/domain'
import { useCurrentUser } from '../../hooks/useCurrentUser'
import { useHeaderCounts } from '../../hooks/useHeaderCounts'
import { Avatar } from '../common/Avatar'
import { Logo } from '../common/Logo'
import styles from './AppHeader.module.css'
import { NotificationBell } from './NotificationBell'

// Header menu from the screen flows: each role sees its own links
// (Wireframes-updated.pdf p.1–3).
function getNavItems(role, pendingReviews) {
  switch (role) {
    case ROLES.ADMINISTRATOR:
      return [
        { to: '/review', label: `Review Reports (${pendingReviews ?? '…'})` },
        { to: '/checklist', label: 'Maintenance Checklist' },
        { to: '/forum', label: 'Forum' },
        { to: '/history', label: 'History' },
      ]
    case ROLES.TECHNICIAN:
      return [
        { to: '/checklist', label: 'Maintenance Checklist' },
        { to: '/forum', label: 'Forum' },
        { to: '/history', label: 'History' },
      ]
    default:
      return [
        { to: '/forum', label: 'Forum' },
        { to: '/history', label: 'History' },
      ]
  }
}

export function AppHeader() {
  const { user, logout } = useCurrentUser()
  const counts = useHeaderCounts()
  // The report screens belong to the forum, and the work order screen to the
  // checklist; both belong to History when opened from there.
  const { pathname, search, state } = useLocation()
  const fromHistory = state?.backTo?.startsWith('/history')
  let parentSection = null
  if (pathname.startsWith('/reports/')) parentSection = fromHistory ? '/history' : '/forum'
  else if (pathname.startsWith('/work-orders/')) parentSection = fromHistory ? '/history' : '/checklist'
  const isAdmin = user.role === ROLES.ADMINISTRATOR

  const navItems = getNavItems(user.role, counts?.pendingReviews)

  return (
    <header className={styles.header}>
      <div className={styles.left}>
        <Link to="/forum" className={styles.brand}>
          <Logo />
          <span>InfraLine{isAdmin ? ' · Admin' : ''}</span>
        </Link>

        <nav aria-label="Main">
          <ul className={styles.nav}>
            {navItems.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  className={({ isActive }) =>
                    isActive || item.to === parentSection
                      ? `${styles.navLink} ${styles.navLinkActive}`
                      : styles.navLink
                  }
                >
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
      </div>

      <div className={styles.right}>
        {/* Administrators have no notification bell in the wireframes. */}
        {!isAdmin && (
          <NotificationBell
            unreadNotifications={counts?.unreadNotifications ?? 0}
            unreadMessages={counts?.unreadMessages ?? 0}
          />
        )}

        <Link
          to="/profile"
          // "← Back" on the profile returns here, with the same filters and back link.
          state={pathname === '/profile' ? state : { from: { to: pathname + search, state } }}
          className={styles.user}
          title="Your profile"
          aria-current={pathname === '/profile' ? 'page' : undefined}
        >
          <Avatar user={user} size={34} />
          <span>
            {user.fullName} · {ROLE_LABELS[user.role]}
          </span>
        </Link>

        <button type="button" className={styles.logout} onClick={logout}>
          Log out
        </button>
      </div>
    </header>
  )
}
