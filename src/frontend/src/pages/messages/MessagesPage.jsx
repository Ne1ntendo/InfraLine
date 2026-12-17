import { useCallback, useState } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { getConversations } from '../../api/chat'
import { useAsyncData } from '../../hooks/useAsyncData'
import { usePolling } from '../../hooks/usePolling'
import { ChatList } from './components/ChatList'
import { ChatThread } from './components/ChatThread'
import { ReportChat } from './components/ReportChat'
import styles from './MessagesPage.module.css'

const POLL_MS = 15_000

// S11 – Messages (Wireframes-updated.pdf p.12 requester, p.13 technician).
// /messages?chat=5 shows a chat. S03 and S09 link to /messages?report=12, which
// finds or starts the chat of that report first. They pass `state.from`, the
// { to, state } that "Back" returns to.
export function MessagesPage() {
  const [params] = useSearchParams()
  const { state } = useLocation()
  const navigate = useNavigate()
  const { data: conversations, error, reload } = useAsyncData(getConversations)
  usePolling(reload, POLL_MS)

  const chatId = Number(params.get('chat')) || null
  const reportId = Number(params.get('report')) || null

  // A chat that was just started is not in the list yet.
  const [opened, setOpened] = useState(null)
  const selected =
    conversations?.find((conversation) => conversation.id === chatId) ??
    (opened?.id === chatId ? opened : null)

  const handleOpened = useCallback(
    (conversation) => {
      setOpened(conversation)
      navigate(`/messages?chat=${conversation.id}`, { replace: true, state })
      reload()
    },
    [navigate, reload, state],
  )

  const from = state?.from
  let backLabel = 'Back to forum'
  if (from) backLabel = from.to.startsWith('/work-orders') ? 'Back to work order' : 'Back to report'

  let content
  if (selected) {
    content = <ChatThread key={selected.id} conversation={selected} onActivity={reload} />
  } else if (reportId && !chatId) {
    content = <ReportChat key={reportId} reportId={reportId} onOpened={handleOpened} />
  } else if (chatId && conversations) {
    content = <p className={styles.message}>This chat does not exist, or you are not part of it.</p>
  } else if (chatId && !error) {
    content = (
      <p className={styles.message} role="status">
        Loading chat…
      </p>
    )
  } else {
    content = <p className={styles.message}>Choose a chat to read its messages.</p>
  }

  return (
    <>
      <Link to={from?.to ?? '/forum'} state={from?.state}>
        ← {backLabel}
      </Link>
      <div className={styles.panel}>
        <ChatList
          conversations={conversations}
          error={error}
          onRetry={reload}
          selectedId={chatId}
        />
        <section className={styles.main} aria-label="Chat">
          {content}
        </section>
      </div>
    </>
  )
}
