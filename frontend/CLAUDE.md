# Frontend

The web client, built on the `React_DaisyUI_Client_Template` (it replaced the earlier RTK/Tailwind-token client on 2026-10-09).
Vite 8 + React 19 + TypeScript 6 + Tailwind v4 + **DaisyUI 5** + **Zustand** + **Axios** + react-icons.
Served at `https://localhost` (and the ngrok domain) by nginx (same API, same-origin `/api/v1`).

## Layout (template structure)
- `src/api/*` — one module per backend domain (`authApi`, `devicesApi`, `adminApi`, `academicApi`, `sessionsApi`, `attendanceApi`).
- `src/core/apiClient.ts` — Axios client. Access token **in memory only**; refresh via the httpOnly cookie, single-flight + Web Locks (refresh tokens rotate; reuse revokes the session). Rejects with `ApiError {code, message, status}`.
- `src/hooks/useApiQuery.ts` — `useApiQuery(key, fetcher, {tags, pollMs, enabled})` + `useApiMutation(fn, tags)`; mutations invalidate tags (`invalidate(...)`).
- `src/store/` — Zustand: `AuthStore` (status/user, never persisted), `liveSessionStore` (projector WS state), `scanStore` (scan → passkey → verify), plus template `Toast`/`Loading` providers; `hooks/useTheme` is the light/dark toggle.
- `src/components/ui/*` + `customComponents/Infinity*` — the template's DaisyUI kit (Button gained `icon`, `LinkButton`, `AnchorButton`; InfinityTable gained `onRowClick`/empty copy). `components/attendance/*` — our domain components built from it (row buttons: `RowActions`, never a gear dropdown).
- Shell (`layouts/PrivateLayout`): role sidebar (sections from `navigation.ts`, collapsible, drawer on mobile) + top bar (breadcrumbs, `ThemeToggle`, a plain name/role/photo badge); sign-out sits in the sidebar footer above "Collapse menu". No settings panel, no footer.
- `Tooltip` and `Select` menus render in a portal with fixed positioning, so tables/modals/the sidebar can't clip them.
- `src/views/{auth,student,professor,shared,admin,system}` — pages, lazy-loaded in `routes/CommonRoutes.tsx` (lazy components declared at module level).
- `src/config/runtime.ts` — backend tunables from `GET /api/v1/config` (threshold, streak alert, window lengths, `institution`), loaded in `main.tsx` before the first render; `ATTENDANCE_THRESHOLD` / `STREAK_ALERT` are live-binding exports of it. Never hard-code those values.
- `src/config/institution.ts` — the deploying college: `institution()` (name, short_name, domains), `term(key)` / `termLc(key)` for every word a college may rename (professor(s), student(s), roll_no(s), semester(s), department(s)), `programOptions()` / `programLabel()`, `rollNoOk()`, `domainsText()`, `appTitle()`. **Never hard-code the college name, domain, program list or those words** — and call these at render time, not in module-level constants (the config arrives after modules load; module-level label maps use getters, e.g. `navigation.ts`, `StatusBadges`). Fallback values live in `institutionDefaults.ts`.
- Per-course requirement: course views use the `threshold` returned with each standing / course / offering stats (the offering's own %, else the global one) — `ThresholdMeter`, `projectionText`, `percentTrend` take it as an argument; only cross-course dashboards use `ATTENDANCE_THRESHOLD`. Admins set it on the offering page (`OfferingThresholdModal`) or when offering a course.
- Live page (`views/professor/LiveSessionPage`): Haazri wordmark in the header; check-in countdown with a "Stop" button; once check-in closes a placeholder replaces the QR (reopen button). Manual attendance there is inline (`ManualAttendanceInline`: roll-number box + small add button in the side panel, never covering the QR); the lecture page uses `ManualAttendanceModal` and has Stop/Reopen check-in. Professors only; admins don't get these.
- `src/config/navigation.ts` — per-role sidebar menus + `homePathFor` (the template fetched menus from an API).

## Rules
- Design tokens = DaisyUI theme variables in `src/index.css`. Only the `attendance` / `attendance-dark` brand themes exist (built-ins disabled); fonts and type scale are fixed. Use semantic classes (`bg-base-100`, `text-primary`, `btn-primary`…), never raw colours.
- Contrast (checked with a per-page audit in both themes): secondary text is `text-base-content/70`, the
  faintest readable text `/65` — never lower for words (`/20–/40` only for decorative icons/separators).
  `index.css` raises DaisyUI's dim defaults (field borders, table headers, inactive tabs, placeholders),
  makes neutral outline buttons/badges readable in dark mode and amber outline badges in light mode.
  Text on a coloured fill uses `inkOn(fill)` (picks black/white by luminance). Light-theme status colours
  (success/info/error) are dark enough for white text.
- Scrollbars are styled once in `index.css` (thin, rounded, theme-coloured; standard properties +
  `::-webkit-scrollbar` for Safari) so they look the same on every OS — don't add per-component scrollbar CSS.
- `DatePicker` (template) speaks Dates: single `value: Date`, range `{ startDate, endDate }` (Dates, local
  midnight). Convert to API instants at the page (see `AuditPage`: local day start / end-of-day for
  `since`/`until`); display format defaults to DD/MM/YYYY. Table filters take an optional `width` class;
  `Select` menus grow to their longest option. The audit page's event list mirrors every
  `AuditEventType` in `backend/shared/common/audit.py` — add new events there too.
- Template components build classes dynamically (`btn-${variant}`); new variants must be added to the `@source inline(...)` safelist in `index.css`.
- Icons: react-icons Lucide set via `getIconComponent(name)` (registry in `utils/utilityFunction.ts`) or direct `react-icons/lu` imports — no `lucide-react`, no hand-written SVG.
- `@/` path aliases only (ESLint blocks relative imports). Views/layouts/attendance components may not render raw HTML controls (ESLint).
- Template-inherited folders (`components/ui`, `customComponents`, `features/modals`, SplashScreen) keep their loose typing as lint **warnings**; new code is strict.
- Responsive grids need an explicit base `grid-cols-1` (an implicit track stretches to its content on phones); secondary table columns get `className: 'hidden md:table-cell'`.
- `QRScanner`/`DynamicQR` are imported directly (not via the barrel) so camera/QR libs stay in their page chunks.
- `QRScanner` asks for a high-resolution rear camera (far projector QRs need pixels) and offers zoom — slider, −/+ buttons and pinch — driving the camera's **hardware** zoom via the live track (`applyConstraints({advanced:[{zoom}]})`). Shown only when the browser exposes `zoom` (Chrome on Android; not iOS Safari yet); the Scanner keeps owning the stream.
- Brand: `components/BrandLogo` — `BrandLogo` (scanner corners + tick, flat, one colour), `BrandName` ("हा Ẓ री": Baloo 2 Devanagari + the Baloo 2 Latin Z at weight 700, whose cap height sits on the headline and whose strokes match the Devanagari weight; a small gap each side and a nukta dot just under the Z) and `Wordmark` (both + optional institution short name). One colour (`text-primary`), no gradients, no box around the name. `public/favicon.svg` = the mark. Page titles keep the plain text "Haazri".
- Charts: ECharts (tree-shaken in `components/charts/echarts.ts`), imported directly by the dashboards only so it stays
  out of the main/scan bundles. Build options with `components/charts/options.ts`; colours from `useChartColors()`
  (palette validated with the dataviz validator for both themes). Every chart sits in a `ChartCard` with a table view;
  status meaning always comes with a label/icon, never colour alone.

## Academic admin
`views/admin/academic/*` (Semesters, Departments, Course catalog, Offerings, People, Imports) and
`views/shared/OfferingDetailPage` (admin: professors + enrollments; professor: read-only roster + start lecture).
Modals in `components/academic/*`. Import errors export via `utils/importReport.ts` (CSV inline, PDF with
`jspdf` + `jspdf-autotable` loaded by dynamic import so they stay in their own chunk).

## Dev server in Docker (Docker Desktop for Linux)
The `frontend` container runs Vite against a bind mount of this folder. Docker Desktop's file sharing
delivers no change events (hence `VITE_USE_POLLING=1` → `server.watch.usePolling`) and keeps serving the
old contents of files that were **replaced by rename** (`sed -i`, git checkout/switch, some editors'
safe-save). In-place writes are fine. After git operations, `docker compose restart frontend`.
