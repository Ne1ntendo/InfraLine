import { ImagePlaceholder } from '../../../components/common/ImagePlaceholder'
import { SectionTitle } from '../../../components/report/SectionTitle'
import styles from '../WorkOrderDetailPage.module.css'

// How a closed work order ended (same facts as the S03 closure block). The
// wireframe does not draw this state; it follows PA3 §6.2.5, where a closed
// work order has no status control, Save or Close button.
export function ClosureSummary() {
  return (
    <section className={styles.section}>
      <SectionTitle>Closure</SectionTitle>
      <p>
        <strong>✓ Resolved</strong> · closed by [Technician name] on [dd/mm/yyyy hh:mm]
      </p>
      <p className={styles.userText}>[Reason for closure]</p>
      <ul className={styles.photos} aria-label="Closure attachments (placeholders)">
        <li>
          <ImagePlaceholder width={150} height={108} />
        </li>
      </ul>
    </section>
  )
}
