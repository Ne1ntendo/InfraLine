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
| 6 | S08 Maintenance checklist | Connected to the API, ready for review |
| – | S09 Work order detail | Static page built (no API calls yet), see below |
| – | S10 Close work order (pop-up in S09) | Static pop-up built (no API calls yet), see below |
| – | S11, notifications list, profile | Not started, see below |

## Screens left to build

Nobody is assigned to these yet. The backend already has the endpoints for all of them (`BACKEND_NOTE.md` §2 and §5).

| Screen | Who | Design | Endpoints | Now |
|---|---|---|---|---|
| S09 Work order detail | Technician, admin | `Wireframes-updated.pdf` p.10 technician, p.11 admin; PA3 p.47 | `GET /work-orders/{id}`, `PATCH …/status` | Static page at `/work-orders/:id`, not connected |
| S10 Close work order (pop-up in S09) | Technician, admin | `Wireframe.pdf` p.14; PA3 p.49 | `POST /work-orders/{id}/close` | Static pop-up in S09, not connected |
| S11 Messages | Requester, technician | `Wireframes-updated.pdf` p.12 requester, p.13 technician | `/conversations`, `/conversations/{id}/messages` | Placeholder at `/messages` |
| Notifications list | Requester, technician | No wireframe, only the bell | `GET /notifications`, `POST /notifications/{id}/read` | The bell shows the number, but clicking it does nothing |
| Profile | All | No wireframe | `GET/PATCH /auth/me` | Nothing yet. Ask the group if it is needed |

Suggested order: S09, S10 (without them a technician cannot start or close work in the app), then notifications, then S11.

When these are built, also change:

- S09: the History rows (see Decisions, S05).

Also left before the deadline:

- Check real photos and PDFs with the group's `.env`. The local test backend cannot show them.
- Deploy: build with `VITE_API_BASE_URL` set to the deployed backend, and make the host send every address to `index.html`, or refreshing `/forum` gives a 404.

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

Colours and accessibility rules: PA3 §6.3 (p.59). The tokens are in `src/index.css`.

## How the code is organised

| Folder | What goes there |
|---|---|
| `src/api/` | Every backend call. `client.js` adds the token and turns errors into `ApiError` (`status`, `code`, `message`, `fields`) |
| `src/context/`, `src/hooks/` | Logged-in user (`useCurrentUser`), loading data (`useAsyncData`), header numbers (`useHeaderCounts`), list filters kept in the address (`useAddressFilters`, S05 and S08) |
| `src/components/` | Pieces used by more than one page |
| `src/pages/<screen>/` | One folder per screen, with its own `components/` |

- The token is in `localStorage`. Any 401 logs the user out.
- After an action, show a message with `useFlash()`, e.g. "Your report was sent for review."
- Reuse `buttons.module.css`, `fields.module.css` and `FieldError` in `components/common/`.
- `components/report/` has the parts S03, S06 and S09 share: status badge, facts bar, attachments, activity. `components/assign/AssignDialog.jsx` is S07.
- `RequireUser` in `components/auth/RouteGuards.jsx` protects routes, with an optional list of roles.
- **Reusing something that is not a common component:** write it in the table below, so whoever changes the original knows which screens to check.

## Reused pieces that are not common components

Shared by design, so not listed here: `components/common/`, `components/report/` (for the report screens), `constants/`, `hooks/`. This table lists anything else that a screen imports straight from another component or file, such as a style sheet or a helper made for one screen. If the original changes, check the screens in the first column. If a third screen needs the same, move it to `components/common/`.

| Screen | Reuses | From | How it is used |
|---|---|---|---|
| S08 | Nothing of this kind | – | Checked: it only uses `Avatar`, `ImagePlaceholder`, `constants/domain` and `useCurrentUser` |
| S09 | `ReportFacts.module.css` (`.facts`) | `components/report/` | The Location, Tags and Approved bar in `WorkOrderMain.jsx`. The `ReportFacts` component is not used: it takes a report and formats a real date, and S09 still shows placeholder text |
| S09 | `StatusBadge.module.css` (`.badge`) | `components/report/` | The dark Closed badge in `WorkOrderSidebar.jsx`. The `StatusBadge` component takes a report status, not a work order status |
| S10 | `AssignDialog.module.css` (`.dialog`, `.form`, `.header`, `.close`, `.footer`) | `components/assign/` | The frame of the pop-up in `CloseOrderDialog.jsx`, so S07 and S10 look the same. A change to the S07 frame changes S10 |
| S10 | `countCharacters` and `checkFile` | `utils/reportValidation.js` (made for reports) | Used by `utils/closeOrderValidation.js`, so the reason length and file checks (JPG, PNG or PDF, 10 MB) give the same texts as S02 |

## Decisions

- **Login:** the account's real role decides the view, whichever of the three login pages was used.
- **"Forgot password?"** only says to ask an administrator, because the API has no password reset.
- **Location filter (S01)** lists all campuses from `/locations`, so the list does not change while filtering.
- **"My reports" (S01)** also shows pending and rejected reports, and only there the Status filter offers them.
- **Character counter (S02)** counts a line break as two characters, because that is what the browser sends and the backend counts.
- **Files (S02)** are checked on Submit, not when added (PA3 §6.2.1). The limit of 10 files comes from the backend.
- **Photo links (S03)** expire after about 10 minutes, so the page reloads the report every 8 minutes, and once more if a photo fails.
- **States the wireframe does not draw (S03):** rejected (with reason), edit waiting for review, and closed (with closure details). A closed report links back to History.
- **Pending report, admin (S03):** shows "Review this report →", which opens `/review?report=<id>`. S06 should select that report.
- **Links to unbuilt screens (S03):** "Open work order" goes to `/work-orders/:id` (S09) and "Chat with technician" to `/messages?report=<id>` (S11). Both are placeholders.
- **Edit form (S04)** is the S02 form (`ReportForm`) with `initialValues`. The location dropdowns are filled by looking up the block, floor and room by name. If one was deactivated, the user has to choose the location again.
- **After submitting an edit (S04)** the user goes back to the report, which shows "Your edit is waiting for review." PA3 does not say where to go.
- **History rows (S05)** open the report (S03) for every role, not S09 as in the screen flow. S09 is not built yet, and the API does not let requesters open work orders. S03 shows how the work order was closed.
  - **When S09 is built,** change the link in `HistoryRow.jsx`: administrators and technicians open S09, requesters keep opening S03. No backend change is needed: the API lets any technician open a closed work order, and gives requesters a 403.
- **Filters in the address (S05):** e.g. `/history?resolved=true&page=2`. They survive a refresh and "Back to history" (the row passes `backTo` to S03).
- **History shows the last 30 days by default (S05),** as in the wireframe. "Closed: any time" shows everything.
- **After approving (S06)** the admin goes to S08 with the message, as PA3 says. After rejecting, the next report opens.
- **Selected report (S06)** is in the address: `/review?report=<id>`. Without it, the first report in the list opens.
- **Two admins (S06):** if another admin already reviewed the report, the backend answers 409; the page shows that message and opens the next report.
- **Edited reports in the list (S06)** show the old title and the first submission time, because the list API does not send the new ones. The middle column shows both versions.
- **Checklist (S08):** the filters are in the address, e.g. `/checklist?priority=High`, like S05. Each card passes `state.backTo` to S09, so "Back to checklist" can return to the same filters.
  - Each column shows 5 cards and "Show more" adds 5. The wireframe draws 3 as an example.
  - The administrator text says "see its details or change its status". The wireframe also says priority and technicians, but in the updated S09 those are read-only; they are changed in S03.
  - "You have no work orders at this time." (PA2 UC-05) shows when both columns are empty; with filters on it says "No work orders match your filters."
  - A card without files has no crossed box, as on the forum.
- **Work order detail (S09) is static:** it shows the wireframe with placeholder text ("[Report title]", "[WO-ID]") and makes no API calls. The role from `useCurrentUser` picks the technician or administrator version; only technicians get "Chat with requester" (the API gives administrators a 403 on chat). Code is in `src/pages/work-order/`.
  - **`?state=` (static only):** `/work-orders/1?state=assigned`, `?state=in_progress` (default, as in the wireframe) or `?state=closed`. Remove it when the page is connected; the state then comes from `status` in the work order.
  - **Status control:** follows PA3 §6.2.5. The status only moves forward from Assigned to In progress, and Save changes is disabled until the status is changed. The wireframe draws Save as enabled, PA3 wins. Saving only shows "Status updated." and keeps the new status in the page.
  - **Closed view (not drawn in the wireframe):** no status control, Save or Close Work Order; a dark Closed badge in the sidebar; a Closure block (resolved or not, who, when, reason, attachments, as in S03); the chat button reads "Chat with requester (read-only)". "Back to history" shows when the page is opened with `state.backTo` starting with `/history`.
  - **Header:** `AppHeader.jsx` now highlights Maintenance Checklist on `/work-orders/…`, or History when `state.backTo` is a History address.
  - **Close Work Order** opens the S10 pop-up (see the S10 entry below). It is hidden in the closed view.
  - **Still to connect:** load the work order with `GET /work-orders/{id}` (loading, error, 404 and "no access" states); show real requester, approval time, description, tags, photos (`AttachmentList`, with `useFreshPhotoLinks`, links expire) and the administrator's notes ("No notes." when empty); fill the technician list and mark the signed-in technician "(you)"; save the status with `PATCH /work-orders/{id}/status` (`{ "status": "in_progress" }`, disable Save while sending, show the 409 message and reload); take the closed view from `status === 'closed'` and the closure from the work order; point "Chat with requester" at the real report id (`/messages?report=<reportId>`); change the S05 History link as described under Decisions, S05.
  - **Also needed (found when checking against PA3 and the backend):** a technician can open an assigned work order that is `halted` (an edit is being reviewed), e.g. from a notification. Hide the status control and Close Work Order then and say it is on hold, because the backend answers 409. Show every tag in the chips, or none when there are no tags (now `tags[0]`). "Back to checklist" should use `state.backTo`.
- **Close work order (S10) is static:** the pop-up is `src/pages/work-order/components/CloseOrderDialog.jsx` and opens from S09. It follows PA3 §6.2.6 and `Wireframe.pdf` p.14.
  - **Checks** (`src/utils/closeOrderValidation.js`): reason required, at most 500 characters; files must be JPG, PNG or PDF and at most 10 MB each; with Yes selected (the default) at least one file is required. The file error texts come from PA3 ("[File name] is larger than 10 MB…"), not the shorter text in the wireframe's annotation. The dashed "Error messages" box in the wireframe is a note, not part of the screen. Under "+ Add file" there is a small "JPG, PNG or PDF" hint that the wireframe does not draw.
  - **Static close:** a valid form shows "Work order closed." and goes to `/checklist`. Nothing is closed or sent.
  - **Still to connect:** send `POST /work-orders/{id}/close` as multipart with `reason`, `resolved` (`true` or `false`) and `files`; disable both buttons and show "Closing…" while sending (S07 does this); show the backend's field errors under the fields and other errors above the buttons; after success go to `/checklist` with the message; the answer has `emailStatus`, and a failed email does not undo the closing, so show a short notice for it; add the limit of 10 files (the backend has the same limit as S02; S10 does not check it yet); make the S09 chat and Close buttons use the real work order.
- `refreshHeaderCounts()` updates the number next to "Review Reports" right after a decision.

## Left for the backend team

Every endpoint the frontend needs exists. These are small fixes and one deploy setting; nothing here blocks the frontend, except the first one once the app is deployed.

| # | What | Why | Until then |
|---|---|---|---|
| 1 | Add the deployed frontend's address to `CORS_ALLOWED_ORIGINS` | Only `localhost:5173` and `127.0.0.1:5173` are allowed by default, so the browser would block every request | Needed on deploy day |
| 2 | Record priority changes in the report's `activity` | PA3 p.43 says a priority change is added to Activity | S03 does not show them |
| 3 | Add a link to the first photo in the lists (`/forum/reports`, `/moderation/reports`), e.g. `thumbnailUrl` or `null` | They send only `photoCount`, which also counts PDFs | Cards show a crossed box |
| 4 | Add `scope=assigned` to `/forum/reports` | "Assigned to me" on S01 loads every forum report and filters in the browser, which gets slow with many reports | Works, but slow |
| 5 | Send the new title and date of an edited report in `/moderation/reports` | S06 is the list of things to review, but shows the old title | The middle column of S06 shows both versions |
| 6 | Login: send `nonFieldErrors`, as documented, instead of `non_field_errors` | The docs and the API differ | `client.js` accepts both |

Not in the API, so the frontend has no screens for them (`BACKEND_NOTE.md` §9): sign-up, password reset or change, managing users, tags and locations (done in Django admin), deleting reports, files in chat.
