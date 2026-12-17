import { useState } from 'react'
import { setReportTags } from '../../../api/reports'
import { useFlash } from '../../../hooks/useFlash'
import styles from '../ReportDetailPage.module.css'
import { EditTagsDialog } from './EditTagsDialog'

// Administrator: change the tags (PA2 F08). `onFailed` reloads the report, because
// it may have changed in the meantime.
export function EditTagsControl({ report, onUpdated, onFailed }) {
  const showFlash = useFlash()
  const [open, setOpen] = useState(false)

  const save = async (tagIds) => {
    try {
      onUpdated(await setReportTags(report.id, tagIds))
      showFlash('Tags updated.')
    } catch (error) {
      if (error.status !== 409) throw error // shown in the pop-up
      showFlash(error.message)
      onFailed()
    }
    setOpen(false)
  }

  return (
    <>
      <button type="button" className={styles.editTags} onClick={() => setOpen(true)}>
        Edit tags
      </button>
      {open && <EditTagsDialog report={report} onSave={save} onClose={() => setOpen(false)} />}
    </>
  )
}
