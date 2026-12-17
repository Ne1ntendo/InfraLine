import { formatDateTime } from '../../utils/format'
import { EditTag } from './EditTag'
import { SectionTitle } from './SectionTitle'
import styles from './ReportFacts.module.css'

// Grey bar with location, tags and date. `changedFields` (S06) can mark
// 'location' and 'tags' as CHANGED; `tagsAction` (S03) is a button under the tags.
export function ReportFacts({
  location,
  tags,
  tagsAction,
  dateLabel,
  date,
  changedFields = [],
}) {
  const changedTag = (field) => changedFields.includes(field) && <EditTag dark>Changed</EditTag>

  return (
    <dl className={styles.facts}>
      <div>
        <SectionTitle as="dt">Location {changedTag('location')}</SectionTitle>
        <dd>{location.path}</dd>
      </div>
      <div>
        <SectionTitle as="dt">Tags {changedTag('tags')}</SectionTitle>
        <dd>{tags.length > 0 ? tags.join(', ') : 'No tags'}</dd>
        {tagsAction && <dd>{tagsAction}</dd>}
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
