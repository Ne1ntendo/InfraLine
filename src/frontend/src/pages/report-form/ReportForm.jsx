import { useEffect, useId, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import buttons from '../../components/common/buttons.module.css'
import { FieldError } from '../../components/common/FieldError'
import fields from '../../components/common/fields.module.css'
import { countCharacters, DESCRIPTION_MAX, validateReport } from '../../utils/reportValidation'
import { FilePicker } from './components/FilePicker'
import { LocationPicker } from './components/LocationPicker'
import { TagPicker } from './components/TagPicker'
import styles from './ReportForm.module.css'

// Field names are the backend's. Focus goes to the first one with an error.
const FIELD_ORDER = ['title', 'description', 'files', 'locationId']

const EMPTY = { title: '', description: '', locationPath: [], tagIds: [], attachments: [] }

// These failures have a message that tells the user what to do.
const EXPLAINED_STATUSES = [403, 404, 409, 413, 507]

/**
 * The report form, shared by S02 (empty) and S04 (filled with `initialValues`).
 * @param {object} [props.initialValues]  title, description, locationPath, tagIds and
 *   attachments (files the report already has)
 * @param {(values: object) => Promise<void>} props.onSubmit  sends the valid values;
 *   when it fails, the form shows the errors and keeps what was entered
 * @param {string} props.failureText  shown when sending fails for no clear reason
 * @param {string[]} props.nextSteps  the "What happens next" list
 */
export function ReportForm({
  initialValues = EMPTY,
  onSubmit,
  submitLabel,
  failureText,
  cancelTo,
  nextSteps,
}) {
  const [title, setTitle] = useState(initialValues.title)
  const [description, setDescription] = useState(initialValues.description)
  const [keptAttachments, setKeptAttachments] = useState(initialValues.attachments)
  const [files, setFiles] = useState([]) // new ones
  const [locationPath, setLocationPath] = useState(initialValues.locationPath)
  const [tagIds, setTagIds] = useState(initialValues.tagIds)
  const [errors, setErrors] = useState({})
  const [sending, setSending] = useState(false)

  const id = useId()
  const titleRef = useRef(null)
  const descriptionRef = useRef(null)
  const filesRef = useRef(null)
  const locationRef = useRef(null)
  const shouldFocusError = useRef(false)

  useEffect(() => {
    if (!shouldFocusError.current) return
    shouldFocusError.current = false
    const refs = {
      title: titleRef,
      description: descriptionRef,
      files: filesRef,
      locationId: locationRef,
    }
    refs[FIELD_ORDER.find((name) => errors[name])]?.current?.focus()
  }, [errors])

  const showErrors = (nextErrors) => {
    shouldFocusError.current = true
    setErrors(nextErrors)
  }

  // Changing a field removes its old error.
  const update = (name, setValue) => (value) => {
    setValue(value)
    setErrors((current) => ({ ...current, [name]: undefined }))
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (sending) return

    const values = {
      title: title.trim(),
      description: description.trim(),
      locationId: locationPath.at(-1),
      tagIds,
      files,
      removeAttachmentIds: initialValues.attachments
        .filter((attachment) => !keptAttachments.includes(attachment))
        .map((attachment) => attachment.id),
    }
    const found = validateReport(values, keptAttachments.length)
    if (Object.keys(found).length > 0) {
      showErrors(found)
      return
    }

    setErrors({})
    setSending(true)
    try {
      await onSubmit(values)
    } catch (error) {
      setSending(false)
      if (error.code === 'validation_error') showErrors(error.fields)
      else {
        const text = EXPLAINED_STATUSES.includes(error.status) ? error.message : failureText
        showErrors({ nonFieldErrors: [text] })
      }
    }
  }

  const describe = (name, hintId) =>
    errors[name] ? `${hintId} ${id}-${name}-error` : hintId
  const length = countCharacters(description)

  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className={styles.layout}>
        <div className={styles.main}>
          <div>
            <label htmlFor={`${id}-title`} className={fields.label}>
              Title *
            </label>
            <input
              id={`${id}-title`}
              ref={titleRef}
              type="text"
              className={fields.control}
              placeholder="e.g. Projector in room B2.03 does not turn on"
              value={title}
              onChange={(e) => update('title', setTitle)(e.target.value)}
              aria-required="true"
              aria-invalid={errors.title ? true : undefined}
              aria-describedby={describe('title', `${id}-title-hint`)}
            />
            <p id={`${id}-title-hint`} className={fields.hint}>
              A short summary others can recognise at a glance.
            </p>
            <FieldError id={`${id}-title-error`} messages={errors.title} />
          </div>

          <div>
            <label htmlFor={`${id}-description`} className={fields.label}>
              Description *
            </label>
            <textarea
              id={`${id}-description`}
              ref={descriptionRef}
              className={`${fields.control} ${fields.textarea}`}
              placeholder="What is broken, since when, and how it affects you"
              value={description}
              onChange={(e) => update('description', setDescription)(e.target.value)}
              aria-required="true"
              aria-invalid={errors.description ? true : undefined}
              aria-describedby={describe('description', `${id}-counter`)}
            />
            <p
              id={`${id}-counter`}
              className={`${fields.hint} ${styles.counter}`}
              data-over={length > DESCRIPTION_MAX || undefined}
            >
              {length} / {DESCRIPTION_MAX} characters
            </p>
            <FieldError id={`${id}-description-error`} messages={errors.description} />
          </div>

          <FilePicker
            attachments={keptAttachments}
            onAttachmentsChange={update('files', setKeptAttachments)}
            files={files}
            onChange={update('files', setFiles)}
            errors={errors.files}
            focusRef={filesRef}
          />
        </div>

        <div className={styles.side}>
          <LocationPicker
            path={locationPath}
            onChange={update('locationId', setLocationPath)}
            errors={errors.locationId}
            focusRef={locationRef}
          />
          <TagPicker
            selectedIds={tagIds}
            onChange={update('tagIds', setTagIds)}
            errors={errors.tagIds}
          />
          <section className={styles.next} aria-labelledby={`${id}-next`}>
            <h2 id={`${id}-next`} className={styles.panelTitle}>
              What happens next
            </h2>
            <ol>
              {nextSteps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
          </section>
        </div>
      </div>

      <div className={styles.footer}>
        <div role="alert" className={styles.formError}>
          <FieldError messages={errors.nonFieldErrors} />
        </div>
        <Link to={cancelTo} className={buttons.secondary}>
          Cancel
        </Link>
        <button type="submit" className={buttons.primary} disabled={sending}>
          {sending ? 'Sending…' : submitLabel}
        </button>
      </div>
    </form>
  )
}
