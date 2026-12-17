import { Navigate, Route, Routes } from 'react-router-dom'
import { GuestOnly, RequireUser } from './components/auth/RouteGuards'
import { AppHeader } from './components/layout/AppHeader'
import { FlashProvider } from './components/layout/FlashProvider'
import { ROLES } from './constants/domain'
import { useCurrentUser } from './hooks/useCurrentUser'
import { ChecklistPage } from './pages/checklist/ChecklistPage'
import { ForumPage } from './pages/forum/ForumPage'
import { HistoryPage } from './pages/history/HistoryPage'
import { LoginPage } from './pages/login/LoginPage'
import { LoginAdminPage } from './pages/login-admin/LoginAdminPage'
import { LoginReqPage } from './pages/login-req/LoginReqPage'
import { LoginTechPage } from './pages/login-tech/LoginTechPage'
import { MessagesPage } from './pages/messages/MessagesPage'
import { ProfilePage } from './pages/profile/ProfilePage'
import { ReportDetailPage } from './pages/report-detail/ReportDetailPage'
import { CreateReportPage } from './pages/report-form/CreateReportPage'
import { EditReportPage } from './pages/report-form/EditReportPage'
import { ReviewPage } from './pages/review/ReviewPage'
import { WorkOrderDetailPage } from './pages/work-order/WorkOrderDetailPage'
import { PlaceholderPage } from './pages/PlaceholderPage'
import './App.css'

// Routes for the screens in the screen flow (Screen-flows-updated.pdf).
// Screens that are not built yet use PlaceholderPage; replace the element
// of the matching <Route> when the real screen is ready.
function App() {
  const { user, status, retry } = useCurrentUser()

  if (status === 'loading') {
    return (
      <p className="app-status" role="status">
        Loading…
      </p>
    )
  }
  if (status === 'error') {
    return (
      <div className="app-status" role="alert">
        <p>The server could not be reached. Please try again.</p>
        <button type="button" onClick={retry}>
          Try again
        </button>
      </div>
    )
  }

  return (
    <div className="app-shell">
      {user && <AppHeader />}
      <main className="app-main">
        <FlashProvider>
          <Routes>
            <Route path="/" element={<Navigate to="/forum" replace />} />

            <Route element={<GuestOnly />}>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/login/req" element={<LoginReqPage />} />
              <Route path="/login/tech" element={<LoginTechPage />} />
              <Route path="/login/admin" element={<LoginAdminPage />} />
            </Route>

            <Route element={<RequireUser roles={[ROLES.REQUESTER]} />}>
              <Route path="/reports/new" element={<CreateReportPage />} />
              <Route path="/reports/:id/edit" element={<EditReportPage />} />
            </Route>

            <Route element={<RequireUser roles={[ROLES.ADMINISTRATOR]} />}>
              <Route path="/review" element={<ReviewPage />} />
            </Route>

            <Route element={<RequireUser roles={[ROLES.TECHNICIAN, ROLES.ADMINISTRATOR]} />}>
              <Route path="/checklist" element={<ChecklistPage />} />
              <Route path="/work-orders/:id" element={<WorkOrderDetailPage />} />
            </Route>

            <Route element={<RequireUser roles={[ROLES.REQUESTER, ROLES.TECHNICIAN]} />}>
              <Route path="/messages" element={<MessagesPage />} />
            </Route>

            <Route element={<RequireUser />}>
              <Route path="/forum" element={<ForumPage />} />
              <Route path="/reports/:id" element={<ReportDetailPage />} />
              <Route path="/history" element={<HistoryPage />} />
              <Route path="/profile" element={<ProfilePage />} />
              <Route path="*" element={<PlaceholderPage title="Page not found" />} />
            </Route>
          </Routes>
        </FlashProvider>
      </main>
    </div>
  )
}

export default App
