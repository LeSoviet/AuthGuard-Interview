# AuthGuard web

Next.js App Router with TypeScript strict for the local AuthGuard demo: the
four-step flow (letter, review, sessions, results), the pricing page and the
Stripe test-mode billing screens.

The interface is built with [Arc UI](https://uiarc.dev): the components live in
`src/components/arc/` with their CSS modules and `foundation.css` tokens, so the
design system is vendored in the repo and there is no Tailwind here. Themes come
from `data-theme` on `<html>` and the accent from `data-accent`; the root layout
loads both fonts and imports the foundation stylesheet once.

Run it from the repo root with `npm run dev` (see the root `README.md`); the API
is proxied through `/api/*` so the workspace cookie stays first-party.
