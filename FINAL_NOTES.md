# FINAL NOTES — cartographer-site build session, 2026-07-06

## Where things stand

Done and verified:
- Six pages built per spec, all local checks green (`python scripts/check.py`),
  rendered and exercised in a real browser (form validation, all three
  waitlist modes, zero console errors).
- Adversarial multi-agent audit run against the finished site (44 findings
  claimed, 35 confirmed after refutation passes, all 35 fixed — DECISIONS.md
  D-12/D-13 has the full account).
- Repo created **private** at `https://github.com/Nietzsche247/cartographer-site`
  and pushed. Git identity is the account's noreply address — the initial
  commit was amended to remove a name-bearing company email from history
  before first push.
- CI is proven: the `check` job (rebuild + stale-build gate + site checks)
  **passed** on the real Actions runner.

Blocked on one operator decision:
- **GitHub Pages is not enabled.** The API returned: "Your current plan does
  not support GitHub Pages for this repository" — Pages on a *private* repo
  needs GitHub Pro/Team. The `deploy` job will keep failing at
  `configure-pages` until one of the two commands below is run. The spec
  said create private, so I did not flip it public on my own.

## To publish (pick one, then re-run)

Option A — make the repo public (the site is built to be public; the repo
contains no names, no secrets, and `_pack/` is untracked):

```
gh repo edit Nietzsche247/cartographer-site --visibility public --accept-visibility-change-consequences
gh api repos/Nietzsche247/cartographer-site/pages -X POST -f build_type=workflow
gh workflow run deploy.yml --repo Nietzsche247/cartographer-site
```

Option B — stay private and upgrade the plan, then:

```
gh api repos/Nietzsche247/cartographer-site/pages -X POST -f build_type=workflow
gh workflow run deploy.yml --repo Nietzsche247/cartographer-site
```

Either way the site appears at
`https://nietzsche247.github.io/cartographer-site/` (all links are relative,
so it works under the subpath and under a custom domain alike).

## Before real traffic — waitlist config

The deployed default is the honest degraded mode: the form tells visitors
"no waitlist backend configured yet" and stores nothing. Give it a backend
by editing `site.config.json`, then `node build.mjs`, commit, push:

- Easiest: set `waitlistEmail` to a mailbox you'll check (the form then
  composes a prefilled draft in the visitor's own mail app), or
- Set `supabaseUrl` + `supabaseAnonKey` (table + insert-only RLS policy SQL
  is in README.md) for stored entries.

## Later, at your leisure

- **Custom domain**: set it on the repo (`gh api repos/.../pages -X PUT
  -f cname=...` or Settings → Pages); Actions-based deploys ignore CNAME
  files in the artifact. `site/CNAME.example` is just a reminder.
- **REPO_URL** in `site.config.json` when the product repo opens — the
  open-source page swaps "repository opens with launch" for the link.
- **Rename**: `productName` in `site.config.json` is the single rename
  point — one line, rebuild, commit.
- **Local preview** any time: `python -m http.server 8000 --directory site`

## Judgment calls worth your eyes (full log in DECISIONS.md)

- D-12: what the audit changed — especially the principles-page wording
  about the product's own adversarial audit (now says plainly it was the
  build auditing itself, and that a few v1 limits remain open).
- The waitlist "fine print" promises deletion-on-request via reply — that
  becomes a real obligation the moment an address or table is configured.
- Privacy page now names the one outside call (the configurable coding
  model) in the local-first section. If v2 changes that story, the page
  needs the matching edit.
