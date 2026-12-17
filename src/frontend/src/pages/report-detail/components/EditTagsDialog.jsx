import { useId, useLayoutEffect, useRef, useState } from 'react'
import dialogFrame from '../../../components/assign/AssignDialog.module.css'
import buttons from '../../../components/common/buttons.module.css'
import { FieldError } from '../../../components/common/FieldError'
import { TagOptions } from '../../../components/report/TagOptions'
import styles from './EditTagsDialog.module.css'

/**
 * Pop-up to change the tags of a report. Opens when it is rendered.
 * @param {{title: string, tagIds: number[]}} props.report
 * @param {(tagIds: number[]) => Promise<void>} props.onSave
 *   closing the pop-up afterwards is up to the caller; a rejected promise shows its errors
 * @param {() => void} props.onClose   Cancel, ×, Esc or a click outside; nothing is saved
 */
export function EditTagsDialog({ report, onSave, onClose }) {
  const [tagIds, setTagIds] = useState(report.tagIds)
  const [errors, setErrors] = useState(null)
  const [saving, setSaving] = useState(false)
  const dialogRef = useRef(null)
  const id = useId()

  const changed =
    tagIds.length !== report.tagIds.length || tagIds.some((tag) => !report.tagIds.includes(tag))

  // Layout effect: closing before the element is removed gives the focus back.
  useLayoutEffect(() => {
    const dialog = dialogRef.current
    if (!dialog.open) dialog.showModal() // also handles Esc and keeps the focus inside
    return () => dialog.close()
  }, [])

  const close = () => {
    if (!saving) onClose()
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    if (saving || !changed) return
    setErrors(null)
    setSaving(true)
    try {
      await onSave(tagIds)
    } catch (error) {
      setErrors(error.fields?.tagIds ?? [error.message])
      setSaving(false)
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className={dialogFrame.dialog}
      aria-labelledby={`${id}-title`}
      onCancel={(event) => {
        event.preventDefault() // closing is done by removing the component
        close()
      }}
      // Browsers close it on a second Esc whatever onCancel says, e.g. while saving.
      onClose={() => dialogRef.current?.showModal()}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) close() // the area around the pop-up
      }}
    >
      <form className={dialogFrame.form} onSubmit={handleSubmit} noValidate>
        <header className={dialogFrame.header}>
          <div>
            <h2 id={`${id}-title`}>Edit tags</h2>
            <p>{report.title}</p>
          </div>
          <button type="button" className={dialogFrame.close} onClick={close} aria-label="Close">
            ×
          </button>
        </header>

        <fieldset className={styles.group}>
          <legend className="visually-hidden">Tags</legend>
          <TagOptions selectedIds={tagIds} onChange={setTagIds} disabled={saving} />
        </fieldset>

        <div role="alert">
          <FieldError messages={errors} />
        </div>

        <footer className={dialogFrame.footer}>
          <button type="button" className={buttons.secondary} onClick={close} disabled={saving}>
            Cancel
          </button>
          <button type="submit" className={buttons.primary} disabled={!changed || saving}>
            {saving ? 'Saving…' : 'Save changes'}
          </button>
        </footer>
      </form>
    </dialog>
  )
}
