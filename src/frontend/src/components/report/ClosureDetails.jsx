import { formatDateTime } from '../../utils/format'
import { AttachmentList } from './AttachmentList'
import styles from './ClosureDetails.module.css'
import { SectionTitle } from './SectionTitle'

/** How a closed work order ended (S03 and S09). */
export function ClosureDetails({ closure, onLinkExpired }) {
  return (
    <section className={styles.closure}>
      <SectionTitle>Closure</SectionTitle>
      <p>
        <strong>{closure.resolved ? '✓ Resolved' : '✕ Not resolved'}</strong> · closed by{' '}
        {closure.closedBy.fullName} on {formatDateTime(closure.closedAt)}
      </p>
      <p className={styles.reason}>{closure.reason}</p>
      {closure.attachments.length > 0 && (
        <AttachmentList attachments={closure.attachments} onLinkExpired={onLinkExpired} />
      )}
    </section>
  )
}
