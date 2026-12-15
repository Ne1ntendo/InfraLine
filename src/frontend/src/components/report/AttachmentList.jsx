import { useState } from 'react'
import { formatFileSize } from '../../utils/format'
import styles from './AttachmentList.module.css'

function Attachment({ attachment, onLinkExpired }) {
  const { url, fileName, fileSize, type } = attachment
  // Remembers which link failed, so a fresh link is tried again.
  const [failedUrl, setFailedUrl] = useState(null)

  const handleError = () => {
    setFailedUrl(url)
    onLinkExpired?.()
  }

  const content = (
    <>
      <span className={styles.preview}>
        {type === 'image' && url && url !== failedUrl ? (
          <img src={url} alt="" onError={handleError} />
        ) : (
          <span className={styles.fileType}>
            {type === 'image' ? 'Photo not available' : fileName.split('.').pop().slice(0, 5)}
          </span>
        )}
      </span>
      <span className={styles.name}>
        {fileName} <span className={styles.size}>· {formatFileSize(fileSize)}</span>
      </span>
    </>
  )

  if (!url) return <span className={styles.item}>{content}</span>
  return (
    <a href={url} target="_blank" rel="noreferrer" className={styles.item}>
      {content}
      <span className="visually-hidden"> (opens in a new tab)</span>
    </a>
  )
}

/**
 * Photos and files of a report. Links from the API stop working after about 10
 * minutes; `onLinkExpired` is called when a photo fails, so the page can reload.
 */
export function AttachmentList({ attachments, onLinkExpired }) {
  return (
    <ul className={styles.list}>
      {attachments.map((attachment) => (
        <li key={attachment.id}>
          <Attachment attachment={attachment} onLinkExpired={onLinkExpired} />
        </li>
      ))}
    </ul>
  )
}
