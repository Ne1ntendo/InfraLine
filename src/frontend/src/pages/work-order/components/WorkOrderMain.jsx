import { Link } from 'react-router-dom'
import buttons from '../../../components/common/buttons.module.css'
import { ImagePlaceholder } from '../../../components/common/ImagePlaceholder'
import facts from '../../../components/report/ReportFacts.module.css'
import { SectionTitle } from '../../../components/report/SectionTitle'
import styles from '../WorkOrderDetailPage.module.css'
import { ClosureSummary } from './ClosureSummary'

// Left panel of S09: the report, the administrator's notes and, once the work
// order is closed, how it ended. Only technicians see the chat button (the
// backend refuses administrators). For a closed work order the chat is read-only.
export function WorkOrderMain({ order, isAdmin, isClosed }) {
  return (
    <div className={styles.main}>
      <div className={styles.mainHeader}>
        <h2>Report</h2>
        <p className={styles.byline}>
          <span>by [Requester name] · [dd/mm/yyyy]</span>
          {!isAdmin && (
            <Link to="/messages?report=1" className={buttons.secondary}>
              Chat with requester{isClosed && ' (read-only)'}
            </Link>
          )}
        </p>
      </div>

      <dl className={facts.facts}>
        <div>
          <SectionTitle as="dt">Location</SectionTitle>
          <dd>{order.location}</dd>
        </div>
        <div>
          <SectionTitle as="dt">Tags</SectionTitle>
          <dd>{order.tags.join(', ')}</dd>
        </div>
        <div>
          <SectionTitle as="dt">Approved</SectionTitle>
          <dd>[dd/mm/yyyy hh:mm]</dd>
        </div>
      </dl>

      {/* Grey bars stand in for the description, as in the wireframe. */}
      <ul className={styles.lines} aria-label="Description (placeholder)">
        <li />
        <li />
        <li />
      </ul>

      <ul className={styles.photos} aria-label="Photos (placeholders)">
        <li>
          <ImagePlaceholder width={150} height={108} />
        </li>
        <li>
          <ImagePlaceholder width={150} height={108} />
        </li>
      </ul>

      <section className={styles.section}>
        <h2>Notes from administrator</h2>
        <p className={styles.userText}>[Notes entered when assigning, or “No notes.”]</p>
        <p className={styles.small}>Assigned by [Admin name] · [dd/mm/yyyy hh:mm]</p>
      </section>

      {isClosed && <ClosureSummary />}
    </div>
  )
}
