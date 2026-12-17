import { useState } from 'react'
import { ImagePlaceholder } from './ImagePlaceholder'
import styles from './Thumbnail.module.css'

/**
 * Small photo on a card. Shows nothing without a `url` (no photo, or only PDFs), and
 * the crossed box when the photo cannot be loaded. `label` is read by screen readers.
 */
export function Thumbnail({ url, width = 116, height = 76, label = '' }) {
  // Remembers which link failed, so a fresh link is tried again.
  const [failedUrl, setFailedUrl] = useState(null)

  if (!url) return null
  if (url === failedUrl) return <ImagePlaceholder width={width} height={height} label={label} />
  return (
    <img
      src={url}
      alt={label}
      width={width}
      height={height}
      loading="lazy"
      className={styles.photo}
      onError={() => setFailedUrl(url)}
    />
  )
}
