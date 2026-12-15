import styles from './SectionTitle.module.css'

// Small grey capitals above a block: "DESCRIPTION", "STATUS", ...
export function SectionTitle({ as: Tag = 'h2', id, children }) {
  return (
    <Tag id={id} className={styles.title}>
      {children}
    </Tag>
  )
}
