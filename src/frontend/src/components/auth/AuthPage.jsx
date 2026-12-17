import { Logo } from '../common/Logo'
import styles from './AuthPage.module.css'

// Campus buildings in the line style of the logo, standing on one ground line.
function Skyline() {
  return (
    <svg className={styles.skyline} viewBox="0 0 600 200" aria-hidden="true" focusable="false">
      <g
        fill="none"
        stroke="currentColor"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M0 198 H600" />
        {/* Walls and roofs */}
        <path d="M40 198 V98 H120 V198 M150 198 V48 L205 10 L260 48 V198 M290 198 V118 H380 V198 M410 198 V72 H480 V198 M506 198 V128 L540 102 L574 128 V198" />
        {/* Doors */}
        <path d="M70 198 V170 H90 V198 M190 198 V160 H220 V198 M324 198 V168 H346 V198 M435 198 V170 H455 V198 M530 198 V170 H550 V198" />
        {/* Windows */}
        <path d="M58 114 H72 V128 H58 Z M88 114 H102 V128 H88 Z M58 142 H72 V156 H58 Z M88 142 H102 V156 H88 Z" />
        <path d="M174 70 H190 V86 H174 Z M220 70 H236 V86 H220 Z M174 110 H190 V126 H174 Z M220 110 H236 V126 H220 Z" />
        <path d="M308 136 H322 V150 H308 Z M348 136 H362 V150 H348 Z" />
        <path d="M425 90 H437 V102 H425 Z M453 90 H465 V102 H453 Z M425 116 H437 V128 H425 Z M453 116 H465 V128 H453 Z M425 142 H437 V154 H425 Z M453 142 H465 V154 H453 Z" />
        <path d="M533 134 H547 V148 H533 Z" />
      </g>
    </svg>
  )
}

// The log in pages: the form or role choice on the left, InfraLine on the right.
// `data-full-page` removes the margins of the other pages (App.css).
export function AuthPage({ children }) {
  return (
    <div className={styles.page} data-full-page>
      <div className={styles.content}>{children}</div>
      <aside className={styles.brand} aria-label="About InfraLine">
        <p className={styles.name}>
          <Logo size={44} />
          InfraLine
        </p>
        <div className={styles.intro}>
          <p className={styles.tagline}>Report&nbsp;it. Track&nbsp;it. Get&nbsp;it&nbsp;fixed.</p>
          <p>Tell us what is broken on campus and follow the repair from start to finish.</p>
        </div>
        <Skyline />
      </aside>
    </div>
  )
}
