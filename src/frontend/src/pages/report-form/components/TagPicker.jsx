import { FieldError } from '../../../components/common/FieldError'
import { TagOptions } from '../../../components/report/TagOptions'
import form from '../ReportForm.module.css'

// Optional tags of a report (S02, S04).
export function TagPicker({ selectedIds, onChange, errors }) {
  return (
    <fieldset className={form.panel}>
      <legend className={form.panelTitle}>Tags</legend>
      <div>
        <TagOptions selectedIds={selectedIds} onChange={onChange} />
        <FieldError messages={errors} />
      </div>
    </fieldset>
  )
}
