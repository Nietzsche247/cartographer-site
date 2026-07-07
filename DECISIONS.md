# DECISIONS — cartographer-site

Append-only. Decide, log, continue; halt only on hard-rule conflict.

## D-01 · System font stacks, no webfonts
S5 wants one display + one text face with system-stack fallbacks; S3 bans
trackers and third-party requests. A font CDN is both a request and a
fingerprinting surface, and shipping font binaries adds weight for little
gain. Decision: pure system stacks — Palatino-class old-style serif for
display (`Iowan Old Style` / `Palatino Linotype` / Georgia), `Avenir Next` /
`Segoe UI` / system-ui for text. Distinctiveness carried by scale, spacing,
hairlines, and the single brass accent instead of a downloaded face.

## D-02 · Tiny committed build step instead of runtime templating
S3 allows "a tiny build step for shared header/footer if output is
committed." The spec also wants the product name in ONE variable. Runtime JS
injection would break static titles/descriptions and no-JS rendering.
Decision: `build.mjs` (zero-dependency Node) stamps `site.config.json`
values into `src/` templates and writes committed output to `site/`; CI
fails if the committed build is stale. Rename = one config line + rebuild.

## D-03 · Single config file feeding both build and runtime
S4 wants a config-driven waitlist without hardcoded credentials. Decision:
`site.config.json` is the only place values live; the build generates
`site/config.js` (window.SITE_CONFIG) for the runtime JS. Supabase anon keys
are publishable client keys by design, so committing them (when the operator
fills them) is acceptable; README forbids service-role keys and documents an
insert-only RLS policy so the anon key cannot read the table.

## D-04 · Mailto fallback is the static default state
S4 requires a fallback when Supabase config is empty, and the check script
must verify it renders. A JS-decided fallback can't be verified statically
and dies with JS disabled. Decision: the static waitlist HTML *is* the
mailto mode (form + "opens your own mail app" note + noscript path); JS
upgrades to the PostgREST POST only when both Supabase values are present.
With no waitlist email configured either, the mailto draft opens with an
empty recipient and the confirmation text says the address isn't published
yet — honest degradation, nothing invented. Operator fills `waitlistEmail`
or the Supabase pair before real traffic.

## D-05 · Palette
Ink `#0b0e12` ground, panel `#11151b`, hairline `#222933`, warm paper text
`#e9e4d8`, muted `#8e979f`, single brass accent `#c8a870` (deep variant
`#9a7f4f` for underlines/borders). Checked contrast on the ink ground:
paper ≈ 15:1, brass ≈ 8.4:1, muted ≈ 6.5:1 — all clear WCAG AA, paper and
brass clear AAA. Dark-only by intent (S5): the palette is the identity, so
no light theme.

## D-06 · Pretty URLs with relative links
Pages build to `site/<slug>/index.html`. GitHub Pages project sites serve
under a subpath (`/cartographer-site/`) until a custom domain exists, so all
internal links are relative (`../principles/`), never root-absolute. The
build handles depth via a ROOT token; the check script resolves directory
links to their index.html.

## D-07 · Real build facts used sparingly, no counts
S2 bans fabricated numbers; S6 requires truth to FINAL_REPORT. Test counts
and audit statistics are true today but rot on a public page. Decision: the
site states *mechanisms* (each rule enforced in code with at least one
proving test; audited adversarially, fixes pinned by regression tests) and
avoids publishing counts that will drift. Portability/export is not in the
v1 build report, so the privacy page labels it "in development" (S6);
live mailbox runs likewise labeled current work on how-it-works.

## D-08 · "Two loops" mapped to the real architecture
Loop one = the mapping loop (consent-gated collectors → episodes → tier-0
structural pass → budgeted tier-1 coding with mandatory receipts). Loop two
= the retrieval ritual (constraints computed before composites, receipts +
provisional flags, below-floor → priors + four asks). The diagram and copy
only claim behaviors with proving tests in FINAL_REPORT §2: write-time
tagging, bitemporal edges, hard budget stop, receipt-less display refusal,
no send path, model-agnostic serving over MCP (worded as "an open
protocol" to keep jargon off the page).

## D-09 · _pack/ untracked
The main build untracked `_pack/` after its name-hygiene audit; the site
spec file itself contains a company name inside a prohibition (S1). The
deploy workflow only publishes `site/`, but keeping `_pack/` out of git
entirely is strictly safer for a repo meant to go public. Logged here so
the spec's absence from the repo is understood as deliberate.

## D-10 · Honeypot instead of captcha
S3 bans third-party anything, which rules out hosted captchas. Decision: a
CSS-hidden honeypot field; a filled honeypot shows the success state and
sends nothing. Cheap, private, and adequate for a pre-launch waitlist.

## D-11 · Check script validator scope
"tidy or equivalent" (spec §TESTS) — tidy isn't reliably present on the
machines this repo targets. Decision: `scripts/check.py` implements the
validator pass itself with Python's html.parser: tag balance, duplicate
ids, lang attr, one h1/one main per page, img alt, title + description,
link/fragment resolution, YAML parse (PyYAML with a structural fallback),
stale-build detection, waitlist-fallback assertion, unexpanded-token sweep.
CI installs PyYAML so the fallback only ever runs locally.

## D-12 · Post-build adversarial audit, and what it changed
A multi-agent audit (12 auditors across S1–S6, a11y, pipeline, copy; every
finding attacked by an independent refutation pass; 44 claimed, 35
confirmed) ran against the finished site. All confirmed findings were
fixed. The load-bearing ones: (1) the principles page overstated the
product audit — the report says most surviving gaps were fixed, a few
accepted as open v1 limits — and implied external "independent reviewers"
when it was the build auditing itself; both corrected in plain text.
(2) The waitlist success state said "You're on the list." even when
nothing was recorded; the form is now mode-aware end to end — Supabase
POST, mailto compose ("One send left."), or an honest "not taking entries
yet" notice when nothing is configured — with the static mode note stamped
at build to match the deployed config. (3) With JS disabled the form
would have submitted as a bare GET, leaking the email into the URL; the
submit button now ships disabled and is enabled by the script. (4) Truth
tightening per FINAL_REPORT: walls described as matching on people, with
topic walls labeled in development; the provisional flag described as
never lifting in v1; local-first section now names the one outside call
(the configurable coding model); "never collected" reworded to
"no judgment ever derived"; index copy now mentions labeled defaults.
(5) A11y: error text associated via aria-describedby + role=alert, input
borders raised to 3:1 (--line-input), nav current-page underlined, the
scrollable diagram made keyboard-focusable. (6) Pipeline: stale-build gate
switched to git status --porcelain (catches untracked outputs); README
custom-domain instructions corrected for Actions-based Pages; private-repo
Pages plan requirement documented.

## D-13 · Git identity neutralized
The initial commit carried the operator's real name-bearing email in
author/committer fields — an S1 leak into history that would survive any
later scrub once public. Fixed before first push: repo-local git identity
set to the GitHub account name with its noreply address (the account name
is unavoidable in the repo URL anyway; the company-domain email is not),
and the initial commit amended with --reset-author while history was one
commit long.
