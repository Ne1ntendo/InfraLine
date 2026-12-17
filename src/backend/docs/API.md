# InfraLine API reference

Base URL: the Render URL. All paths start with `/api`. Bodies and responses are JSON
(camelCase) except the endpoints marked **multipart**. Every endpoint needs a login
unless it says *Public*.

## Conventions

**Authentication.** `POST /api/auth/login` returns a token. Send it on every request:
`Authorization: Token <token>`. Tokens do not expire; they stop working after logout, a
password change, or when the account is not ACTIVE. No cookies are used, so there is no CSRF
handling and `credentials: 'include'` is not needed.

**Errors.** Every error has this shape:

```json
{ "error": { "code": "validation_error", "message": "Please check the submitted fields.",
             "fields": { "title": ["Please enter a title."] } } }
```

`fields` only appears for `validation_error` (400). Show the messages as they are: they are
the texts from the design documents. Other errors have `code` and `message` only.

| Status | `code` | Meaning |
|---|---|---|
| 400 | `validation_error` | Bad input. `fields` maps each field to its messages. File problems use the key `files`; fields not tied to one input use `nonFieldErrors`. |
| 401 | `not_authenticated` / `authentication_failed` | Missing, wrong or revoked token. Send the user to the login page. |
| 403 | `permission_denied` | Logged in, but this role may not do it. |
| 404 | `not_found` | Missing, **or hidden from you**. The API never reveals that something you may not see exists. |
| 409 | `report_not_pending`, `report_not_editable`, `report_has_pending_edit`, `work_order_not_open`, `work_order_not_reassignable`, `invalid_status_change`, `chat_not_available`, `conversation_read_only` | The action is not allowed in the current state. Reload and show `message`. |
| 413 | `payload_too_large` | Body over 1 MB (JSON) or about 101 MB (uploads). |
| 429 | `throttled` | Too many login attempts. Wait `Retry-After` seconds. |
| 500 | `server_error` | Unexpected. Show a generic message. |
| 503 | `storage_unavailable` | File storage is down. Retry. |
| 507 | `storage_full` | The 800 MB quota is used up. |

**Pagination.** Lists accept `page` (default 1) and `pageSize` (default 10, max 100) and return
`{ "items": [...], "total": 42, "page": 1, "pageCount": 5 }`. A page number out of range is
clamped, not an error. `GET /locations`, `/tags` and `/forum/locations` return plain arrays.

**Dates** are ISO 8601 with a time zone. **IDs** are integers.

**Uploads.** Fields named `files`, repeated once per file. JPG, PNG or PDF, at most 10 MB each
(the type is read from the file contents, not its name) and at most 10 files per request.
In multipart bodies send list fields by repeating the key (`tagIds=1&tagIds=2`). Attachment
`url`s are signed links that expire after about 10 minutes and are `null` if signing failed;
load them when needed rather than storing them.

**Polling** (no websockets): `GET /header-counts` every 30 s; `GET /notifications` when the
bell opens; in an open chat `GET /conversations/{id}/messages?after=<last message id>` every
3-5 s; the chat list every 15 s.

## Enums

| Name | Values |
|---|---|
| `role` | `REQUESTER`, `TECHNICIAN`, `ADMINISTRATOR` |
| report `status` | `pending`, `approved`, `rejected`, `archived`, `closed` |
| `priority` | `Low`, `Medium`, `High` (`null` until set) |
| work order `status` | `assigned`, `in_progress`, `closed`, `halted`, `archived` |
| attachment `type` | `image`, `document`, `other` |
| notification `type` | `report_approved`, `report_rejected`, `technician_assigned`, `technician_unassigned`, `priority_updated`, `work_order_halted`, `work_order_restored` |
| activity `type` | `submitted`, `approved`, `rejected`, `edited`, `edit_approved`, `edit_rejected`, `status` |
| `readOnlyReason` | `work_order_closed`, `technician_unassigned`, `null` |
| `emailStatus` | `pending`, `sent`, `failed`, `null` |

## Shapes

**Person**: `{ "id": 3, "fullName": "An" }`

**Location**: `{ "id", "campusId", "campus", "block", "floor", "room", "path": "Campus › Block › Floor › Room" }` (levels below the chosen one are `null`)

**Attachment**: `{ "id", "fileName", "fileSize", "type", "url" }`

**Report summary** (forum and moderation lists): `id, title, description, requesterId, requester (Person), tags [names], tagIds, location, createdAt, isUpdated, isEdited, pendingTitle, status, priority, workOrderStatus, technicianIds, technicians [Person], photoCount`. `isUpdated` = the title shows "[Updated]"; `isEdited` = an edit waits for review (the EDITED tag in S06); `pendingTitle` is then the new title (otherwise `null`), while `title` keeps the old one until approval. These two lists also send `thumbnailUrl`, a signed link to the report's first photo, or `null` (no photo, only PDFs, or storage is down).

**Report detail**: summary plus `updatedAt, rejectionReason, attachments [Attachment], workOrder {id, status, createdAt} | null, closure | null, pendingRevision | null, activity [...]`.
`closure` = `{ resolved, reason, closedBy, closedAt, attachments }`. `activity` is newest first: `{ type, at, by (Person), fromStatus, toStatus, fromPriority, toPriority }`; the last two are only set when `type` is `priority`. `pendingRevision` (only when `isEdited`) = `{ id, revisionNumber, title, description, location, tags, tagIds, newAttachments, removedAttachmentIds, changedFields, submittedAt, submittedBy }`.

**Work order summary**: `id, reportId, title, status, priority, location, tags, tagIds, requester, technicianIds, technicians, assignedBy, photoCount, createdAt, startedAt, closedAt, resolved, closedBy`. `GET /work-orders` also sends `thumbnailUrl`, as for reports; `/history` does not.
**Work order detail**: summary plus `description, notes, attachments, closure, activity`.

**Notification**: `{ id, type, title, content, reportId, workOrderId, isRead, readAt, createdAt }`

**Conversation**: `{ id, report {id, title}, counterpart {id, fullName, role}, lastMessage | null, unreadCount, readOnly, readOnlyReason, createdAt }`
**Message**: `{ id, conversationId, senderId, senderName, isMine, content, sentAt, readAt }`

---

## Auth

### POST /api/auth/login
*Public. Rate limited per IP and per identifier (429 `throttled`).* Body `{ "identifier": "email or username", "password": "..." }`.
200 → `{ "token": "...", "user": { id, username, fullName, email, role } }`. 400 for wrong credentials and for inactive or suspended accounts (the message does not say which).

### POST /api/auth/logout
Any role. Revokes the token. 204, no body.

### GET /api/auth/me
Any role. → `{ id, username, fullName, email, role }`.

### PATCH /api/auth/me
Any role. Body: `fullName` (max 150) and/or `email` (unique). `username` and `role` are read-only and ignored. → the updated user.

### GET /api/users
Administrator. Active users, by name. Query `role=TECHNICIAN` (for the assign pop-up). Paginated list of `{ id, username, fullName, email, role }`.

## Catalog

### GET /api/locations
Any role. Query `parent=<id>`; without it, the campuses. Not paginated. → `[ { id, name, description, imageUrl, parentId, level, hasChildren } ]`. Drives the Campus > Block > Floor > Room dropdowns; a report may stop at any level.

### GET /api/tags
Any role. Not paginated. → `[ { id, name, description } ]`.

## Reports

### POST /api/reports
Requester. **multipart**: `title` (max 255), `description` (max 2000), `locationId` (required, selectable), `tagIds` (optional, repeated), `files` (optional). 201 → Report detail with `status: "pending"` and `priority: null`. Any `status`, `priority` or `requesterId` sent is ignored.

### GET /api/reports/{id}
Any role. Report detail. Administrators see every report. Others see forum reports, closed reports and their own; anything else is 404.

### PUT /api/reports/{id}/tags
Author or administrator (others 403). Body `{ "tagIds": [1, 2] }` (may be empty). → Report detail.

### POST /api/reports/{id}/revisions
Requester, author only (UC-02). **multipart**: the whole form again (`title`, `description`, `locationId`, `tagIds`, `files`) plus `removeAttachmentIds` (repeated). 201 → Report detail. The report keeps its id; the old version stays visible and its work order is halted until an administrator decides. 400 `nonFieldErrors: ["Nothing was changed."]` if nothing differs; 409 `report_not_editable` / `report_has_pending_edit`.

### POST /api/reports/{id}/approve
Administrator. Body `{ "priority": "High", "technicianIds": [4, 5], "notes": "optional, max 500" }`. Priority and at least one active technician are required; one request creates the work order. For a report with a pending edit, every field is optional and defaults to the current values. → Report detail. 409 `report_not_pending`.

### POST /api/reports/{id}/reject
Administrator. Body `{ "reason": "max 500, required" }`. Rejecting an edit restores the old version and its work order. → Report detail. 409 `report_not_pending`.

### PATCH /api/reports/{id}/priority
Administrator. Body `{ "priority": "Low|Medium|High" }`. Notifies the author and assigned technicians if the report is already approved. Added to `activity` once there is a work order. → Report detail.

### GET /api/moderation/reports
Administrator (S06). Pending reports. Query `sort=oldest|newest` (default oldest). Paginated Report summaries.

## Forum

### GET /api/forum/reports
Any role (S01). Query: `scope=all|mine|assigned`, `category=<tag name>`, `status=assigned|in_progress|pending|rejected`, `campus=<location id>`, `search`, `sort=newest|oldest|priority`, `page`, `pageSize`. `all` = approved reports with an open work order; `mine` = your own reports still in play, including pending and rejected ones; `assigned` = forum reports whose work order is assigned to you now. Paginated Report summaries.

### GET /api/forum/counts
Any role. Same filters as the list. → `{ "total": 12, "byStatus": { assigned, in_progress, pending, rejected }, "byCategory": { "Electrical": 4, ... } }`. Each facet ignores its own filter, so the numbers stay useful while filtering.

### GET /api/forum/locations
Any role. Same filters. → `[ { id, name, count } ]`: campuses that have reports, for the campus filter.

## Work orders

### GET /api/work-orders
Technician (own work orders) or administrator (all) (S08). Open work orders only. Query: `status=assigned|in_progress`, `priority`, `technician=<id>` (administrators), `search` (title, room, or an id like `WO-12`), `sort=priority|newest|oldest`. Paginated Work order summaries.

### GET /api/work-orders/{id}
Technician (assigned to it, or any closed one) or administrator. Work order detail. Others get 404.

### PATCH /api/work-orders/{id}/status
Assigned technician or administrator. Body `{ "status": "in_progress" }`. Only assigned → in_progress; repeating it is allowed. Use `/close` to finish. → Work order detail. 409 `invalid_status_change`, `work_order_not_open`.

### POST /api/work-orders/{id}/close
Assigned technician or administrator (S10). **multipart**: `reason` (required, max 500), `resolved` (`true`/`false`, required), `files` (at least one when `resolved` is true). Closes the work order and its report; both are kept and move to History. Sends the closure email after the commit. A failed email never undoes the closure. → Work order detail plus `emailStatus`. 409 `work_order_not_open`.

### PUT /api/work-orders/{id}/assignments
Administrator (S07 from S03). Body `{ "technicianIds": [4, 5], "notes": "optional" }`; this **replaces** the technician list (at least one). Leaving `notes` out keeps the current notes. Notifies added and removed technicians. → Report detail. 409 `work_order_not_reassignable`.

## History

### GET /api/history
Any role (S05). Closed work orders. Query: `search` (title or work order id), `resolved=true|false`, `campus`, `category`, `days` (closed within N days), `sort=newest|oldest`. Paginated Work order summaries (`closedBy`, `closedAt`, `resolved`).

### GET /api/history/counts
Any role. Same filters except `resolved`. → `{ "all": 9, "resolved": 7, "notResolved": 2 }`.

## Notifications

### GET /api/notifications
Any role. Your own, newest first. Query `unread=true|false`. Paginated Notifications.

### POST /api/notifications/{id}/read
Any role, your own only (others' return 404). Marks it read (the first read time is kept). → Notification.

### POST /api/notifications/read-all
Any role. Marks all your own unread notifications as read. → `{ "marked": 3 }`.

### GET /api/header-counts
Any role. → `{ "unreadNotifications": 2, "pendingReviews": 5, "unreadMessages": 1 }`. `pendingReviews` is 0 for non-administrators.

## Chat (requester and technician only; administrators get 403)

### GET /api/conversations
Your chats, latest activity first. Query `reportId`, `page`, `pageSize`. Paginated Conversations.

### POST /api/conversations
Body `{ "reportId": 12, "technicianId": 4 }`. Requesters must send `technicianId` (an assigned technician); technicians omit it. 201 when created, 200 when the chat already exists → Conversation. One chat per report and technician. 409 `chat_not_available` if the report has no active work order.

### GET /api/conversations/{id}/messages
Participants only (others 404). Query: `after=<message id>` (newer, for polling), `before=<id>` (older), `limit` (default 50, max 100); neither = the latest `limit`. Oldest first. Opening them marks the other person's messages as read. → `{ "items": [Message], "hasMore": false, "readOnly": false, "readOnlyReason": null }`.

### POST /api/conversations/{id}/messages
Participants only. Body `{ "content": "max 2000, not blank" }`. 201 → Message. 409 `conversation_read_only` once the work order is closed or the technician is unassigned. Messages are text only.

## Health

### GET /api/health
*Public.* `{ "status": "ok" }`, or 503 `{ "status": "error" }` if the database is unreachable. Not redirected to HTTPS, so Render can use it as the health check.