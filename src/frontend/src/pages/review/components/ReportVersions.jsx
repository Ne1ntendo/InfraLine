import { useState } from 'react'
import { Avatar } from '../../../components/common/Avatar'
import { AttachmentList } from '../../../components/report/AttachmentList'
import { EditTag } from '../../../components/report/EditTag'
import { ReportFacts } from '../../../components/report/ReportFacts'
import { SectionTitle } from '../../../components/report/SectionTitle'
import { formatDateTime, timeAgo } from '../../../utils/format'
import styles from './ReportVersions.module.css'

// When the old version was sent: with the last approved edit, or with the
// report itself. `activity` is newest first.
function getOldVersionDate({ activity, createdAt }) {
  const approval = activity.findIndex((entry) => entry.type === 'edit_approved')
  if (approval === -1) return createdAt
  return activity.slice(approval).find((entry) => entry.type === 'edited')?.at ?? createdAt
}

function getOldVersion(report) {
  return { ...report, sentAt: getOldVersionDate(report), changedFields: [] }
}

function getNewVersion({ attachments, pendingRevision: revision }) {
  return {
    ...revision,
    sentAt: revision.submittedAt,
    attachments: [
      ...attachments.filter((file) => !revision.removedAttachmentIds.includes(file.id)),
      ...revision.newAttachments,
    ],
  }
}

function VersionTab({ label, version, selected, onSelect }) {
  const changes = version.changedFields.length
  return (
    <button type="button" className={styles.tab} aria-pressed={selected} onClick={onSelect}>
      <span className={styles.tabLabel}>{label}</span>
      <span className={styles.tabInfo}>
        Sent {timeAgo(version.sentAt)}
        {changes > 0 && ` · ${changes} change${changes === 1 ? '' : 's'}`}
      </span>
    </button>
  )
}

/** Middle column: the report; for an edited one, its new and old version. */
export function ReportVersions({ report, onLinkExpired }) {
  const [showOld, setShowOld] = useState(false)

  const oldVersion = getOldVersion(report)
  const newVersion = report.pendingRevision && getNewVersion(report)
  const version = newVersion && !showOld ? newVersion : oldVersion
  const { changedFields } = version
  const changedTag = (field) => changedFields.includes(field) && <EditTag dark>Changed</EditTag>

  return (
    <article className={styles.report}>
      <header>
        <p className={styles.author}>
          <Avatar user={report.requester} size={32} />
          <span>
            <strong>{report.requester.fullName}</strong> submitted{' '}
            <time dateTime={version.sentAt} title={formatDateTime(version.sentAt)}>
              {timeAgo(version.sentAt)}
            </time>
          </span>
        </p>
        <h2 className={styles.title}>
          {version.title} {newVersion && <EditTag>Edited</EditTag>} {changedTag('title')}
        </h2>
      </header>

      {newVersion && (
        <div className={styles.tabs} role="group" aria-label="Version">
          <VersionTab
            label="New version"
            version={newVersion}
            selected={!showOld}
            onSelect={() => setShowOld(false)}
          />
          <VersionTab
            label="Old version"
            version={oldVersion}
            selected={showOld}
            onSelect={() => setShowOld(true)}
          />
        </div>
      )}

      <ReportFacts
        location={version.location}
        tags={version.tags}
        dateLabel="Submitted"
        date={version.sentAt}
        changedFields={changedFields}
      />
      <section>
        <SectionTitle as="h3">Description {changedTag('description')}</SectionTitle>
        <p className={styles.userText}>{version.description}</p>
      </section>
      {(version.attachments.length > 0 || changedFields.includes('attachments')) && (
        <section>
          <SectionTitle as="h3">Attachments {changedTag('attachments')}</SectionTitle>
          {version.attachments.length > 0 ? (
            <AttachmentList attachments={version.attachments} onLinkExpired={onLinkExpired} />
          ) : (
            <p>All files were removed.</p>
          )}
        </section>
      )}
    </article>
  )
}
