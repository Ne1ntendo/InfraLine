# InfraLine Backend: Frontend Handover

InfraLine is a campus infrastructure fault reporting system. Requesters report problems, administrators review them and assign technicians, technicians do the work and close it.

This document covers what you need to build the frontend. The backend is Django REST Framework with PostgreSQL and file storage on Supabase, hosted on Render. **The frontend talks only to this API, never to Supabase directly.**

## Contents

1. [Getting started](#1-getting-started)
2. [Roles and screens](#2-roles-and-screens)
3. [Workflows](#3-workflows)
4. [Conventions](#4-conventions)
5. [API reference](#5-api-reference)
6. [Data shapes and enums](#6-data-shapes-and-enums)
7. [Notifications, chat and polling](#7-notifications-chat-and-polling)
8. [Pitfalls](#8-pitfalls)
9. [Not provided by the API](#9-not-provided-by-the-api)
10. [Change log](#10-change-log)

---

## 1. Getting started

| Item | Value |
|---|---|
| Base URL (hosted) | `https://<app>.onrender.com/api` (ask the backend team) |
| Base URL (local) | `http://127.0.0.1:8000/api` |
| Health check | `GET /health` returns `{ "status": "ok" }` |
| Allowed origins (default) | `http://localhost:5173`, `http://127.0.0.1:5173` |

- Run your dev server on port **5173**. Other origins are blocked by CORS until the backend team adds them.
- Send your production URL to the backend team once you have it.
- If the service is on Render's free plan, the first request after about 15 idle minutes can take up to a minute. Show a loading state.
- The hosted API uses the real database. Use test accounts and test data only.

**Accounts.** There is no sign-up. Ask the backend team for one test account per role (two technicians are useful for testing assignment).

### Running the backend locally (optional)

From the folder containing `manage.py`, with `DEBUG=True` in `.env` and `DATABASE_URL` unset (this uses a local SQLite file):

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_catalog
python manage.py seed_demo_reports
python manage.py runserver
```

Demo users, all with password `Passw0rd!` (local only): `demo_admin`, `demo_requester1`, `demo_requester2`, `demo_technician`, `demo_technician2`.

File uploads need the Supabase storage variables. Without them, requests with files return `503 storage_unavailable`.

---

## 2. Roles and screens

Each user has one role: `REQUESTER`, `TECHNICIAN` or `ADMINISTRATOR`. Use `user.role` to decide which menus and buttons to show. The server enforces permissions too.

| Screen | Who | Main endpoints |
|---|---|---|
| Login | Everyone | `POST /auth/login` |
| S01 Forum | All roles | `/forum/reports`, `/forum/counts`, `/forum/locations` |
| S02 Create report | Requester | `/locations`, `/tags`, `POST /reports` |
| S03 Report detail | All roles | `GET /reports/{id}`, tags, priority, assignments |
| S04 Edit report | Requester (author) | `POST /reports/{id}/revisions` |
| S05 History | All roles | `/history`, `/history/counts` |
| S06 Moderation queue | Administrator | `/moderation/reports`, approve, reject |
| S07 Assign pop-up | Administrator | `GET /users?role=TECHNICIAN`, `PUT /work-orders/{id}/assignments` |
| S08 Checklist | Technician, administrator | `GET /work-orders` |
| S09 Work order detail | Technician, administrator | `GET /work-orders/{id}`, status |
| S10 Close work order | Technician, administrator | `POST /work-orders/{id}/close` |
| Notifications | All roles | `/notifications`, `/header-counts` |
| Chat | Requester, technician | `/conversations` |
| Profile | All roles | `GET/PATCH /auth/me` |

---

## 3. Workflows

### Report and work order lifecycle

| Event | Report `status` | Work order `status` |
|---|---|---|
| Requester submits | `pending` | none yet |
| Admin rejects | `rejected` (final) | none |
| Admin approves (priority + technicians) | `approved` | `assigned` |
| Technician starts | `approved` | `in_progress` |
| Technician or admin closes | `closed` | `closed` |
| Author edits an approved report | `pending` | `halted` |
| Admin approves the edit | `approved` | `assigned` |
| Admin rejects the edit | `approved` | back to what it was before |

### Editing an approved report

- Only the author can edit, and only while the report is `approved` with an open work order.
- While the edit waits: `isEdited` is `true`, the report's own fields still hold the **old** version, and `pendingRevision` holds the new one. `changedFields` tells you what differs.
- While it waits, the report is **hidden from the forum and from everyone except its author and administrators**. The work order also leaves the checklist.
- After an edit is approved, `isUpdated` is `true`. Show "[Updated]" next to the title.
- Rejected reports and reports awaiting their first review cannot be edited.

### Which buttons to show

| Action | Show when |
|---|---|
| Approve / Reject | Admin, report `pending` |
| Change priority | Admin, report `pending` or `approved` |
| Change tags | Admin: `pending` or `approved`. Author: `pending`. Never while `isEdited` |
| Edit report | Author, `approved`, open work order, not `isEdited` |
| Reassign technicians | Admin, work order `assigned` or `in_progress` |
| Start work | Assigned technician or admin, work order `assigned` |
| Close work order | Assigned technician or admin, work order `assigned` or `in_progress` |
| Start a chat | Requester or assigned technician, work order `assigned`, `in_progress` or `halted` |

---

## 4. Conventions

**Authentication.** Log in, store the token, and send `Authorization: Token <token>` on every request except login and health. Note the word is `Token`, not `Bearer`. Tokens do not expire, but stop working after logout, a password change, or account deactivation. No cookies or CSRF handling are needed.

**Format.** JSON with camelCase keys, except the uploads marked *multipart*. IDs are integers. **Paths have no trailing slash** (`/reports/5`, not `/reports/5/`).

**Dates** are ISO 8601 with an offset (it may be `+00:00` or `+07:00`). Parse them as dates and format in the user's time zone.

**Errors** all have this shape:

```json
{ "error": { "code": "validation_error", "message": "Please check the submitted fields.",
             "fields": { "title": ["Please enter a title."] } } }
```

`fields` appears only for `validation_error`. Show the messages as they are. Form-wide errors use `nonFieldErrors`; file errors use `files`.

| Status | `code` | What to do |
|---|---|---|
| 400 | `validation_error` | Show messages next to the fields |
| 401 | `not_authenticated`, `authentication_failed` | Clear the token, go to login |
| 403 | `permission_denied` | This role may not do it |
| 404 | `not_found` | Missing **or hidden from this user** |
| 409 | `report_not_pending`, `report_not_editable`, `report_has_pending_edit`, `work_order_not_open`, `work_order_not_reassignable`, `invalid_status_change`, `chat_not_available`, `conversation_read_only` | Show `message` and reload the data |
| 413 | `payload_too_large` | See Pitfalls |
| 429 | `throttled` | Too many login attempts; show `message` |
| 500 | `server_error` | Generic error |
| 503 | `storage_unavailable` | Offer retry |
| 507 | `storage_full` | Tell the user to contact an administrator |

**Pagination.** Send `page` (default 1) and `pageSize` (default 10, max 100). Response:

```json
{ "items": [], "total": 42, "page": 1, "pageCount": 5 }
```

An out-of-range page is clamped to a valid one, not an error. `/locations`, `/tags` and `/forum/locations` return plain arrays.

**Uploads** (multipart). Repeat the field `files` once per file. JPG, PNG or PDF only (checked by content, not file name), 10 MB each, 10 files at most. Repeat list fields too: `tagIds=1&tagIds=2`.

### Example API helper

```js
const BASE = import.meta.env.VITE_API_URL; // e.g. http://127.0.0.1:8000/api

export async function api(path, { method = 'GET', body } = {}) {
  const headers = {};
  const token = localStorage.getItem('token');
  if (token) headers.Authorization = `Token ${token}`;

  // For FormData the browser must set Content-Type itself.
  const isForm = body instanceof FormData;
  if (body && !isForm) headers['Content-Type'] = 'application/json';

  const res = await fetch(BASE + path, {
    method,
    headers,
    body: isForm ? body : body && JSON.stringify(body),
  });
  if (res.status === 204) return null;

  const data = await res.json().catch(() => null);
  if (!res.ok) throw { status: res.status, ...(data?.error ?? { code: 'network', message: 'Request failed.' }) };
  return data;
}
```

```js
const form = new FormData();
form.append('title', title);
form.append('description', description);
form.append('locationId', locationId);
tagIds.forEach((id) => form.append('tagIds', id));
files.forEach((file) => form.append('files', file));
await api('/reports', { method: 'POST', body: form });
```

---

## 5. API reference

"Any" means any logged-in user.

### Auth and users

| Method and path | Who | Request | Response |
|---|---|---|---|
| `POST /auth/login` | Public | `{ identifier, password }` (email or username) | `{ token, user }` |
| `POST /auth/logout` | Any | none | 204 |
| `GET /auth/me` | Any | none | User |
| `PATCH /auth/me` | Any | `{ fullName?, email? }` | User |
| `GET /users` | Admin | `role`, `page`, `pageSize` | Paginated active Users |

Wrong passwords and inactive accounts give the same 400 message.

### Catalog

| Method and path | Who | Request | Response |
|---|---|---|---|
| `GET /locations` | Any | `parent=<id>`; omit for campuses | Array of Location nodes |
| `GET /tags` | Any | none | `[{ id, name, description }]` |

Build the Campus > Block > Floor > Room dropdowns by loading children when a parent is picked. Use `hasChildren` to decide whether to show the next one. A report may stop at any level.

### Reports

| Method and path | Who | Request | Response |
|---|---|---|---|
| `POST /reports` | Requester | *multipart*: `title` (max 255), `description` (max 2000), `locationId`, `tagIds?`, `files?` | 201 Report detail |
| `GET /reports/{id}` | Any (visibility rules) | none | Report detail |
| `PUT /reports/{id}/tags` | Author, admin | `{ tagIds: [] }` | Report detail |
| `POST /reports/{id}/revisions` | Author | *multipart*: full form again, plus new `files` and `removeAttachmentIds` | 201 Report detail |
| `POST /reports/{id}/approve` | Admin | `{ priority, technicianIds, notes? }` (notes max 500) | Report detail |
| `POST /reports/{id}/reject` | Admin | `{ reason }` (required, max 500) | Report detail |
| `PATCH /reports/{id}/priority` | Admin | `{ priority }` | Report detail |
| `GET /moderation/reports` | Admin | `sort=oldest\|newest`, `page`, `pageSize` | Paginated Report summaries |

- When approving an **edit**, all approve fields are optional. Omit what you don't want to change; do not send an empty `technicianIds`.
- When submitting an edit, send all of `title`, `description`, `locationId` and `tagIds`, changed or not. Omitting `tagIds` removes all tags.

**Visibility.** Admins see every report. Others see forum reports, closed reports and their own.

### Forum

| Method and path | Response |
|---|---|
| `GET /forum/reports` | Paginated Report summaries |
| `GET /forum/counts` | `{ total, byStatus: { assigned, in_progress, pending, rejected }, byCategory: { "<tag name>": n } }` |
| `GET /forum/locations` | `[{ id, name, count }]` (campuses, for the filter) |

All three take the same query parameters:

| Parameter | Values |
|---|---|
| `scope` | `all` (default: approved with an open work order), `mine` (your reports that are not closed), `assigned` (forum reports whose work order is assigned to you now) |
| `status` | `assigned`, `in_progress`, `pending`, `rejected` (the last two only return results with `scope=mine`) |
| `category` | Tag **name**, not ID (URL-encode it, e.g. `IT / Network`) |
| `campus` | Campus location ID |
| `search` | Matches title, description, location name |
| `sort` | `newest` (default), `oldest`, `priority` |

In `/forum/counts`, the status and category filters are ignored so the filter badges stay useful.

### Work orders

| Method and path | Who | Request | Response |
|---|---|---|---|
| `GET /work-orders` | Technician (own), admin (all) | `status`, `priority`, `technician` (admin), `search`, `sort=priority\|newest\|oldest` | Paginated Work order summaries, open ones only |
| `GET /work-orders/{id}` | Assigned technician, admin; any technician if closed | none | Work order detail |
| `PATCH /work-orders/{id}/status` | Assigned technician, admin | `{ "status": "in_progress" }` | Work order detail |
| `POST /work-orders/{id}/close` | Assigned technician, admin | *multipart*: `reason` (max 500), `resolved` (`true`/`false`), `files` | Work order detail + `emailStatus` |
| `PUT /work-orders/{id}/assignments` | Admin | `{ technicianIds, notes? }` | **Report** detail |

- The default sort for the checklist is `priority`. `search` accepts a title, room name or `WO-12`.
- `files` is required when `resolved` is `true`.
- `assignments` **replaces** the whole technician list, so send everyone who should stay.
- Closing emails the requester. A failed email does not undo the closure.

### History (closed work orders)

| Method and path | Who | Request | Response |
|---|---|---|---|
| `GET /history` | Any | `search`, `resolved=true\|false`, `campus`, `category`, `days`, `sort=newest\|oldest` | Paginated Work order summaries |
| `GET /history/counts` | Any | same, without `resolved` | `{ all, resolved, notResolved }` |

Requesters cannot call `GET /work-orders/{id}`. For their history detail page, use `reportId` with `GET /reports/{id}`, which includes `closure`.

### Notifications

| Method and path | Request | Response |
|---|---|---|
| `GET /notifications` | `unread=true\|false`, `page`, `pageSize` | Paginated Notifications, newest first |
| `POST /notifications/{id}/read` | none | Notification |
| `POST /notifications/read-all` | none | `{ marked }`, how many were unread |
| `GET /header-counts` | none | `{ unreadNotifications, pendingReviews, unreadMessages }` |

### Chat (requester and technician only)

| Method and path | Request | Response |
|---|---|---|
| `GET /conversations` | `reportId`, `page`, `pageSize` | Paginated Conversations |
| `POST /conversations` | `{ reportId, technicianId }` (technicians omit `technicianId`) | 201 new, 200 existing: Conversation |
| `GET /conversations/{id}/messages` | `after=<id>` or `before=<id>`, `limit` (default 50, max 100) | `{ items, hasMore, readOnly, readOnlyReason }`, oldest first |
| `POST /conversations/{id}/messages` | `{ content }` (max 2000, not blank) | 201 Message |

---

## 6. Data shapes and enums

```ts
type Role = 'REQUESTER' | 'TECHNICIAN' | 'ADMINISTRATOR';
type ReportStatus = 'pending' | 'approved' | 'rejected' | 'archived' | 'closed';
type WorkOrderStatus = 'assigned' | 'in_progress' | 'closed' | 'halted' | 'archived';
type Priority = 'Low' | 'Medium' | 'High';

interface User { id: number; username: string; fullName: string; email: string; role: Role }
interface Person { id: number; fullName: string }

interface LocationNode {            // from GET /locations
  id: number; name: string; description: string | null; imageUrl: string | null;
  parentId: number | null; level: 'campus' | 'block' | 'floor' | 'room'; hasChildren: boolean;
}

interface Location {                // inside reports and work orders
  id: number; campusId: number;
  campus: string; block: string | null; floor: string | null; room: string | null;
  path: string;                     // "Campus › Block › Floor › Room"
}

interface Attachment {
  id: number; fileName: string; fileSize: number;
  type: 'image' | 'document' | 'other';
  url: string | null;               // temporary link
}

interface Closure {
  resolved: boolean; reason: string; closedBy: Person; closedAt: string;
  attachments: Attachment[];
}

interface Activity {                // newest first
  type: 'submitted' | 'approved' | 'rejected' | 'edited' | 'edit_approved' | 'edit_rejected' | 'status' | 'priority';
  at: string; by: Person;
  fromStatus: WorkOrderStatus | null; toStatus: WorkOrderStatus | null;
  fromPriority: Priority | null; toPriority: Priority | null;   // type 'priority' only
}

interface ReportSummary {
  id: number; title: string; description: string;
  requesterId: number; requester: Person;
  tags: string[]; tagIds: number[]; location: Location;
  createdAt: string; isUpdated: boolean; isEdited: boolean;
  pendingTitle: string | null;        // new title while an edit waits for review
  status: ReportStatus; priority: Priority | null;
  workOrderStatus: WorkOrderStatus | null;
  technicianIds: number[]; technicians: Person[];
  photoCount: number;
  thumbnailUrl?: string | null;       // first photo; only in /forum/reports and /moderation/reports
}

interface ReportDetail extends ReportSummary {
  updatedAt: string;
  rejectionReason: string | null;
  attachments: Attachment[];
  workOrder: { id: number; status: WorkOrderStatus; createdAt: string } | null;
  closure: Closure | null;
  pendingRevision: PendingRevision | null;
  activity: Activity[];
}

interface PendingRevision {
  id: number; revisionNumber: number;
  title: string; description: string; location: Location;
  tags: string[]; tagIds: number[];
  newAttachments: Attachment[]; removedAttachmentIds: number[];
  changedFields: ('title' | 'description' | 'location' | 'tags' | 'attachments')[];
  submittedAt: string; submittedBy: Person;
}

interface WorkOrderSummary {
  id: number; reportId: number; title: string;
  status: WorkOrderStatus; priority: Priority | null;
  location: Location; tags: string[]; tagIds: number[];
  requester: Person; technicianIds: number[]; technicians: Person[]; assignedBy: Person;
  photoCount: number;
  thumbnailUrl?: string | null;       // first photo; only in /work-orders
  createdAt: string; startedAt: string | null; closedAt: string | null;
  resolved: boolean | null; closedBy: Person | null;
}

interface WorkOrderDetail extends WorkOrderSummary {
  description: string; notes: string | null;
  attachments: Attachment[]; closure: Closure | null; activity: Activity[];
  emailStatus?: 'pending' | 'sent' | 'failed' | null;   // close response only
}

interface Notification {
  id: number;
  type: 'report_approved' | 'report_rejected' | 'technician_assigned'
      | 'technician_unassigned' | 'priority_updated'
      | 'work_order_halted' | 'work_order_restored';
  title: string; content: string | null;
  reportId: number | null; workOrderId: number | null;
  isRead: boolean; readAt: string | null; createdAt: string;
}

interface Conversation {
  id: number; report: { id: number; title: string };
  counterpart: { id: number; fullName: string; role: Role };
  lastMessage: Message | null; unreadCount: number;
  readOnly: boolean;
  readOnlyReason: 'work_order_closed' | 'technician_unassigned' | null;
  createdAt: string;
}

interface Message {
  id: number; conversationId: number; senderId: number; senderName: string;
  isMine: boolean; content: string; sentAt: string; readAt: string | null;
}
```

The `archived` statuses exist in the data model, but no endpoint sets them.

---

## 7. Notifications, chat and polling

There are no websockets. Poll:

| Data | How often |
|---|---|
| `GET /header-counts` | every 30 s while logged in |
| `GET /notifications` | when the bell opens |
| `GET /conversations/{id}/messages?after=<lastId>` | every 3 to 5 s while a chat is open |
| `GET /conversations` | every 15 s while the chat list is open |

Pause polling when the tab is hidden.

**Where a notification should link**

| `type` | Recipient | Open |
|---|---|---|
| `report_approved`, `report_rejected` | Requester | Report (`reportId`) |
| `technician_assigned`, `work_order_halted`, `work_order_restored` | Technician | Work order (`workOrderId`) |
| `priority_updated` | Requester, technicians | Report (`reportId`) |
| `technician_unassigned` | Technician | Nothing; they may no longer have access |

A rejected **edit** also sends `report_rejected`, although the report stays `approved`. Do not derive the report's state from the notification; load it.

**Chat.** One conversation per report and technician. A requester picks a technician from the report's `technicians`. Messages are text only. Disable the input when `readOnly` is true. Opening messages marks the other person's messages as read. Polling with `after` does not refresh `readAt` on messages you already have.

---

## 8. Pitfalls

- **Attachment links expire after about 10 minutes.** Do not store them. Reload the detail if an image fails, and handle `url: null`.
- **Check file size and count before uploading.** An oversized request gets a 413 without CORS headers, so the browser reports a network error instead of the message.
- **Do not set `Content-Type` yourself for uploads.**
- **Technicians can get 404 on a report** that has a pending edit. Use the work order detail, which stays available to assigned technicians.
- **Handle 409 on action buttons.** Another user may have acted first.
- **Disable submit buttons while a request is running,** or double clicks can create duplicate reports.
- **Login limits:** 10 attempts per minute per email or username, 30 per minute per IP.
- **Administrators get 403 on chat endpoints.** Hide chat for them.
- **New reports do not notify administrators.** Use `pendingReviews` from `/header-counts`.
- **Render user text as text,** never as HTML.

---

## 9. Not provided by the API

Do not design screens that depend on these without asking the backend team:

- Sign-up, password reset, password change
- Creating, editing or deactivating users (done in Django admin)
- Managing tags and locations (done in Django admin)
- Deleting or withdrawing reports
- Comments on reports
- Attachments in chat
- Real-time push

---

## 10. Change log

Changes made after the handover. Newest first.

### 17/12/2026: photos in the lists

`/forum/reports`, `/moderation/reports` and `/work-orders` send `thumbnailUrl`: a signed link to the first photo of the report, or `null`. The cards used to show a crossed box, because the lists only sent `photoCount`. **No migration.**

- **Speed (NFR-01):** one extra query and one request to Supabase per page of results, not one per photo (`ThumbnailMixin` in `files/thumbnails.py`, `signed_urls` in `files/storage.py`). The wait is limited to 3 s to connect and 5 s to answer. If Storage fails, the list is sent without photos.
- The link opens the original file (up to 10 MB), not a smaller copy, and expires after about 10 minutes.
- **Still to check with the real Supabase:** the request that signs several files at once was only tested with simulated answers.

### 17/12/2026: small additions for the frontend

Made from the frontend side. **No migration and no new tables or columns.** Existing data stays valid.

| Change | Why | Where |
|---|---|---|
| Priority changes appear in `activity` (`type: 'priority'`, `fromPriority`, `toPriority`) | Required by PA3 §6.2.2 (S03, "Save changes") and the PA4 decision table | `record_priority_change` in `workorders/services.py`, `activity_payload` in `workorders/records.py` |
| `scope=assigned` on `/forum/reports`, `/forum/counts` and `/forum/locations` | "Assigned to me" on S01 loaded every report and filtered in the browser | `reports/selectors.py` |
| `pendingTitle` in report summaries and details | S06 listed edited reports under their old title. `title` still holds the old one until approval | `summary_payload` in `reports/serializers.py` |
| Form-wide errors are always called `nonFieldErrors` | Login sent `non_field_errors`, unlike §4 | `NON_FIELD_ERRORS_KEY` in `settings.py` |
| `POST /notifications/read-all` | "Mark all as read" under the bell. Not in the PA | `notifications/views.py` |

**How priority changes are stored.** As a `work_order_history` row with the same status in `previous_status` and `new_status`, and `notes` like `Priority: Low -> High`. Code that looks for real status changes in the history must skip rows where both are equal; `startedAt` and `status_before_halt` already do.

- A report that is still waiting for its first approval has no work order, so its priority changes are not recorded (PA4: no Activity until it is approved).
- Changes made before this version are not in `activity`.
- `set_priority` now locks the work order before the report, the same order as everywhere else, to avoid deadlocks.

**Decided against:** notifications for "work started" and "work order closed", because PA3 §5.2 lists exactly seven notification types, and closing sends an email.
