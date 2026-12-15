import styles from './FieldError.module.css'

// Error text under a form field. Link it with aria-describedby={id}.
export function FieldError({ id, messages }) {
  if (!messages?.length) return null
  return (
    <div id={id} className={styles.error}>
      {messages.map((message) => (
        <p key={message}>{message}</p>
      ))}
    </div>
  )
}
