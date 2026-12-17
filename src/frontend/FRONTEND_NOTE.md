# InfraLine Frontend: Notes

React 19 + Vite + React Router, plain CSS modules. The API is described in `src/BACKEND_NOTE.md`.

## Rules

- Only the frontend owner commits and pushes. AI assistants never do.
- Change only `src/frontend/`. `docs/` and `pa/` are read-only. `src/backend/` needs the group's OK first.
- One screen at a time: build, review, commit, then the next one.
- Never put values from the backend's `.env` in this folder.

## Run it

1. Start the backend on `http://127.0.0.1:8000` (see `src/README.md`).
2. In `src/frontend`: `npm install`, then `npm run dev`.
3. Open `http://localhost:5173`. The port is fixed because the backend's CORS settings only allow this one.

Before every commit: `npm run lint` and `npm run build`.

To use another backend, copy `.env.example` to `.env.local` and change `VITE_API_BASE_URL`.

## Progress

| Step | Screen | Status |
|---|---|---|
| 0 | Login, header and S01 on the real API | Done |
| 1 | S02 Create report | Done |
| 2 | S03 Report detail + S07 Assign pop-up | Done |
| 3 | S04 Edit report | Done |
| 4 | S05 Work order history | Done |
| 5 | S06 Review reports | Done |
| 6 | S08 Maintenance checklist | Done |
| 7 | S09 Work order detail | Done |
| 8 | S10 Close work order (pop-up in S09) | Done |
| 9 | S11 Messages | Done |
| 10 | Notifications (list under the bell) | Connected to the API, ready for review |
| 11 | Profile | Done |

Left before the deadline:

- Check real photos and PDFs with the group's `.env`. The local test backend cannot show them.
- Deploy: see "Deploy on Vercel" below.

## Deploy on Vercel

PA3 ADR-003 chose Vercel. The backend goes first: `src/backend/docs/RELEASE.md`.

1. Import the repository in Vercel and set **Root Directory** to `src/frontend`. The other build settings come from `vercel.json`.
2. Add the environment variable `VITE_API_BASE_URL` = `https://<app>.onrender.com/api` (with `/api`, no `/` at the end) **before** deploying. It is built into the site, so a change needs a new deploy. It is public, so never put a secret in a `VITE_` variable.
3. Deploy, then give the site's address to the backend team for `CORS_ALLOWED_ORIGINS` on Render (`https://...`, no `/` at the end). Until then nobody can log in.
4. Check: log in, press F5 on `/forum` (no 404), and create a report with a photo.

`vercel.json` sends every address that is not a file to `index.html`, because the screens are React routes. Preview deployments get other addresses, which the backend does not allow.

## Where the designs are

| Screen | Wireframe (`docs/design/`) | Behaviour (`pa/PA3/T08-PA3.pdf`) |
|---|---|---|
| S02 | `Wireframes-updated.pdf` p.4 | p.39–41 |
| S03 | `Wireframes-updated.pdf` p.5 requester, p.6 admin, p.7 technician | p.41–43 |
| S04 | `Wireframes-updated.pdf` p.8 | Same as S02, plus `BACKEND_NOTE.md` §3 |
| S05 | `Wireframe.pdf` p.5, 9, 16 (not in the updated file) | `BACKEND_NOTE.md` §5, History |
| S06 | `Wireframes-updated.pdf` p.9 | p.43–45 |
| S07 | `Wireframe.pdf` p.12 | p.46–47 |
| S08 | `Wireframe.pdf` p.11 administrator, p.17 technician (not in the updated file) | `pa/PA2/T08-PA2.pdf` UC-05 (no control table in PA3) |
| S09 | `Wireframes-updated.pdf` p.10 technician, p.11 administrator | p.47–49 |
| S10 | `Wireframe.pdf` p.14 | p.49–51 |
| S11 | `Wireframes-updated.pdf` p.12 requester, p.13 technician | No control table; `BACKEND_NOTE.md` §7, PA4 TC-26 and TC-27 |

Accessibility rules: PA3 §6.3 (p.59). The colours are tokens in `src/index.css`.

## How the code is organised

| Folder | What goes there |
|---|---|
| `src/api/` | Every backend call. `client.js` adds the token and turns errors into `ApiError` (`status`, `code`, `message`, `fields`) |
| `src/context/`, `src/hooks/` | Logged-in user (`useCurrentUser`), loading data (`useAsyncData`), header numbers (`useHeaderCounts`), list filters kept in the address (`useAddressFilters`, S05 and S08), repeating a request while the tab is visible (`usePolling`) |
| `src/components/` | Pieces used by more than one page |
| `src/pages/<screen>/` | One folder per screen, with its own `components/` |

- The token is in `localStorage`. Any 401 logs the user out.
- After an action, show a message with `useFlash()`, e.g. "Your report was sent for review."
- Reuse `buttons.module.css`, `fields.module.css` and `FieldError` in `components/common/`.
- `components/report/` has the parts S03, S06 and S09 share: status badge, facts bar, attachments, closure, activity. `TagOptions` there is the tag choice of S02, S04 and the Edit tags pop-up. `components/assign/AssignDialog.jsx` is S07.
- `RequireUser` in `components/auth/RouteGuards.jsx` protects routes, with an optional list of roles.
- **Reusing something that is not a common component:** write it in the table below, so whoever changes the original knows which screens to check.

## Reused pieces that are not common components

Shared by design, so not listed here: `components/common/`, `components/report/` (for the report screens), `constants/`, `hooks/`. This table lists anything else that a screen imports straight from another component or file, such as a style sheet or a helper made for one screen. If the original changes, check the screens in the first column. If a third screen needs the same, move it to `components/common/`.

| Screen | Reuses | From | How it is used |
|---|---|---|---|
| S08 | Nothing of this kind | – | Checked: it only uses `Avatar`, `ImagePlaceholder`, `constants/domain` and `useCurrentUser` |
| S09 | `StatusBadge.module.css` (`.badge`) | `components/report/` | The solid Closed badge in `WorkOrderSidebar.jsx`. The `StatusBadge` component takes a report status, not a work order status |
| S10 | `AssignDialog.module.css` (`.dialog`, `.form`, `.header`, `.close`, `.footer`) | `components/assign/` | The frame of the pop-up in `CloseOrderDialog.jsx`, so S07 and S10 look the same. A change to the S07 frame changes S10 |
| S03 Edit tags | `AssignDialog.module.css` (same classes) | `components/assign/` | The frame of the pop-up in `EditTagsDialog.jsx` |
| S10 | `countCharacters`, `checkFile` and `MAX_FILES` | `utils/reportValidation.js` (made for reports) | Used by `utils/closeOrderValidation.js`, so the reason length and file checks (JPG, PNG or PDF, 10 MB, 10 files) give the same texts as S02 |

## Decisions

- **Colours** differ from the grey wireframes and PA3 §6.3 (list it in PA5 §2.5); the layout does not. `index.css` holds every colour, corner and shadow.
  - Statuses and priorities get a colour from `data-tone` (`getStatusTone`, `WORK_ORDER_STATUS_TONES` and `PRIORITY_TONES` in `constants/domain.js`). Always show the label too: colour must not be the only cue.
  - Text needs a contrast of at least 4.5:1, field borders and icons 3:1. Check both when a colour changes.
- **Login pages, look:** not in the wireframes. `components/auth/AuthPage.jsx` draws the navy half with the logo on the right; the page puts its form on the left.
- **Login:** each of the three login pages only accepts accounts with its own role. Otherwise it shows the same text as for a wrong password, so it does not reveal the role or that the password was right. This check is in the frontend (`api/auth.js`); the API checks the account's real role on every request. The refused token is not revoked, because the API has one token per account and that would log the person out elsewhere.
- **"Forgot password?"** only says to ask an administrator, because the API has no password reset.
- **Location filter (S01)** lists all campuses from `/locations`, so the list does not change while filtering.
- **"My reports" (S01)** also shows pending and rejected reports, and only there the Status filter offers them.
- **Character counter (S02)** counts a line break as two characters, because that is what the browser sends and the backend counts.
- **Files (S02)** are checked on Submit, not when added (PA3 §6.2.1). The limit of 10 files comes from the backend.
- **Photos on cards (S01, S06, S08, S11)** use `Thumbnail`: the report's first photo, nothing when there is none (or only PDFs), and the crossed box when it fails to load.
- **Photo links (S03)** expire after about 10 minutes, so the page reloads the report every 8 minutes, and once more if a photo fails.
- **States the wireframe does not draw (S03):** rejected (with reason), edit waiting for review, and closed (with closure details). A closed report links back to History.
- **Edit tags, admin (S03):** not in the wireframes; PA2 F08 lets administrators change tags. The button shows on pending and approved reports, but not while an edit waits for review, because the edit has its own tags. It saves at once (`PUT /reports/{id}/tags`). The API does not record it in Activity and sends no notification. Authors change tags with Edit Report.
- **Pending report, admin (S03):** shows "Review this report →", which opens `/review?report=<id>`. S06 should select that report.
- **Edit form (S04)** is the S02 form (`ReportForm`) with `initialValues`. The location dropdowns are filled by looking up the block, floor and room by name. If one was deactivated, the user has to choose the location again.
- **After submitting an edit (S04)** the user goes back to the report, which shows "Your edit is waiting for review." PA3 does not say where to go.
- **History rows (S05)** open S09 for technicians and administrators. Requesters open S03, because the API does not let them read work orders; S03 also shows how the work order was closed.
- **Filters in the address (S05):** e.g. `/history?resolved=true&page=2`. They survive a refresh and "Back to history" (the row passes `backTo` to S03).
- **History shows 8 rows per page (S05).** On windows up to 800 px high the rows are slightly tighter.
- **History shows the last 30 days by default (S05),** as in the wireframe. "Closed: any time" shows everything.
- **After approving (S06)** the admin goes to S08 with the message, as PA3 says. After rejecting, the next report opens.
- **Selected report (S06)** is in the address: `/review?report=<id>`. Without it, the first report in the list opens.
- **Two admins (S06):** if another admin already reviewed the report, the backend answers 409; the page shows that message and opens the next report.
- **Edited reports in the list (S06)** show their new title (`pendingTitle`), but the first submission time, because the list API does not send the new one. The middle column shows both versions.
- **Checklist (S08):** the filters are in the address, e.g. `/checklist?priority=High`, like S05. Each card passes `state.backTo` to S09, so "Back to checklist" can return to the same filters.
  - Each column shows 3 cards, as in the wireframe, and "Show more" adds 3.
  - The administrator text says "see its details or change its status". The wireframe also says priority and technicians, but in the updated S09 those are read-only; they are changed in S03.
  - "You have no work orders at this time." (PA2 UC-05) shows when both columns are empty; with filters on it says "No work orders match your filters."
- **Work order detail (S09):** PA3 wins over the wireframe where they differ: Save changes is disabled until the status is changed, and the status only moves from Assigned to In progress.
  - **States the wireframe does not draw:** closed (no status control, Save or Close; a Closure block as in S03), on hold (`halted`: the requester's edit is being reviewed, no controls, administrators get a link to S06), not found or not assigned (404).
  - **Chat with requester** shows only for technicians of this work order. For a closed one it reads "(read-only)".
  - **Changed meanwhile:** if someone closed the work order or put it on hold, Save shows the backend's message and the page loads again.
  - **Back** returns to the list that passed `state.backTo`, with its filters. Without it: History for a closed work order, otherwise the checklist.
  - **Dates:** "Approved" is when the work order was created; the date next to the requester is the `submitted` entry of `activity`.
- **Close work order (S10)** follows PA3 §6.2.6. The file error texts come from PA3 ("[File name] is larger than 10 MB…"), not the shorter text in the wireframe. The "JPG, PNG or PDF" hint and the limit of 10 files (from the backend) are not in the wireframe.
  - **After closing** the user goes to the checklist (with the filters they came from) and sees "Work order closed." If the email failed, the message also says so; the work order stays closed. With the local test backend this always happens, because it has no Mailjet keys.
  - **Changed meanwhile:** if someone else closed it or it was put on hold, the pop-up closes, the backend's message shows and S09 loads again.
- **Messages (S11):** `/messages?chat=<id>` shows a chat. S03 and S09 link to `/messages?report=<id>`, which finds or starts the chat and then changes the address.
  - **Several technicians:** there is one chat per report and technician, so the requester is asked who to chat with. Not in the wireframe.
  - **Empty chats:** the backend creates a chat when somebody opens it. The list leaves it out until a message is sent.
  - **Polling:** messages every 4 s, the list every 15 s, only while the tab is visible. `useMessages` loads the latest 50 messages instead of using `after`, because `after` never tells that a message was read ("Seen").
  - **Read-only:** when the work order is closed or the technician was taken off it, a sentence replaces the text box.
  - **Back** returns to the report or work order the user came from (`state.from`), which keeps its own "Back" and filters.
  - Enter sends, Shift+Enter starts a new line. Messages are text only (PA3 §8, change 7).
  - While an edit is reviewed, technicians cannot load the report, so the box above the messages shows only its title.
- **Buttons stay in view:** the form buttons (S02, S04), the page numbers (S01, S05), "Show more" (S08) and the pop-up buttons (S07, S10) stick to the bottom; the review panel and queue (S06) and the sidebars (S03, S09) stick to the top while scrolling. Windows up to 800 px high (most laptops) get smaller page margins (`--page-padding-*` and `--heading-gap` in `index.css`) and tighter boxes (`@media (max-height: 800px)`). Checked at 1280x585, 1366x633, 1536x730 and 1920x950.
- **Notifications:** no wireframe, so the list is a small panel under the bell (`NotificationBell`, `NotificationPanel`). Administrators have no bell.
  - A click marks one as read and opens the page from `BACKEND_NOTE.md` §7. "Removed from a work order" opens nothing.
  - **Messages:** the first line opens S11. The number on the bell is unread notifications + unread messages, because the backend sends no notification for a new message.
  - It shows the newest 10; "Show older" adds 10, up to 100 (the API's limit per page). "Mark all as read" also marks the ones that are not shown yet.
  - S03 and S09 load again when a link opens the page you are already on (`key` from `useLocation`).
- **Profile (`/profile`):** no wireframe; it covers `updateProfile()` in PA3 §4.3.1. Everybody opens it by clicking their name in the header, and "← Back" returns to the page they were on (`state.from`). Only the full name and email can be changed. The username and role are read-only in the API, and there is no endpoint for passwords.
- `refreshHeaderCounts()` updates the header numbers right after something changes them: a review decision, a notification or message that was read.

## Left for the backend team

Every endpoint the frontend needs exists. Only the first row is needed, once the app is deployed. The other requests were done on 17/12/2026 (`BACKEND_NOTE.md` §10), so **this frontend needs a backend with those changes: deploy both together.**

| # | What | Why | Until then |
|---|---|---|---|
| 1 | Add the deployed frontend's address to `CORS_ALLOWED_ORIGINS` | Only `localhost:5173` and `127.0.0.1:5173` are allowed by default, so the browser would block every request | Needed on deploy day |
| 2 | Send the date of an edit in `/moderation/reports` | The S06 list shows when the report was first sent | The middle column of S06 shows the edit's date |

Not in the API, so the frontend has no screens for them (`BACKEND_NOTE.md` §9): sign-up, password reset or change, managing users, tags and locations (done in Django admin), deleting reports, files in chat.
