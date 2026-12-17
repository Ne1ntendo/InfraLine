import { useCallback, useEffect, useState } from 'react'
import { getMessages } from '../api/chat'
import { refreshHeaderCounts } from './useHeaderCounts'
import { usePolling } from './usePolling'

const POLL_MS = 4_000

// Adds the latest page to the messages already shown.
function merge(chat, { items, hasMore, ...state }) {
  const newestKnown = chat?.items.at(-1)?.id ?? 0
  // More new messages than fit on one page (the tab was hidden for long): start again.
  if (!chat || (hasMore && items[0].id > newestKnown)) return { items, hasOlder: hasMore, ...state }

  const byId = new Map([...chat.items, ...items].map((message) => [message.id, message]))
  const merged = [...byId.values()].sort((a, b) => a.id - b.id)
  return { items: merged, hasOlder: chat.hasOlder, ...state }
}

/**
 * The messages of one chat, kept up to date while the tab is visible. It loads the
 * latest page every time instead of only newer messages (`after`), because only that
 * also tells when the other person read them ("Seen").
 * `chat` is { items, hasOlder, readOnly, readOnlyReason }, or null until it is loaded.
 */
export function useMessages(conversationId) {
  const [chat, setChat] = useState(null)
  const [error, setError] = useState(null)

  const refresh = useCallback(
    () =>
      getMessages(conversationId).then(
        (page) => {
          setChat((current) => merge(current, page))
          setError(null)
        },
        (failure) => setError(failure),
      ),
    [conversationId],
  )
  useEffect(() => {
    refresh()
  }, [refresh])
  usePolling(refresh, POLL_MS)

  // Loading messages marks them as read, so the number on the bell changes.
  const newestReceivedId = chat?.items.findLast((message) => !message.isMine)?.id
  useEffect(() => {
    if (newestReceivedId) refreshHeaderCounts()
  }, [newestReceivedId])

  const loadOlder = async () => {
    const page = await getMessages(conversationId, { before: chat.items[0].id })
    setChat((current) => ({
      ...current,
      items: [...page.items, ...current.items],
      hasOlder: page.hasMore,
    }))
  }

  const addMessage = (message) =>
    setChat((current) =>
      current.items.some((item) => item.id === message.id)
        ? current // the polling was faster
        : { ...current, items: [...current.items, message] },
    )

  return { chat, error, refresh, loadOlder, addMessage }
}
