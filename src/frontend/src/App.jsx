import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AppHeader } from './components/layout/AppHeader'
import { DevRoleSwitcher } from './components/layout/DevRoleSwitcher'
import { useCurrentUser } from './hooks/useCurrentUser'
import { ForumPage } from './pages/forum/ForumPage'
import { LoginPage } from './pages/login/LoginPage'
import { LoginAdminPage } from './pages/login-admin/LoginAdminPage'
import { LoginReqPage } from './pages/login-req/LoginReqPage'
import { LoginTechPage } from './pages/login-tech/LoginTechPage'
import { PlaceholderPage } from './pages/PlaceholderPage'
import './App.css'

// Routes for the screens in the screen flow (Screen-flows-updated.pdf).
// Screens that are not built yet use PlaceholderPage; replace the element
// of the matching <Route> when the real screen is ready.
// The log in pages are static for now; real auth and role guards come later.
function App() {
  const { user } = useCurrentUser()
  const { pathname } = useLocation()
  // The log in pages have no header (it shows the user and a Log out button).
  const isLoginRoute = pathname === '/login' || pathname.startsWith('/login/')

  return (
    <div className="app-shell">
      {!isLoginRoute && <AppHeader />}
      <main className="app-main">
        <Routes>
          <Route path="/" element={<Navigate to="/login" replace />} />
          {/* key resets the filters when the previewed role changes */}
          <Route path="/forum" element={<ForumPage key={user.role} />} />
          <Route path="/reports/new" element={<PlaceholderPage title="S02 – Create report" />} />
          <Route path="/reports/:id" element={<PlaceholderPage title="S03 – Report detail" />} />
          <Route path="/history" element={<PlaceholderPage title="S05 – Work order history" />} />
          <Route path="/review" element={<PlaceholderPage title="S06 – Report moderation" />} />
          <Route path="/checklist" element={<PlaceholderPage title="S08 – Maintenance checklist" />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/login/req" element={<LoginReqPage />} />
          <Route path="/login/tech" element={<LoginTechPage />} />
          <Route path="/login/admin" element={<LoginAdminPage />} />
          <Route path="*" element={<PlaceholderPage title="Page not found" />} />
        </Routes>
      </main>
      {import.meta.env.DEV && <DevRoleSwitcher />}
    </div>
  )
}

export default App
