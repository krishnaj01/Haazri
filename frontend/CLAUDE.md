# Frontend

Vite + React + TypeScript + Tailwind CSS v4 + Redux Toolkit (RTK Query) + react-router + react-icons.
Served same-origin with the API through nginx (`/api/v1/*` → gateway), so cookies and WebAuthn work.

## Rules
- **Path aliases only**: `@/…` (configured in `tsconfig` + `vite.config.ts`). No `../` imports.
- **Design tokens**: every color, font, size, radius, shadow and spacing token lives in `src/styles/globals.css` (`@theme` + `[data-theme="dark"]` overrides). Components use the generated utilities (`bg-surface`, `text-fg-muted`, `rounded-card`…) — never raw hex/rgb or Tailwind default palette colors.
- **Own components**: pages/features never render raw `button`, `input`, `select`, `textarea`, `table`, `a`; use `@/components/ui/*` (ESLint `react/forbid-elements` enforces this).
- **Icons**: `react-icons` only (no inline SVG).
- Server state → RTK Query endpoints in `src/services/api/endpoints/*` with tag invalidation. Client/UI state → slices in `src/features/*`. The access token lives only in Redux memory; refresh happens via the httpOnly cookie.
- Role routing and sidebar items are config (`src/config/navigation.ts`, `src/routes/roleRoutes.tsx`), lazy-loaded per role.
- API errors carry a stable `error.code`; map them to messages in `src/utils/errors.ts`.
