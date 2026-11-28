# Web UI Assessment & Improvement Plan

## Overview

The Nexus frontend uses React 19 + Vite 6 + TypeScript 5.7 + Zustand 5 + Tailwind CSS. It is a production-grade single-page application built for real-time AI agent orchestration (SSE, WebSocket, and polling).

---

## I. Current Assessment

### A. Strengths (Preserve)

1. **Clear layered architecture**: API layer, stores, hooks, and components are cleanly separated.
2. **Real-time resilience**: Dual WebSocket + SSE streaming, DB-first polling fallback, missed-event replay, and F5 refresh recovery.
3. **Code splitting**: 17 lazy-loaded routes with route-specific loading skeletons.
4. **Type safety**: Strict TypeScript with comprehensive domain type definitions.
5. **State management**: Clean Zustand patterns — selectors, batched updates, throttled flushing, and LRU eviction (`MAX_CACHED_SESSIONS = 20`).
6. **Baseline performance**: Virtualized lists (`@tanstack/react-virtual`), adaptive throttling, and batched store updates.
7. **Baseline accessibility**: `SkipLink`, `VisuallyHidden`, `useFocusTrap`, `useAnnounce`, and ARIA live regions.
8. **Theme system**: CSS custom properties, 4 presets, and custom accent color generation.
9. **Plugin system**: Slot-based UI injection and dynamic route registration.
10. **Multi-layer error handling**: `AppErrorBoundary`, route `ErrorBoundary`, `PluginErrorBoundary`, and toast notifications.
11. **Mature authentication**: JWT refresh deduplication, cross-tab sync, and proactive refresh scheduling.
12. **Documented design system**: Detailed `DESIGN.md` covering typography, elevation, and spacing.

### B. Areas for Improvement

#### B1. Architecture & Code Structure (Critical)

| # | Issue | Severity | Details |
|---|-------|----------|---------|
| 1 | `App.tsx` too large (659 lines) | High | Combines navigation, routing, auth guard, keyboard shortcuts, system health check, and global providers in one file |
| 2 | `stream.ts` too large (1,259 lines) | High | Massive switch statement (~50 event cases) — hard to maintain and unit test |
| 3 | `processStore.ts` (1,017 lines) | Medium | High store complexity; should be split into composable slices |
| 4 | Missing barrel exports | Medium | `hooks/` lacks `index.ts`; inconsistent import paths |

#### B2. Styling & Design System (High Impact)

| # | Issue | Severity | Details |
|---|-------|----------|---------|
| 5 | Hardcoded colors | High | Inline `dark:bg-[#0f0f17]`, `dark:text-[#a0a0b8]` instead of CSS variables |
| 6 | Mixed styling approaches | High | CSS variables (`index.css`), Tailwind utilities, and inline hex colors mixed inconsistently |
| 7 | Uncentralized design tokens | Medium | Tailwind config defines tokens, but many components bypass them with raw values |
| 8 | Incomplete responsive coverage | Medium | `DESIGN.md` defines responsive breakpoints not yet enforced on every page |

#### B3. Performance (Medium)

| # | Issue | Severity | Details |
|---|-------|----------|---------|
| 9 | `executionStore` O(n) scan | Medium | `applyEventToList` linearly scans existing events on each append — should use Map/Set indexing |
| 10 | Missing `React.memo` | Medium | Navigation and sidebar items re-render unnecessarily |
| 11 | Basic `VirtualMessageList` | Medium | Dynamic height estimation needs tuning for highly variable message lengths |
| 12 | Adaptive flush latency | Low | `HIGH_FLUSH_MS = 400ms` can feel sluggish on dense execution timelines |

#### B4. Accessibility (Medium)

| # | Issue | Severity | Details |
|---|-------|----------|---------|
| 13 | Dropdown missing ARIA | Medium | Missing `aria-expanded` and `aria-haspopup` on overflow menus |
| 14 | Mobile menu missing roles | Medium | Missing `role="menu"` and `aria-label` |
| 15 | Navigation missing `aria-current` | Medium | Active nav items lack `aria-current="page"` |
| 16 | Unverified color contrast | Medium | Purple-tinted shadows and muted light text require WCAG AA contrast verification |

#### B5. Code Quality (Low–Medium)

| # | Issue | Severity | Details |
|---|-------|----------|---------|
| 17 | `any` type bypasses | Medium | Frequent `(event as any)` casts in `stream.ts` |
| 18 | Fragmented `localStorage` usage | Medium | Some stores access `localStorage` directly instead of `src/lib/storage.ts` |
| 19 | Scattered `eslint-disable` comments | Low | Several `react-hooks/exhaustive-deps` suppressions risk stale closures |
| 20 | Magic strings | Low | Event type strings should be centralized constants/unions |
| 21 | `window` global pollution | Low | `(window as any).__tokenRefreshTimer` should be a module-scoped variable |
| 22 | Low unit test coverage | Medium | Vitest configured; core stores and hooks need thorough unit tests |

#### B6. UX Polish

| # | Issue | Severity | Details |
|---|-------|----------|---------|
| 23 | Inconsistent inline loading states | Medium | Page skeletons exist, but inline spinners vary across views |
| 24 | Raw technical error messages | Medium | Map low-level errors to clear user-facing copy |
| 25 | Incomplete empty states | Low | Apply `EmptyState` consistently across all lists and tables |
| 26 | Reduced-motion coverage | Low | Respect `prefers-reduced-motion` across all keyframe animations |
| 27 | Mobile experience | Medium | Desktop-first layout; audit touch targets and mobile navigation |

---

## II. Improvement Plan

### Phase 1: Structural Refactoring (Highest Priority)

**Goal**: Reduce file sizes and improve maintainability without altering behavior.

#### 1.1 Split `App.tsx` (~659 lines → 5–7 focused modules)
- `src/router/routes.tsx` — Route definitions and lazy imports
- `src/router/AppRouter.tsx` — Router component and `Suspense` boundaries
- `src/router/AuthGuard.tsx` — Authentication redirect logic
- `src/components/layout/Navigation.tsx` — Sidebar navigation
- `src/components/layout/GlobalProviders.tsx` — Top-level providers and global overlays
- `src/hooks/useSystemHealth.ts` — System health polling
- `src/hooks/useGlobalShortcuts.ts` — Keyboard shortcut registration

#### 1.2 Split `stream.ts` (~1,259 lines → modular handlers)
- `src/api/stream/index.ts` — Main stream coordinator
- `src/api/stream/types.ts` — Discriminated event types and interfaces
- `src/api/stream/connection.ts` — SSE lifecycle and retry logic
- `src/api/stream/handlers/chat.ts` — Chat event handlers
- `src/api/stream/handlers/process.ts` — Orchestration/process handlers
- `src/api/stream/handlers/execution.ts` — Execution timeline handlers
- `src/api/stream/handlers/project.ts` — Project builder handlers

#### 1.3 Split `processStore.ts` (~1,017 lines)
- `src/stores/process/types.ts` — Type definitions
- `src/stores/process/actions.ts` — Action creators
- `src/stores/process/selectors.ts` — Memoized selectors
- `src/stores/process/index.ts` — Slim store composition

### Phase 2: Styling Consistency (High UX Impact)

**Goal**: Unify the design system and eliminate hardcoded hex values.

#### 2.1 Design Token Migration
- Audit hardcoded hex colors and map them to Tailwind/CSS variables.
- Export JS-accessible design tokens in `src/styles/tokens.ts`.
- Replace inline `dark:bg-[#xxx]` classes with semantic surface/text tokens.

#### 2.2 Component Style Audit
- Ensure every component uses Tailwind classes backed by CSS custom properties.
- Enforce a consistent spacing scale without ad-hoc pixel overrides.
- Verify dark mode contrast across all pages.

#### 2.3 Responsive Polish
- Audit mobile breakpoints across all views.
- Verify sidebar collapse behavior.
- Ensure interactive touch targets meet `>= 44px` on mobile.

### Phase 3: Performance Optimization

**Goal**: Minimize unnecessary re-renders and reduce memory overhead.

#### 3.1 Memoization
- Wrap navigation and list-row components in `React.memo`.
- Memoize derived values with `useMemo`.
- Use `useShallow` selectors for multi-field Zustand subscriptions.

#### 3.2 `executionStore` Optimization
- Replace linear scans with Map-based deduplication.
- Index events by `eventId` and `sequence`.

#### 3.3 `VirtualMessageList` Enhancement
- Improve dynamic row height measurement.
- Smooth auto-scroll and stick-to-bottom handling.
- Sticky date separators.

### Phase 4: Accessibility & UX Polish

**Goal**: Achieve WCAG AA compliance.

#### 4.1 ARIA Fixes
- Add `aria-expanded` and `aria-haspopup` to dropdown triggers.
- Add `role="menu"` and `role="menuitem"` to navigation menus.
- Add `aria-current="page"` to active navigation links.
- Verify focus trapping and restoration in modals.

#### 4.2 Color Contrast Audit
- Check all foreground/background combinations against WCAG AA ratios.
- Adjust muted text and accent-tinted surfaces where contrast is borderline.

#### 4.3 Motion & Animation
- Honor `@media (prefers-reduced-motion: reduce)` across all transitions.
- Ensure no critical state is conveyed by motion alone.

#### 4.4 UX Improvements
- Standardize inline loading indicators.
- Map technical exceptions to concise, actionable error messages.
- Use `EmptyState` across all empty lists and grids.
- Optimize mobile navigation drawer ergonomics.

### Phase 5: Code Quality & Testing

**Goal**: Strengthen type safety, test coverage, and long-term maintainability.

#### 5.1 Type Safety
- Replace `any` casts in `stream.ts` with discriminated unions.
- Maintain a typed event map: `Record<EventType, EventPayload>`.
- Validate external API payloads at module boundaries.

#### 5.2 Barrel Exports
- Add `src/hooks/index.ts` and `src/stores/index.ts`.
- Standardize internal import paths.

#### 5.3 `localStorage` Consolidation
- Route all persistence through `src/lib/storage.ts`.
- Remove direct `window.localStorage` calls inside stores.

#### 5.4 Unit Tests
- Cover critical hooks (`useResilientChat`, `useTaskPolling`).
- Cover store reducers and persistence (`sessionStore`, `processStore`, `executionStore`).
- Cover shared utilities (`formatDate`, `generateId`, `debounce`).

---

## III. Priority Matrix

| Phase | Impact | Effort | Timeline |
|-------|--------|--------|----------|
| Phase 1: Refactoring | High (maintainability) | Medium (2–3 days) | Week 1 |
| Phase 2: Styling | High (UX) | Medium (2 days) | Weeks 1–2 |
| Phase 3: Performance | Medium | Low–Medium (1–2 days) | Week 2 |
| Phase 4: Accessibility | Medium | Low (1 day) | Week 2 |
| Phase 5: Code Quality | Low–Medium | High (3–4 days) | Week 3 |

---

## IV. Conclusion

The Nexus frontend already has a solid foundation for a complex multi-agent orchestration platform. The primary technical debt items are:

1. **Oversized files** — decompose monoliths into focused modules.
2. **Styling inconsistency** — replace ad-hoc hex values with centralized design tokens.
3. **Test coverage** — expand Vitest coverage to guard refactoring work.

**Recommendation**: Execute Phase 1 first to establish clean module boundaries without changing user-facing behavior.
