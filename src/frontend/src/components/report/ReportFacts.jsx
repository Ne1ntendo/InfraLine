import { formatDateTime } from '../../utils/format'
import { SectionTitle } from './SectionTitle'
import styles from './ReportFacts.module.css'

// Grey bar with location, tags and date.
export function ReportFacts({ location, tags, dateLabel, date }) {
  return (
    <dl className={styles.facts}>
      <div>
        <SectionTitle as="dt">Location</SectionTitle>
        <dd>{location.path}</dd>
      </div>
      <div>
        <SectionTitle as="dt">Tags</SectionTitle>
        <dd>{tags.length > 0 ? tags.join(', ') : 'No tags'}</dd>
      </div>
      <div>
        <SectionTitle as="dt">{dateLabel}</SectionTitle>
        <dd>
          <time dateTime={date}>{formatDateTime(date)}</time>
        </dd>
      </div>
    </dl>
  )
}
