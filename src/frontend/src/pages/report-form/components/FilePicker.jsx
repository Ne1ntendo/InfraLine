import { useEffect, useId, useRef, useState } from 'react'
import { FieldError } from '../../../components/common/FieldError'
import fields from '../../../components/common/fields.module.css'
import { checkFile } from '../../../utils/reportValidation'
import styles from './FilePicker.module.css'

const getExtension = (name) => name.split('.').pop().slice(0, 5)

function NewFilePreview({ file }) {
  const [url, setUrl] = useState(null)
  // Files that are too large cannot be sent, so do not load them either.
  const canPreview = file.type.startsWith('image/') && checkFile(file) === null

  useEffect(() => {
    if (!canPreview) return undefined
    const reader = new FileReader()
    reader.onload = () => setUrl(reader.result)
    reader.readAsDataURL(file)
    return () => reader.abort()
  }, [file, canPreview])

  if (url) return <img src={url} alt="" className={styles.image} />
  return <span className={styles.fileType}>{getExtension(file.name)}</span>
}

function AttachmentPreview({ attachment: { url, type, fileName } }) {
  const [failed, setFailed] = useState(false)
  if (type === 'image' && url && !failed) {
    return <img src={url} alt="" className={styles.image} onError={() => setFailed(true)} />
  }
  return <span className={styles.fileType}>{getExtension(fileName)}</span>
}

// One thumbnail with its name and × button.
function FileItem({ name, invalid, onRemove, children }) {
  return (
    <li className={styles.file}>
      <div className={styles.thumbnail} data-invalid={invalid || undefined}>
        {children}
        <button
          type="button"
          className={styles.remove}
          onClick={onRemove}
          aria-label={`Remove ${name}`}
        >
          ×
        </button>
      </div>
      <span className={styles.name} title={name}>
        {name}
      </span>
    </li>
  )
}

/**
 * Drop area + "browse" + thumbnails. `files` is a list of new File objects;
 * `attachments` are the files the report already has (S04).
 */
export function FilePicker({
  attachments,
  onAttachmentsChange,
  files,
  onChange,
  errors,
  focusRef,
}) {
  const inputRef = useRef(null)
  const labelId = useId()
  const hintId = useId()
  const errorId = useId()
  const [dragging, setDragging] = useState(false)

  // A file dropped next to the area would replace the page and lose the form.
  useEffect(() => {
    const ignore = (event) => event.preventDefault()
    window.addEventListener('dragover', ignore)
    window.addEventListener('drop', ignore)
    return () => {
      window.removeEventListener('dragover', ignore)
      window.removeEventListener('drop', ignore)
    }
  }, [])

  const addFiles = (list) => {
    if (list.length > 0) onChange([...files, ...list])
  }

  // After removing, the × that had the focus is gone: move it to "browse".
  const removeFile = (index) => {
    onChange(files.filter((_, i) => i !== index))
    focusRef.current?.focus()
  }

  const removeAttachment = (id) => {
    onAttachmentsChange(attachments.filter((attachment) => attachment.id !== id))
    focusRef.current?.focus()
  }

  return (
    <div role="group" aria-labelledby={labelId}>
      <p id={labelId} className={fields.label}>
        Photos and files
      </p>
      <div
        className={styles.dropArea}
        data-dragging={dragging || undefined}
        onDragOver={() => setDragging(true)}
        onDragLeave={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) setDragging(false)
        }}
        onDrop={(event) => {
          setDragging(false)
          addFiles(event.dataTransfer.files)
        }}
      >
        <svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true">
          <path
            d="M12 17V4m0 0L6.5 9.5M12 4l5.5 5.5M4 21h16"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
          />
        </svg>
        <p>
          Drag files here or{' '}
          <button
            type="button"
            ref={focusRef}
            className={styles.browse}
            onClick={() => inputRef.current.click()}
            aria-describedby={errors ? `${hintId} ${errorId}` : hintId}
          >
            browse
          </button>
        </p>
        <p id={hintId} className={fields.hint}>
          JPG, PNG or PDF · max 10 MB each
        </p>
        <input
          ref={inputRef}
          type="file"
          multiple
          hidden
          accept=".jpg,.jpeg,.png,.pdf"
          onChange={(event) => {
            addFiles(event.target.files)
            event.target.value = '' // so the same file can be chosen again
          }}
        />
      </div>
      <FieldError id={errorId} messages={errors} />

      {attachments.length + files.length > 0 && (
        <ul className={styles.files}>
          {attachments.map((attachment) => (
            <FileItem
              key={attachment.id}
              name={attachment.fileName}
              onRemove={() => removeAttachment(attachment.id)}
            >
              <AttachmentPreview attachment={attachment} />
            </FileItem>
          ))}
          {files.map((file, index) => (
            <FileItem
              key={`${index}-${file.name}-${file.lastModified}`}
              name={file.name}
              invalid={errors && checkFile(file) !== null}
              onRemove={() => removeFile(index)}
            >
              <NewFilePreview file={file} />
            </FileItem>
          ))}
        </ul>
      )}
    </div>
  )
}
