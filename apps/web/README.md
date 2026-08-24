# apps/web — LumaSense AI SLP web application

**Phase:** P8 (foundation) → P9 (clinical) → P10 (media / AI / admin)

Next.js 14 App Router · TypeScript (strict) · Tailwind · shadcn/ui · Recharts ·
react-hook-form + zod · TanStack Query · MSW · next-intl (EN/TA).

This is **the one part of the system that runs on the dev laptop**:

```bash
NEXT_PUBLIC_API_MODE=mock npm run dev --workspace apps/web
```

In `mock` mode every endpoint is served by MSW fixtures covering happy paths and
edge states (QC failed, processing, re-record requested, withdrawn participant,
low-confidence prediction, empty states), so the entire UI is reviewable with no
backend running.

Pages required by Section 6: `/login`, `/dashboard`, `/participants`,
`/participants/[id]` (Overview · Clinical · Ratings · Videos · Profile ·
Prognosis · Report), `/follow-ups`, `/uploads`, `/admin/{users,audit,retention,settings}`.
