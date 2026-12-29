<!-- react-frontend.md -->
---
trigger: glob
globs: "frontend/**/*.{ts,tsx}"
description: "React, TypeScript, and Tailwind CSS standards for CA PracticeOS."
---
# React + TypeScript Frontend Standards

1. **Strict TypeScript:** Never use `any`. Define explicit interfaces for all API responses and form payloads in `src/types/`.
2. **State Separation:**
   - Use **TanStack Query** for all server state, caching, and polling async job statuses (`GSTReconRun`, `ExtractedInvoice`).
   - Use **Zustand** only for client UI state (auth session metadata, active client filter, sidebar state).
3. **Interface Separation:** Keep route trees and layouts cleanly separated for:
   - `public/` (Public CA Portfolio)
   - `dashboard/` (CA Staff Practice Management)
   - `portal/` (Client Portal)
   Share reusable primitives (Tables, DocumentViewer, StatusBadges, Forms) via `src/components/ui/`.
4. **Auth & Uploads:**
   - Never store refresh tokens in `localStorage`; rely on `HttpOnly` cookies.
   - Implement 2-step S3 direct uploads (request pre-signed URL → `PUT` to S3 → confirm upload).
5. **UX Clarity:** Show clear loading skeletons, explicit empty states, and human-readable validation errors.