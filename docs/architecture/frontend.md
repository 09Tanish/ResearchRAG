# Frontend application

The Next.js App Router renders pages on the server. The shared context fetches
the authenticated profile and workspace list without caching. Only the display
profile, workspace summaries and active selection go to the navigation component.
Bearer credentials stay in server code. Navigation uses full requests so a switch
discards draft IDs, collection filters, pagination and form state. The selected
workspace belongs to the URL, allowing independent tabs. An inaccessible explicit
selection does not fall back to the first workspace.

The dashboard uses GET /api/v1/workspaces/{wid}/overview. PostgreSQL applies
the current actor's row policies to the document and collection totals, active
membership count and six newest visible drafts. Dates use UTC. A viewer with no
visible documents sees an empty list. No ingestion or chat metrics are simulated.

Tailwind utilities, CSS variables, Lucide icons and a Radix Slot button share
the same palette and focus styles. The initial theme follows system preference.
Only the theme preference is stored in browser local storage. The mobile navigation
is an inline disclosure. Escape closes it and restores focus to its trigger.
Use the first Tab stop to skip to main content.

The browser suite checks horizontal overflow at 320, 390, 768, 1024 and 1440
CSS pixels. It runs axe-core with WCAG A and AA tags on representative pages,
checks the mobile disclosure with Enter, Tab and Escape, and verifies theme
persistence after reload. These checks complement manual keyboard, screen reader,
zoom and cross-browser testing. They do not establish full WCAG conformance.
