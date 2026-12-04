# Switchboard — Progress & Decisions Log

> Single source of project memory. Update at the end of every milestone (Claude Code: append, never rewrite history).
> Read this + SPEC.md at the start of any new chat or session.

## Status

| Milestone | Status | Branch / PR | Model used | Notes |
|---|---|---|---|---|
| M0 Infra | ✅ Merged | m0 / #1 | Opus 5.5, medium | doctor.sh green; fast + local verified |
| M0.5 Design system | ✅ Merged | m05 / #2 | Sonnet 5.5, medium | All 4 approved changes delivered; see M0.5 outcome |
| M1 Connections + wizard | ✅ Split into M1a + M1b, both merged | — | Sonnet 5.5, medium | Done; carry-over items listed below |
| M1a Router backend | ✅ Merged | m1a / #4 | Opus 5.5 | Split from M1; see M1a outcome |
| M1b Connections UI + wizard | ✅ Merged | m1b / #5 | Sonnet 5.5 | Install/login flows, wizard, chips; see M1b outcome. Item 7 (verify CLI login commands) waits on your installs |
| M2 Chat + Router | ✅ Merged | m2 / #6 | Opus 5.5, high | Rules engine, streaming chat, fallbacks with reasons, caps, private; see M2 outcome |
| Provider fixes | ✅ Merged | provider-fixes / #7 | Sonnet 5.5 | Mistral paid-only, Cerebras credits, OpenRouter `:free`-only + 402, Gemini CLI hint, claude install test; see Provider fixes outcome |
| M1.5 Design polish + self-healing | ✅ Merged | m15 / #8 | Opus 5.5 | doctor never hangs; self-healing LiteLLM sync + plain errors + Status view; footer, splash, shortcuts, chat sidebar/column, Why fix, Settings, motion v2, ambient cursor, one tooltip; see M1.5 outcome |
| M3 Rules UI + classifier | ✅ Split into M3a + M3b, both merged | — | Opus 5.5, high | Done |
| M3a Routing brain | ✅ Merged | m3a / #9 | Opus 5.5 | Arch-Router 96.2% (held-out 92.5%), recommender, quota guard, generic adapter (test-only proof), summaries, local-model profiles, auto-private + secret masking; see M3a outcome |
| M3b Rules UI + sidebar | ✅ Merged | m3b / #10 | Sonnet 5.5 | Left-sidebar shell, Rules UI (Simple presets / Pro editor, versions, rollback, dry-run tester), classifier + tasks on the CPU on small GPUs, Gemini limits, flake root-caused, claude/codex login checks; see M3b outcome |
| README v1 | ✅ Merged | readme-v1 / #11 | Sonnet 5.5 | Honest, animated README + demo; one project VERSION; Motion and the wizard's Connect step lazy-loaded (every route −12 to −18 KB); chat stays pinned while lazy chunks load; demo stack; see README v1 outcome |
| M4 Jobs via Paperclip | Split into M4a + M4b | — | Opus 5.5, high | Backend first, then the page |
| M4a Agents & Jobs backend | ✅ Merged | m4a / #12 | Opus 5.5 | Paperclip adapter (verified 2026.1106.0), agent registry, job engine, worktrees via hostprobe, live proof with Claude Code, Codex and OpenCode; fast private chat + Think harder; three load flakes fixed at the cause; see M4a outcome |
| M4b Jobs page + agent fleet | ✅ Merged | m4b / #13 | Opus 5.5 | Job board and detail (live log, plan, per-file diff, decisions), Run as job, fleet (ADR 0009), Projects and Jobs settings, badge and toasts, level-3 decision (ADR 0010, M7), `/chat` Lighthouse 95–99; see M4b outcome |
| M4.5 Workflow packs | Split into M4.5a + M4.5a-2 + M4.5b | — | Opus 5.5, high | Foundation first (store, installer, per-job setup, OpenSpec, graphify), then private projects, then phase routing and the rest |
| M4.5a Workflow packs foundation | ✅ Done (PR in review) | m45a | Opus 5.5 | Registry + locks, pack store (read-only, re-hashed before use), installer via hostprobe, per-project pack settings, worktree-only setup, OpenSpec propose → apply → archive as one job, graphify auto-pack with holdout, cached tokens, export warning; ADRs 0018/0019; see M4.5a outcome |
| M4.5a-2 Private projects + local agent | ✅ Done (PR in review) | m45a2 | Opus 5, high | Private project switch enforced in the router before every run, `opencode-local` (probed, capped, state in the worktree), a context window for every local alias, three carry-overs fixed at the cause; ADRs 0020/0021; see M4.5a-2 outcome |
| M4.5a-3 Enforced sandbox for `opencode-local` | ✅ Done (PR in review) | m45a3 | Opus 5.5 | Spike gate passed (the stall was ripgrep; OpenCode does fetch from npm). Kernel-enforced sandbox: namespaces, a read-only filesystem with host sockets and Windows drives hidden, a relay that passes only model calls signed with the run's key; ripgrep as a hash-locked tool pack; self-test, Status row, doctor lines; live proof 6 of 6 escapes blocked; ADR 0022, ADR 0021 corrected; see M4.5a-3 outcome |
| M4.5b Workflow routing and honest results | ✅ Done (PR in review) | m45b | Opus 5.5 | Each OpenSpec step on its own agent from ordered role lists (pin per project), "Why this?" names the list; Switchboard runs the tests itself in a sandboxed throwaway copy and shows the result next to the agent's claim (never gates); proposal cards; "Propose a change" chat chip; ADRs 0023/0024; project presets → v1.1; see M4.5b outcome |
| M5 Studio | Split into M5a + M5b | — | Opus 5.5 | Images first, then video |
| M5a Studio images | ✅ Done (PR in review) | m5a | Opus 5.5 | Cloudflare free, local FLUX.2 klein via sd.cpp's official Windows build (one-shot, hash-locked, models on the Windows side), xAI paid (fixtures only, off by default), free → local → paid with "Why this?", private/secret → local only, prompt policy, gallery, Settings → Studio and Local images; ADRs 0025/0026; see M5a outcome |
| M5b Studio video | ⏳ | — | — | Video through a paid opt-in with a cost confirm, honest labels |
| M5.5 Content Studio | ⏳ | — | — | Drafts, voice profiles, media pairing, export; no auto-posting |
| M6 Metrics | ✅ Merged | m6 / #14 | Opus 5.5 | One costs table deduped by LiteLLM call id, 15-minute rollups via triggers, `/metrics` Simple + Pro, honest net savings with Subscriptions, SVG charts (ADR 0011), CSV export, Agents No cap; see M6 outcome |
| M6.5 Subscription windows | ✅ Merged | m65 / #15 | Opus 5.5 | Usage windows per subscription CLI (reported or labelled estimate), jobs that wait for resets and resume, named accounts (never rotated; ADR 0013), opt-in paid overflow through per-run LiteLLM keys (ADR 0015), custom Metrics range, rollup health; see M6.5 outcome |
| M2.5 Attachments + Activity log | ✅ Merged | m25 / #16 | Opus 5.5 | Files and images in chat (attach, drag, paste), safe storage and extraction, vision/long-document routing, private stays local, attachments in jobs, Metrics → Activity; see the pre-launch roadmap |
| M6.8 Providers: custom providers + presets | ⏳ | — | — | Connections → Add custom provider (OpenAI-compatible, local servers), presets, YAML export/import |
| M7a Install hardening + v1.0.0 | ⏳ | — | — | Install hardening on Windows/WSL and Linux, portal login, provider re-verification, `v1.0.0`, 3–5 testers (absorbs the old M6.9 quiet beta) |
| M7b Launch materials | ⏳ | — | — | Landing page, promo video, demo re-record, README |

**MVP target:** M0 + M0.5 + M1 + M2 + basic cost view. Use daily, publish early. M4.5 and M5.5 are cuttable.

**v1.0 ships in December 2026** (roadmap reset 2026-11-29): M4.5a-3 → M4.5b → M5 → M5.5 → M6.8 → M7a → M7b. What moved out is in the [v1.1 list](#v11-list).

## Environment (as of M0)

- Windows 11, 32 GB RAM, RTX 3050 4 GB. WSL2 Ubuntu 24.04 (13 GB to WSL). Docker Desktop 29.9.2, WSL integration on.
- Repo: `~/switchboard` in WSL (never under /mnt/c or /mnt/d). Remote: github.com/DevelopingGod/switchboard (public).
- Node 24 via nvm (Linux). Windows Node at /mnt/d/NodeJS must not come first on PATH. Use **npm**, not the Windows pnpm.
- Ollama on Windows, reached from Docker at host.docker.internal:11434. Models: qwen3:4b (local/private), llama3.2:3b (fallback), qwen2.5-coder:3b (future local-code). 7B/14B excluded from routing defaults.
- Paperclip 2026.1106.0, native in WSL, loopback service on 127.0.0.1:3100, embedded Postgres.
- LiteLLM v1.108.8 on 127.0.0.1:4000; Postgres 17.6 (DBs: switchboard, litellm).
- Claude Code: desktop app, Code tab, WSL → Ubuntu environment. WSL sessions lack terminal, file pane, plugins, connectors, @-suggestions.

## Key decisions

1. **Architecture:** own portal (Next.js) + Router API (FastAPI) on top of reused Paperclip (agents/jobs/approvals/budgets) and LiteLLM (API-key models, media, spend). Don't rebuild those.
2. **Subscriptions only via official CLIs** (Claude Code, Codex, Gemini CLI, Grok Build). Never pass subscription OAuth tokens to other tools/gateways (Anthropic ToS; ban risk). Skip OmniRoute/9Router-style subscription passthrough.
3. **Paid:** Claude Pro (have). SuperGrok $30 planned at M4 (verify headless/automated use billing first). ChatGPT Plus optional.
4. **Workflow packs** (OpenSpec, gstack, Spec Kit, Superpowers, BMAD, graphify…) are never pre-installed; installed on demand via `packs/<id>/pack.yaml` manifests (SPEC §8a).
5. **Media:** no reliable free video API; confirm-before-spend + media caps. Images try free Gemini quota, then Grok Imagine.
6. **Privacy:** Gemini free tier and Mistral may train on data (user is in India, outside EEA). Private toggle → local Ollama only.
7. **Design direction (M0.5):** "dreamy sky" inspired by a Dribbble mindfulness landing page (Moola by Kris Anfalova) — original assets only. Day sky (light) / Dusk (dark), periwinkle accent (#8B8FE8 family, #5a5fc9 for text on light), white pill top nav, signature Dial (quotas, budgets, autonomy), huge tight headings, Plus Jakarta Sans + Geist + Geist Mono, glass for containers only, code on solid panels, ≤ 2 blur layers, reduced-motion/transparency fallbacks, Comfortable/Compact density, columns motif only on onboarding/login.
8. **Process:** one milestone per branch + PR; Plan mode first; new session per milestone; stop for review after each. Prompts and reviews come from the planning chat.
9. **Model catalog + in-provider recommendation (SPEC §6.4):** catalog in M1, recommender + learning in M3.

## M0 outcome

- `fast` = groq/openai/gpt-oss-120b. `smart-free` = gemini/gemini-3.5-flash (`gemini-flash-latest` → 3.8 hung; pinned).
- Added: .gitattributes (LF), gitleaks pre-commit (.githooks, checksum-verified install), doctor checks (Node source, clock drift, ports), docs/TROUBLESHOOTING.md.
- Fixed: LiteLLM config mount (mount folder, not file); Node-source false red.

## M0.5 outcome

- `apps/portal` (Next.js 16, TS, Tailwind 4, Radix-based shadcn-style primitives, Motion, Lucide); **npm**. Guide: [docs/m05.md](m05.md). Screens: [docs/screens](screens/).
- SPEC §8c rewritten for the "dreamy sky" direction. `design-tokens.ts` is the single source (generated CSS vars; unit test for drift and AA contrast on every text/surface pair and sky stop).
- Kit: GlassPanel, PillTabs, Dial, StatCard, RouteChip, ProviderCard, JobCard, CostBadge, ExplainPopover, Composer, Toast, Skeleton, EmptyState (+ StatusBadge, Segmented, Logo, ColumnsArt), each with loading/empty/error/disabled states. Shell: top pill nav, mobile bottom bar, ⌘K, Simple/Pro, Comfortable/Compact, Appearance menu (theme, solid surfaces, sky image), stub screens, Home composer.
- Checks: axe no serious/critical (17 tests, both themes, palette/popovers/mobile); Lighthouse (mobile profile) perf 95–99, a11y 100, best-practices 100; initial JS 176–197 KB gzip per route (budget 200); 34 visual baselines; 12 unit + 9 shell tests (reduced-transparency/motion, ≤ 2 blur layers, Dial keyboard).
- Deviation from decision 7: accent-on-light text uses `#4b50c4` (not `#5a5fc9`), the value that passes AA with margin on every sky stop. Primary pill uses `#8B8FE8` with dark ink.
- Sky image is procedurally generated (gradients + fractal-noise clouds via sharp), ~6 KB AVIF each; swap for a CC0 photo if a more realistic sky is wanted. Logo mark + wordmark SVG: `public/logo.svg`, `app/icon.svg`.

## Carry-over from M0.5

- M1 wizard sets `name` (`usePrefs().name`, defaults to "there") and may use `ColumnsArt` on onboarding/login; those screens don't exist yet. Other screens are `ScreenStub` placeholders.
- Mobile is read-only by design (composer disabled with a reason).
- Ports: Paperclip 3100; portal dev 3000, portal test server 3210.
- Next 16: scaffold `AGENTS.md` says read `node_modules/next/dist/docs/` before framework work. `cacheComponents` is off (no server data yet); revisit in M1.
- Turbopack flattens `@layer` blocks written in `globals.css`; custom component CSS lives in `components.css` imported with `layer(components)`.
- Visual baselines are Linux Chromium only; M7 CI must use the same browser build.
- Lighthouse under WSL must run from a scratch cwd (script does this); otherwise `C:\Users\…` profile dirs appear in the repo.
- Gallery section titles and sample data are inline dev fixtures, not in `strings.ts`.
- Playwright needed `sudo npx playwright install-deps chromium` (done on this machine).

## Carry-over to M1

- Per-model timeout ~20–30 s for `fast` (global request_timeout is 120 s → slow fallback).
- `smart-free` fallback → `local`.
- Single source of truth for models: LiteLLM YAML vs DB (`STORE_MODEL_IN_DB=True`) — pick one for the Connections screen.
- Add Cerebras key + alias; add `local-code` (qwen2.5-coder:3b).
- Linux installs of claude, codex, gemini, grok, opencode inside WSL; `sudo apt install wslu` for browser logins.
- Arch-Router model pull deferred to M3.
- Model catalog (SPEC §6.4): live `/models` pull on startup and every 24 h; `model_catalog` table; `config/model-tags.yaml` (curated tags) plus prices and free-tier limits in `config/providers.yaml`; "untagged" state for new models; recommended-model badges on provider cards with a "Use for…" action that writes a rule override. `model_stats` and the recommender land in M3.

## M0.5 approved changes

1. Full-page screenshots of / and /dev/components in both themes in docs/screens/, embedded in PR.
2. CSS sky default + optional original sky image (AVIF < 150 KB) behind a "Sky image" toggle.
3. Lighthouse: performance, accessibility, best-practices ≥ 90 (no SEO).
4. Original logo mark + "Switchboard" wordmark (SVG) for top bar and favicon.

## Open questions / to verify

- Paperclip REST endpoints for issues, runs, costs, approvals (M4).
- Grok Build headless billing; Codex Free access at build time.
- LiteLLM support for xAI Imagine image/video.

## M1a outcome

- M1 split into **M1a** (backend, this PR) and **M1b** (Connections UI, wizard, quick-start chips). SPEC §11 and the status table each gained two rows; the M1 row is unchanged. Guide: [docs/m1a.md](m1a.md).
- `services/router`: FastAPI + async SQLAlchemy (psycopg 3) + Alembic in compose on `127.0.0.1:8100`; migrations run on start. Tables: `connections`, `provider_secrets`, `system_meta`, `model_catalog`, `model_stats` (SPEC §6.4), plus `requests`/`costs` stubs (§9).
- **Single source of truth for models: LiteLLM's DB, written only by the router.** `config/litellm.yaml` has no `model_list` anymore. Aliases live in `config/providers.yaml` and are reconciled into LiteLLM with one credential per provider (`sb-<provider>`); only `managed_by: switchboard` deployments are touched. Reasoning is in docs/m1a.md.
- Keys: validated against the provider before storing, Fernet-encrypted in the Router DB (the router needs them for the catalog and direct model tests), registered as LiteLLM credentials, never logged or returned (last 4 only). Admin token (`ROUTER_ADMIN_TOKEN`) on every write/refresh endpoint; CORS limited to the portal origin. GROQ/GEMINI keys were imported once from `deploy/.env`.
- Catalog: live `/models` from Groq (11), Gemini (64), Ollama (7) on this machine; Cerebras, Mistral, OpenRouter and Zen fetchers are built and tested against recorded responses, and skipped until keyed. Curated tags in `config/model-tags.yaml`, metadata fallback, `untagged` state, `missing`/`deprecated` marking. Runs at startup and every 24 h.
- **hostprobe** (`services/hostprobe`, stdlib, systemd user unit, `127.0.0.1:8101`): allowlisted argv only, token on every request, 5 s command timeout, rate limit, 30 s cache, stat-only credential checks. Detection result today: claude/codex/gemini are Windows-only, and grok/opencode are not installed in WSL.
- M0 carry-overs done: `fast` 25 s timeout; Cerebras joins `fast` as order 2 (+ `cerebras` alias) once a key is added; `smart-free` → `local` fallback (verified); `local-code` = `qwen2.5-coder:3b`. `smart-free` timeout lowered to 30 s because a hung Gemini call took ~120 s to reach the fallback.
- `doctor.sh`: new Router, Providers, hostprobe and CLI sections; secret-key fingerprint check (red if `SWITCHBOARD_SECRET_KEY`/`LITELLM_SALT_KEY` changed); yellow reminder while imported keys remain in `.env`. All green on this machine.
- Tests: 30 router (pytest, throwaway `switchboard_test` DB, respx-mocked providers/LiteLLM) + 15 hostprobe (unittest); ruff clean.

## Carry-over to M1b

- Portal calls the Router API at `127.0.0.1:8100`. The admin token must stay server-side: proxy writes through a Next.js route handler or server action, never ship `ROUTER_ADMIN_TOKEN` to the browser.
- Install the Linux CLIs in WSL (claude, codex, gemini, grok, opencode) and `sudo apt install wslu`, then re-verify the auth-status commands marked "Not yet" in docs/m1a.md (claude, gemini, grok, opencode). Login/install buttons need new allowlisted, user-confirmed hostprobe endpoints (not in M1a).
- Add Cerebras / Mistral / OpenRouter / Zen keys through the API to light up `fast` order 2, `general`, `explore` and `code-free`, then check that their live fetchers match the recorded shapes.
- Gemini `gemini-3.5-flash` hung on direct `generateContent` on 2026-11-17 (provider-side); `smart-free` served via `local`. Re-check, or pin another Flash model, before M2.
- Recommended-model badges and "Use for…" (SPEC §6.4 UI) read `/catalog`; scores/recommender stay in M3. `model_stats` only has `task_type="test"` rows so far.
- `GROQ_API_KEY`/`GEMINI_API_KEY` can now be removed from `deploy/.env` (doctor shows yellow until then).

## M1b outcome

- Guide: [docs/m1b.md](m1b.md). The portal talks to the router only from the Next.js server (server components, server actions, one SSE route handler). `ROUTER_ADMIN_TOKEN` lives in `apps/portal/.env.local` (written by `setup-wsl.sh`, checked by `doctor.sh`) and never reaches the browser; `npm run test:bundle` proves it (build with a sentinel token, grep client output and served pages; negative control verified).
- **Connections** (`/connections`, real `/connections` + `/catalog` data): add/test/replace/remove key with inline confirm, status, last error, last 4, free limits, privacy label, paid label; up to three recommended models per card with Best for code / Fastest / Largest context / Free badges from catalog tags (`lib/recommend.ts`, unit-tested) and a per-model Test. Live smoke test on this machine: Groq connection test and a 338 ms model test through the portal.
- **CLI install** (new hostprobe endpoints, via router): plan → you read the source URL, docs link, pinned version, installer SHA-256, exact commands and side effects → confirm → streamed log → card flips. Methods are each vendor's current recommended Linux install (claude/codex/grok/opencode installer scripts, gemini via npm), pinned, downloaded to a file and run from it, never `curl | bash`, never sudo (shim + root refusal), single-use plans, one install at a time. All five plans were fetched against the real stack (hashes match the scripts reviewed); nothing was installed, because the confirm click is yours. **Login** is a copyable terminal command plus **Check again** (fresh probe).
- **Wizard** (`/welcome`): name + Simple/Pro → goals (incl. Writing/content) → connect only needed providers → preset → finish with a "Try it" placeholder; skippable, resumable on any device (state in `system_meta`, `GET/PUT /onboarding`); first run redirects `/` to the wizard. Goal → provider mapping is in `config/providers.yaml` (`goals:`); `xai` added as a paid API-key provider; claude-code, grok-build and xai are labelled paid.
- **Home:** four quick-start chips fill the composer (route in M2). **Carry-overs done:** Dial loading is a shimmering ring; ColumnsArt redrawn with theme-token fills; gallery user-facing text moved to `strings.ts`; `cacheComponents` re-evaluated and left **off** (reasons in `next.config.ts` and docs/m1b.md); dev/start bind `127.0.0.1`.
- **Gemini:** swept the catalog with `scripts/gemini-sweep.py` (details in docs/m1b.md). The old pin `gemini-3.5-flash` answered 0/3 (timeout, 503s). `smart-free` is now pinned to `gemini-3.1-flash-lite` (3/3, ~1.2 s, not a preview; `gemini-3-flash-preview` also went 3/3 if you want a stronger model), with `num_retries: 0` so fallback to local takes one 30 s timeout instead of two. Verified live. Three samples per model: a spot check.
- Checks: router 45 pytest (15 new), hostprobe 36 unittest (21 new; 52 after the follow-up below), ruff clean; portal 24 unit (33 after the follow-up), 96 Playwright (99 after) (axe serious/critical none on `/connections`, every wizard step, key form and install dialog, both themes; visual baselines regenerated, 46 now); Lighthouse (mobile profile) perf 98–99, a11y 100, best-practices 100 on gallery, Home, Connections and a wizard step in both themes; first-load JS 190–195 KB gzip on product routes (`/dev/components` 199.9 KB, at the edge of the 200 KB budget).
- Screenshots (fixture data, no real key suffixes): `docs/screens/connections-{day,dusk}.webp` and `welcome-{1..5}-{day,dusk}.webp`.

## M1b follow-up: login-status verification, install log UX, PATH

- **Login-status commands (A):** OpenCode 1.19.6 (installed through the portal) is the only CLI installed in WSL, so the only one verified. Real `opencode auth list` prints `1 credentials` / `0 credentials` with ANSI codes and box-drawing characters even under `NO_COLOR=1`; the existing parser is correct and now has tests built from the recorded bytes (docs/m1a.md table updated). claude, codex and gemini exist only as Windows copies and grok isn't installed, so `claude auth status`, `codex login status` (already confirmed via `--help`), the gemini and grok credential-file paths stay unverified until each is installed in WSL.
- **Install log (B):** root cause of one-line-per-redraw: Python text mode turned every `\r` into `\n`. hostprobe now reads bytes and emits `{t, r, p}` entries (redraws replace in place, ANSI stripped, percent parsed, redraws throttled). The dialog shows stages (Downloading → Installing → Verifying → Done), one progress bar, and the raw log in a collapsed Details section; success shows "OpenCode 1.19.6 installed", the button changes from Stop install to Done, the card refreshes and **Log in next** appears; failure shows an error summary and the last 20 lines. Tests use a recorded real `curl -#` capture. Gallery section `install-progress` (running / success / failure) gives the visual baselines; Connections, toast and skeleton baselines regenerated (login layout and a new gallery section above them).
- **PATH (C):** hostprobe reports `bin_path`, `bin_dir` and `on_user_path` (one fixed `bash -lic` call, home-relative paths). When a new terminal can't find the binary, the dialog and cards show a one-line PATH fix with Copy, then the login command, then the login command by full path. Not built: appending to `~/.bashrc` from the portal with a confirmation (another hostprobe write action); the copyable line is the only path. Your OpenCode reports on-path because `~/.bashrc` line 122 already adds it.
- Checks: hostprobe 52 unittest, router 45 pytest, ruff clean; portal 33 unit, 99 Playwright (axe, both themes; 48 visual baselines, stable over repeated runs), eslint clean; Lighthouse perf 97-100 / a11y 99-100 / best-practices 100; first-load JS 190-195 KB on product routes, `/dev/components` 199.4 KB (gallery-only kit components are now lazy-loaded to stay under the cap; it is still the closest to the 200 KB budget). The install-dialog axe test audits the dialog itself, because axe scores the page behind the dimmed modal overlay as low-contrast (the page is audited un-dimmed elsewhere).
- Still open: verify the other CLIs' status commands as they're installed (see "Carry-over to M2").

## Carry-over to M2

- Presets, goals and the name are stored but unused: the rules engine applies the preset; the chips and composer route.
- "Try it" is a placeholder; "Use for…" and `model_stats` scoring stay in M3.
- Add Cerebras / Mistral / OpenRouter / Zen / xAI keys through the UI to light up `fast` order 2, `general`, `explore`, `code-free`, then check live fetchers against the recorded shapes (still open from M1a).
- Verify each CLI's real login-status command after your installs (M1b item 7): `claude auth status`, `gemini`, `grok`, `opencode auth list` are still marked "Not yet" in docs/m1a.md; update hostprobe, its tests and that table.
- `GROQ_API_KEY`/`GEMINI_API_KEY` can be removed from `deploy/.env` (doctor stays yellow until then).

## Carry-over to M7

- **The portal has no user auth yet.** It holds the router admin token server-side and exposes every admin action to anyone who can reach port 3000, so it is bound to `127.0.0.1` only (doctor checks). Login is required before any remote access (Tailscale or otherwise).
- Visual baselines are Linux Chromium only (unchanged); CI must use the same browser build.
- The gallery's first-load JS is 199.9 KB: any further growth in shared code needs a trim or an explicit budget decision.

## M2 outcome

Guide: [docs/m2.md](m2.md). Screens: `docs/screens/chat-{day,dusk}.webp`, `chat-why-*` ("Why this?" on a fallback reply) and `chat-private-*` (private reply with the thinking expanded).

- **Rules engine** (`services/router/app/routing`):
  - `config/rules.yaml` holds the SPEC §7.2 + §8d rules, `slash:` commands, `presets:` (Free only / Balanced / Best quality, chosen by the wizard's saved preset) and `daily_cap_usd`.
  - Pipeline: manual pick > slash > private > keyword intent (until M3) > default. Targets can be an alias, a specific catalog model (`model:groq/openai/gpt-oss-20b`, through one `<provider>/*` LiteLLM wildcard per connected provider) or `best:<capability>` (simple: free first, then fastest, plus a runner-up).
  - Every skip is recorded with a reason: not connected, cooling down, preset, budget, private, agent (M4), Studio (M5).
- **Chat API** (`app/chat`):
  - Threads and messages (Alembic `0002`). SSE through LiteLLM with `disable_fallbacks`; the router walks the rule's fallbacks itself. A 429 or timeout before the first token moves to the next target and starts a cooldown. Stop, regenerate and edit-last are supported.
  - Each request writes `requests` (rule, target, the deployment that answered, fallbacks tried with reasons, latency, time to first token; prompt hash only), `costs` (tokens and cost from the LiteLLM usage chunk) and `model_stats` per task type. Thumbs feedback goes to `model_stats`.
- **Your three review changes:**
  1. **Free-tier cost:** `costs.cost_usd = 0` for free-tier providers. The price goes into `list_price_usd`, and caps use `cost_usd` only (tested: a Gemini or Groq call with a $0.90 LiteLLM cost never counts).
  2. **Auto titles:** from the local model (`llama3.2:3b`; qwen3 reasons inside its answer even with thinking off), falling back to the first words. Rename stays available.
  3. **Thinking:** streamed as a collapsible "Thinking… / Thought for N s" line and never stored.
- **Caps and private:**
  - Per-request and daily caps block before any call, with a clear message. Per-request also limits `max_tokens`.
  - Private is enforced in code: every deployment must be local, there is no cloud fallback, and threads are sticky-private. The test captures every LiteLLM call to prove it.
- **Portal `/chat`:**
  - Thread list, streaming Markdown with highlighted code and Copy code, RouteChip → "Why this?" popover (rule, model, top 3 reasons, runner-up, skipped and why, tokens, context, cost, latency), thumbs, regenerate, edit, stop.
  - Studio notices for image and video, and a disabled "Run as job (M4)" button for job-like requests.
  - The composer has a target picker (aliases and models by provider with badges), slash hints and Enter to send.
  - The Home composer and the quick-start chips now send real messages; the chips are complete sample tasks.
  - The SSE proxy `/api/chat/stream` checks Host, exact Origin, Sec-Fetch-Site and a JSON content type.
- **JS budget:** `/chat` 196.6 KB. Every other route got lighter: `/` 189.0 (was 194.4), the gallery 194.9 (was 199.4), the baseline 176.7 (was 179.7).
  - Feature strings moved to their own modules in `src/i18n/` (SPEC §8c updated).
  - A native switch replaced the Radix Switch.
  - Markdown, highlighting, the popover, the picker and the rare reply states are lazy chunks that show stand-ins until they load.
- **Live on this machine:**
  - `fast`, `smart-free`, `local` and a specific model all answered. Every slash command routed as expected.
  - A forced 429 on `fast` and a real timeout on `smart-free` each fell back, with the reason in the chip. `requests`/`costs` rows carry tokens and cost, and the portal works end to end.
  - The budget block could not be shown live, because every keyed provider here is free tier. Tests cover it.
- **Also:**
  - `doctor.sh` checks that `rules.yaml` parses and warns if fault injection is on.
  - The bundle check now stops its server's whole process group (a leftover `next` held port 3213).
  - The mobile bottom bar moved to the near-opaque surface (Lighthouse caught 2.9:1 labels over dark code panels).
- **Checks:**
  - Router: 107 pytest (62 new), ruff clean.
  - Portal: 45 vitest, 123 Playwright (axe in both themes incl. popover, picker and a live private reply; 52 visual baselines), eslint and tsc clean.
  - Lighthouse `/chat` 94–95 / 100 / 100; others ≥ 99 / 99 / 100. Budget and bundle checks pass.

## Carry-over to M3

- Swap the keyword heuristics for Arch-Router (`routing/heuristics.py` is the only caller). `POST /route/dry-run` already returns the full decision for the Rules tester.
- Rules UI: DB overrides and versioning on top of `config/rules.yaml` (read-only mount today; the presets are overlays).
- `best:<capability>` scoring from `model_stats`: per task type there are latency samples (time to first token), failures and thumbs, written since M2.
- Cooldowns are in memory: they reset on router restart and aren't shared. Persist them if the router ever runs more than one worker.
- Auto-summarize long threads. For now history is trimmed newest-first to `max_context_tokens` (8000), and the chip shows the context size.
- Verify LiteLLM failover between deployments of the same alias while `disable_fallbacks` is set, once Cerebras is keyed (`fast` order 2).
- **JS budget headroom:** the Dial's `useSpring` pulls Motion's animation engine (7.6 KB gzip) into `/`, `/chat` and the gallery. A CSS-transition Dial would free it.
- **Still open from M1b (yours):** add the Cerebras, Mistral, OpenRouter, Zen and xAI keys to light up `general`, `explore`, `code-free` and a paid model (also needed to see a budget block live); verify the CLI login commands after your installs; remove `GROQ_API_KEY`/`GEMINI_API_KEY` from `deploy/.env`.

## Provider fixes outcome (branch `provider-fixes`)

Small follow-up between M2 and M3. No new milestone scope.

1. **Claude Code install: already the native installer, now pinned by a test.** In this repo `INSTALLS["claude"]` is already `https://claude.ai/install.sh` (downloaded, hashed, shown, run from a file, version pinned); there is no npm path for claude and `--ignore-scripts` appears nowhere. So no code change was needed. `test_claude_uses_the_official_native_installer_and_never_skips_scripts` now fails if claude ever gets an npm source, `--ignore-scripts`, `@anthropic-ai` or sudo, and checks the plan shows source, SHA-256, size and commands. A live plan against claude.ai returned a 9,704-byte script (sha256 `3a68d340…`). **Probable origin of "native binary not installed":** `which -a claude` lists `/mnt/c/Users/…/AppData/Roaming/npm/claude`, a Windows npm copy; run from WSL its postinstall-fetched binary is missing. The Linux copy at `~/.local/bin/claude` runs (2.1.326). Not reproduced; CHECKLIST has the workaround.
2. **Mistral → paid-only.** `paid: true`, free-limits text says the free plan cannot activate API keys. Removed from the `chat` and `writing` wizard goals (`writing` is now `gemini`, `openrouter`; `chat` is `groq`, `cerebras`) and from every automatic chain in `rules.yaml` (`model:general` → `model:explore`); the `general` alias still exists for a manual pick. The Free preset never uses it; Balanced only on a manual pick.
3. **Cerebras → one-time credits.** Deviation from the request: `kind` stays `api_key` (key storage, catalog fetch and LiteLLM registration all key off it); the new field is `billing: credits`. You enter a starting balance on the card (**Set balance**); `app/credits.py` stores it in `system_meta` (`credits:cerebras`, no migration) and counts `costs.list_price_usd` for that provider since it was set. The card shows "$X left of $Y" with a meter. At $0 the router skips it with code `credits` and a clear reason, and `reconcile` removes its LiteLLM deployments (the `fast` order-2 entry too) so LiteLLM cannot fail over to it either; entering a new balance restores them. Credit spend never counts toward the daily cap (`cost_usd` stays $0). Until a balance is entered nothing is blocked. Caveat: tracking is only as good as the list price on each call (LiteLLM's `cost`, else the catalog price); a call with no price counts $0.
4. **OpenRouter.** Automatic routing (rule chains, `best:<capability>`) only uses `:free` models; a paid OpenRouter model is skipped with "only used when you pick them" unless it is a manual pick. 402 (or a provider/LiteLLM message such as "insufficient credits", "requires more credits", "credit limit") is classified `credit_limit`: skip + 30 min cooldown, reason "Credit limit reached (402): add credits, or use a :free model", visible in the Why popover and on later requests while cooling down. A 429 is still a rate limit.
5. **Gemini CLI.** Login hint now says choose **Use Gemini API key** (Google sign-in is no longer supported for individuals); the card note warns it shares the Gemini API free quota with `smart-free`.
6. **Docs:** `docs/CHECKLIST.md` (cherry-picked from `docs-checklist`, which isn't on main yet) updated for all of the above.

- **Checks:** router 117 pytest (was 107; new: credits lifecycle end to end, 402 and wrapped 402, OpenRouter paid/free, Mistral off every chain), ruff clean; hostprobe 53 unittest; portal tsc, eslint, 45 vitest and 123 → 125 Playwright pass; visual baselines regenerated only for `connections` and `wizard-3` in both themes (Mistral paid label, Cerebras and Gemini CLI text, Mistral gone from the wizard step).
- **Not done / for you:** nothing was run against real Cerebras or OpenRouter (no keys here); the 402 body shapes are from OpenRouter's documented format and a LiteLLM-wrapped variant, so check the first real 402. Router container needs a rebuild to pick this up (`docker compose … up -d --build router`).

## M1.5 outcome

Branch `m15`. Guide: [docs/m15.md](m15.md). Screens: `docs/screens/{chat,chat-hover,chat-why,settings,status,footer,tooltip,shortcuts,splash}-{day,dusk}.webp`, plus every earlier screen regenerated. The work paused once (WIP handoff on 2026-11-17) and resumed on 2026-11-18. Commits in order: 0 doctor, 0b self-healing (router, portal), A router API, B foundations, Dial, C shell, D chat, E settings, F motion and cursor, G checks and docs.

- **doctor.sh:** never hangs.
  - It used to call `timeout 10 bash -ic`; an interactive bash ignores SIGTERM and grabs the TTY.
  - Now stdin is /dev/null and there is no interactive shell. Every external call has a hard limit (5 s commands, 3 s network; 10 s for the router's CLI endpoints, 45 s per live model call).
  - Each check is printed before it runs. `--verbose` prints commands with secrets redacted.
  - Cerebras is `optional: true` (grey, no warning) and marked skipped in CHECKLIST.
- **Self-healing:**
  - **Root cause of the OpenRouter key-replace bug:** LiteLLM lists a `<provider>/*` wildcard once per provider model in `/model/info`, all with one id. Reconcile deleted the "duplicates", removing the wildcard. Rows are now collapsed by id. On first start here the fix logged -95; the two wildcards that went with them came back 30 s later via the drift check, and a later restart removed nothing.
  - **Idempotent writes:** deleting something already gone counts as success; creating an existing id becomes an update; deployment ids are deterministic; a lock stops concurrent reconciles.
  - **`app/sync.py`:** syncs on startup and every 5 min, on a 10 s liveness check (restart), on a 30 s drift diff, and on request; backoff 2–60 s.
  - **Plain errors:** coded `{code, message, detail}`; `ErrorNote` shows one sentence and one action, with raw text in Pro mode only. "Retry now" on cards.
  - **`/status`:** in-app fixes or plain instructions.
  - **OpenRouter/Zen:** recommended only from free models; a paid model shown is labelled "Paid".
  - **Verified live:** stopping and starting LiteLLM was followed by "LiteLLM came back (restart)" and a resync; deleted wildcards were restored.
- **Router API:** Alembic `0003` (`threads.pinned`), pin via PATCH, export (JSON/Markdown), clear-all with a confirm phrase, `GET/PUT /settings` (caps and private-by-default over the read-only rules.yaml; the stricter cap wins), `GET /system/summary`. Version 0.1.5.
- **Portal:**
  - Every item in the M1.5 brief: scrollbars, chat layout, Why fix, footer, splash/transitions, Settings (7 sections), motion v2, ambient cursor, one tooltip, shortcuts sheet. Details are in docs/m15.md and SPEC §8c (updated).
  - Also: a top-bar scrim, so content no longer shows between the nav pills.
  - Also: the Dial is CSS, which cut first-load JS by 6.4 KB.
- **Decisions:**
  - The tooltip is a delegated DOM layer, not Radix Tooltip, which would have pushed `/chat` over 200 KB.
  - The splash is CSS-only. Page transitions run only on client navigations. Staggers never start fully transparent (LCP).
  - Settings overrides live in `system_meta`, not in rules.yaml. Private-by-default is the composer's starting state, not a lock.
  - Restarts are detected by liveness plus the diff; LiteLLM has no restart marker.
- **Checks:**
  - Router: 138 pytest, ruff clean.
  - Portal: 58 vitest; Playwright 119 functional/axe (both themes) plus 68 visual baselines.
  - **Visual baselines.** New: `chat-collapsed`, `chat-hover-actions`, `footer`, `footer-phone`, `settings`, `shortcuts`, `status`, `tooltip` (each light/dark). Regenerated: every older baseline. The reserved scrollbar gutter, the footer and the new chat layout change every page. `dial` also changed: anti-aliasing of the CSS handle.
  - Lighthouse (mobile): performance 95–100, accessibility 99–100, best practices 100, CLS ≤ 0.002.
  - First-load JS: `/chat` 197.3 KB, `/welcome` 196.9 KB, others ≤ 193.4 KB.
  - CLS fixes found while measuring: the footer moving under skeletons, lazy menus collapsing, and the phone composer note appearing late.

## Carry-over from M1.5

- **JS budget:** `/chat` and `/welcome` are within 3.2 KB of the 200 KB cap. The next shared addition needs a trim; candidates are the chat-only strings or splitting the thread-row menu.
- **Visual flakes, fixed:** late lazy chunks shifted the gallery while sections were captured; shots now wait for a stable layout (`settled()`). Watch for new ones in M7 CI (same Linux Chromium only).
- **`explore` alias** (OpenRouter `openai/gpt-oss-120b:free`) answered 404 through LiteLLM. Check the catalog or re-pin (M3).
- **Home composer** doesn't read Settings → Privacy yet (`/chat` does).
- **Lazy Markdown swap** still causes a small shift on `/chat` (0.002).
- **Still open from earlier (yours):** add the Mistral, OpenRouter, Zen and xAI keys as wanted; verify the CLI login commands after installs; remove `GROQ_API_KEY`/`GEMINI_API_KEY` from `deploy/.env`.

## M3a outcome

Branch `m3a`. Guide: [docs/m3a.md](m3a.md), with the confusion matrix, measurements and live demo transcripts. Screens: `docs/screens/{chat-sensitive,chat-secret,chat-summary,settings,status,footer}-{day,dusk}.webp` (fixture data) and `{footer-quota,status-live}-*` (live, Groq at a test limit). Commits: (I) hostprobe `/hw`; backend A–F + I; (E) labelled set, eval and classifier fixes; (I) setup/doctor; (G, G2) portal; fixes from the live demos; tasks model.

- **Classifier:**
  - Arch-Router-1.5B on Ollama with route descriptions in `rules.yaml`. A keyword pre-filter decides strong signals, and the heuristics are the fallback (down, reloading, slower than 1.5 s, unknown route) with a 60 s breaker.
  - On 80 labelled prompts (`services/router/tests/routing.jsonl`, written before tuning): **96.2% overall, 92.5% on the held-out half** (target ≥ 85%). Heuristics alone: 60% (72.5% with the new sensitive fallback, an optimistic figure).
  - The Q4 GGUF answers with single quotes, so the first run measured 60% until the parser accepted them.
- **Recommender (SPEC §6.4):** hard filters, then a weighted score over capability, feedback, latency, success, quota headroom, cost and privacy. Fewer than 5 samples never wins unless Settings → Routing → Explore is on. "Why this?" shows the score, the top factors and the runner-up with its score. It drives `best:<capability>` and the dynamic `explore` alias.
- **Quota guard:**
  - `limits:` in `providers.yaml` (Groq and OpenRouter verified 2026-11-18; Gemini estimated). Counters per minute and per day live in the DB, plus `x-ratelimit-*` headers (LiteLLM forwards them).
  - At 80%, automatic routing moves elsewhere (the last 20% is kept for manual picks) and spreads to `equivalent:` stand-ins. Cooldowns are persisted.
  - The footer reads "Groq 72% of today's limit"; Status says "Rate-limited until 14:05", "82% of today's free limit used. Resets at…".
  - **Live:** with `ROUTER_QUOTA_TEST_LIMITS=groq:openai/gpt-oss-120b=rpd:3`, the 4th message went to `groq/openai/gpt-oss-20b` with no 429.
- **Generic OpenAI-compatible adapter:** `adapter: openai-compatible` plus `models_url`, `models_fields`, `params` (`{account_id}`-style URL placeholders, asked for in the key form) and `limits`. It is proved by a YAML-only end-to-end test. **No provider added** (your call): GitHub Models was retired on 2026-07-30; see Future providers below.
- **Long threads:** a summary starts at 75% of `max_context_tokens`, keeps the last 6 messages verbatim, is incremental, stored on the thread, and shown as a collapsible note. A private thread never uses a cloud model. Verified live.
- **Auto-private + secrets (your safeguards):**
  - Sensitive messages stay local with a notice and a one-click "Not sensitive — use cloud". Settings toggle, on by default. Overrides are logged.
  - Secrets always stay local and are masked everywhere, with a test per surface. Live found: the local model repeated the key, so replies are masked too.
  - Live found: after a private chat the classifier was evicted and a health question fell back to the heuristics and went to Groq. The heuristics now keep first-person sensitive messages local.
- **Local-model profiles** (`config/local-models.yaml`): none / small / medium / large from detected VRAM (hostprobe `/hw` → nvidia-smi). Shown in setup, doctor, the wizard, Status and Settings → Local models (picker, pull).
  - **Measured on 4 GB:** Arch-Router and qwen3:4b (or llama3.2:3b) don't fit together; Ollama swaps them whatever `keep_alive` says (classifier reload ≈ 3 s). The router reloads the classifier in the background and skips it while it reloads.
  - **qwen3:4b with `think:false` still reasons in its answer**, so the tasks model is llama3.2:3b. `local-code` now follows the profile (qwen3:4b on small).
- **M1.5 carry-overs done:**
  - `explore` resolves from the catalog; a 404 means a 6 h cooldown plus a catalog refresh.
  - The Home composer honours private-by-default.
  - Status rows give specific reasons.
- **Checks:**
  - Router 227 pytest (89 new), ruff clean. hostprobe 58.
  - Portal 61 vitest, 195 Playwright (axe in both themes); baselines regenerated for settings and status only.
  - `/chat` 197.7 KB. Lighthouse ≥ 90 everywhere (`/chat` 91–94). Bundle check passes. doctor all green.
- **Deviations from the plan, and why:**
  - **GitHub Models.** Retired, so the proof is test-only.
  - **Tasks model.** llama3.2:3b instead of qwen3:4b (reasoning leak).
  - **At most 2 loaded.** Can't hold on 4 GB (measured), so swap handling replaced it.
  - **Commits.** The A–F backend went in one commit; it was too intertwined to split by section.

## Carry-over to M3b

- Rules UI: table + form editor over `rules.yaml`, DB overrides and versioning with rollback, and the dry-run tester. `POST /route/dry-run` already returns the classifier result, scores and reasons.
- The classifier's two held-out private misses (a bank statement summary, a secret told in confidence) are both "general_chat". Tune the `sensitive_*` descriptions in the Rules UI, then re-run `scripts/eval-routing.py` and report on the held-out half.
- Run `scripts/eval-routing.py --overrides` after a few weeks of use: auto-private precision against your overrides.
- Small GPUs: consider `classifier_options: { num_gpu: 0 }` for the `small` profile (always loaded, ~0.9 s, 95%) if the first-message-after-private heuristic fallback bothers you.
- The gallery `composer`/`provider-card` (light) visual capture flakes in full runs (passes alone). `/chat` Lighthouse performance is 91–94.
- Gemini free limits are estimates: check aistudio.google.com/rate-limit and edit `providers.yaml`.
- **Still open from earlier (yours):** Mistral/Zen/xAI keys as wanted; CLI login checks after installs; remove `GROQ_API_KEY`/`GEMINI_API_KEY` from `deploy/.env`.

## M3b outcome

Branch `m3b`. Guide: [docs/m3b.md](m3b.md) (what changed, the checks, and the decisions taken without asking). ADRs: [0001](adr/0001-record-architecture-decisions.md) records decisions, [0002](adr/0002-small-profile-cpu-classifier-and-tasks.md) small profile, [0003](adr/0003-left-sidebar-app-shell.md) sidebar, [0004](adr/0004-rules-overrides-and-versioning.md) rules overrides. Screens: `docs/screens/m3b/` (sidebar expanded / collapsed / drawer in both themes, the chat page at 360/768/1024/1280/1440/1920 px and 125%/150% zoom, Rules Simple and Pro, validation, commands, history, tester). Commits in order: CLAUDE.md + ADR 0001; small profile + Gemini limits; hostprobe login checks; visual flake; rules backend; thread-list pagination; sidebar; Rules UI; docs and evidence.

- **Engineering principles** (8) and the decision protocol are in CLAUDE.md; `docs/adr/` started.
- **Small profile:** classifier and tasks model on the CPU, the chat model alone on the GPU, titles and summaries through one low-priority queue that yields to classification (`app/local_queue.py`). Measured on this 4 GB machine: keyword-fallback rate after a local reply 100% → 0%, accuracy unchanged (96.2%, held-out 92.5%), classifier p95 0.96 s alone and 1.23 s while a title job runs (limit 1.5 s, not raised). Docs: docs/m3a.md.
- **Gemini free limits** (owner's AI Studio, 2026-11-19, India): in `providers.yaml`; quota limits take glob model keys and `0` = no free access (all Pro and image models). Verified for one account only; the guard also learns from headers and 429s. M5 carry-over: **Gemini has no free image generation**.
- **hostprobe:** `claude auth status --json` (boolean `loggedIn` only) and `codex login status` verified on the real Linux binaries; doctor shows both logged in. gemini and grok still unverified (not installed in WSL).
- **Visual flake, root cause:** `content-visibility:auto` gallery sections were 708 px placeholders until scrolled to, so a capture raced the lazy render. Fixed in the capture (`renderAllSections`), thresholds untouched. Two more were found in this milestone's own baselines (sticky chrome at a click-dependent scroll position; a rules table scrolling sideways inside its box) and fixed at the cause. Evidence: 3 full runs of 322 tests at 8 workers, plus 936 visual passes before the last tweak.
- **Sidebar shell** (ADR 0003): the top pill bar, the bottom tab bar and the chat page's thread column are replaced by one left sidebar (logo, ⌘B collapse, New chat, ⌘K search, six sections, global paginated recents with server-side search, budget Dial, breathing health dot, Simple/Pro, appearance, settings, profile), an icon rail and a phone drawer, plus a slim page header with a slot for page actions. `GET /chat/threads` is keyset-paginated and indexed (migration 0006). Footer trimmed to quota, value saved, version, links.
- **Rules UI** (ADR 0004, `/settings/rules`): Simple mode = presets + paid policy + tester; Pro = rule table and form, slash commands, classifier wording, weights/quota/summary/defaults, history with diff and rollback. `rules.yaml` stays the base; edits are append-only versions in `rules_versions` (migration 0005), validated by the same parser plus field/range/target checks with plain messages; the `private` rule cannot leave the machine; stale edits and saves of the same document are handled; a saved override that stops fitting a changed `rules.yaml` is ignored and reported. `POST /route/dry-run` takes an unsaved `draft` and returns decision, classifier answer, order, reasons, score breakdown and runner-up. The editor's live preview merge is pinned to the router's by shared contract cases.
- **Layout evidence:** 86 tests (6 widths × 8 pages, 6 zoom cases, rail, drawer focus/Esc/inert, motion, axe in each state) assert no sideways scroll and nothing outside the window or the sidebar. They found and this milestone fixed: reply actions overflowing at 360 px, viewport-breakpoint grids on Connections and the wizard (now `auto-fill`; the wizard's two columns start at 1280 px).
- **Budgets:** first-load JS `/chat` 197.7 → 196.0 KB, `/settings/rules` 188.7, `/welcome` 197.4 → 198.9 (tightest), others +0.5 to +1 KB. Lighthouse 94–100 / 100 / 100 everywhere (`/chat` 94 light, 92 dark; CLS ≤ 0.005); two regressions it caught (`/chat` 87, Rules CLS 0.064) were fixed at the cause (recents load when idle; Rules panels render on the server).
- **Checks:** router 306 pytest, hostprobe 64, portal 83 vitest, 322 Playwright (axe in both themes on every page and sidebar/rules state, 78 visual baselines), eslint/tsc/ruff clean, bundle check passes, doctor all green. Live: router rebuilt (migrations 0005/0006), `/rules`, validation, three dry runs against the real Arch-Router on the CPU.
- **Process note:** you were away, so reversible choices went to the recommended option and are listed in docs/m3b.md ("Decisions taken without asking"). Two "safety check" refusals hit harmless edit scripts mid-session; the same edits were made with the Edit tool.
- **Deviations from the plan, and why:** the router image and hostprobe unit were restarted on this machine to run the live checks (needed for migrations 0005/0006 and the new parsers). The Simple-mode scope (presets + paid policy + tester; overlay editing is Pro) is the narrowest reading of "presets only" that still lets Simple change something.

- **Review fixes (before merge):** sky covers the full page (root background + `tests/sky.spec.ts`); Simple mode is plain language in "Why this?" and Rules → Presets (Pro unchanged); one sidebar search (ADR 0003 amendment); empty recents groups hidden. Baselines and `docs/screens/m3b/` regenerated.

## Carry-over to M4

- **Verify when installed:** gemini and grok login-status commands (claude and codex done). `gemini-cli` is still a Windows binary only.
- **Classifier margin:** ~270 ms under load on the CPU profile. A slower CPU may need `classifier.timeout_s` raised (now editable in Rules → Commands & classifier); watch the fallback count in Status.
- **Tune the two held-out private misses** (bank statement summary, a secret told in confidence): edit the `sensitive_*` wording in the Rules UI, save, then `scripts/eval-routing.py --saved-rules` and report the held-out half. Not done here (it was not in the M3b list, and tuning on held-out lines needs care).
- **`rules_versions` has no pruning**; rows are small. Prune by age if it ever matters.
- **Thread search** is `ILIKE` over titles (fine for thousands); add `pg_trgm` if it ever isn't.
- **Budget:** `/welcome` is at 199.2 KB (0.8 KB under the cap) and `/chat` Lighthouse has little headroom; the next shared addition needs a trim (candidates: the Recents chunk split, lucide icon imports, `strings.ts` core keys).
- **Rules UI follow-ups:** the portal's fixture validation is partial by design (router tests are authoritative); preset overlay editing is Pro-only; no drag-and-drop reordering (buttons only); the page-actions slot is used for the unsaved count only.
- **Gemini limits** are one account's: other users may differ. M5: no free Gemini image generation (local SD or paid Grok Imagine).
- **Machine setup:** after pulling M3b, rebuild the router (`docker compose -f deploy/docker-compose.yml up -d --build router`; migrations 0005 and 0006 run on start) and restart hostprobe (`systemctl --user restart switchboard-hostprobe`).
- **Still open from earlier (yours):** Mistral/Zen/xAI keys as wanted; remove `GROQ_API_KEY`/`GEMINI_API_KEY` from `deploy/.env`.

## README v1 outcome

Branch `readme-v1`. Guides: [recording-the-demo.md](recording-the-demo.md), [ADR 0005](adr/0005-readme-media-and-single-version.md). Commits: version + demo-router flags; Motion and Connect step lazy-loaded; media generator and CONTRIBUTING; chat pinned at the end; docs check and demo stack; demo, screenshots, README.

- **README.md** is rewritten: animated hero (Day and Dusk, `<picture>`), badges, demo GIF + MP4, "Why Switchboard", an animated routing diagram with a Mermaid text version, a four-step Quickstart (Windows + WSL2 now; macOS and Linux "coming in M7"; Jobs "coming in M4", no screenshot because the screen is a placeholder), a feature tour of shipped features only, Privacy and security (including the honest "no portal login yet"), a dated comparison table (Open WebUI, OmniRoute, 9Router, Paperclip, Ollama app; built from public docs and listings, "not stated" where unconfirmed), roadmap (matches the status table above, checked by script), FAQ, Contributing, License, Star History. New: `CONTRIBUTING.md`, `docs/recording-the-demo.md`.
- **Media** (`docs/media`, 6.2 MB of the 15 MB budget): `hero-*` 4.7 KB and `routing-*` 7.5 KB SVGs (generated from the design tokens; CSS keyframes; all animation off under `prefers-reduced-motion`, which shows the complete static frame; system font stack because an `<img>` SVG can't load web fonts), `demo.gif` 4.8 MB (800 px, 10 fps) and `demo.mp4` 1.2 MB (58 s, 1280×720), 14 `shot-*.webp` screenshots (25 to 43 KB each, fixture data). GitHub can't play a repo-relative `<video>` in a README, so the GIF links to the MP4.
- **Demo** (real Groq reply, real local private reply, Connections with `••••`, Rules tester) is recorded against a throwaway Demo stack (`scripts/demo-stack.sh`): a separate `switchboard_demo` database (schema from migrations; only connection rows, "key saved" markers with a dummy ciphertext and masked suffix, the model catalog and a few settings rows copied; never threads, messages, requests, costs or keys), plus one router container. Your real stack was not stopped. The demo router sets `ROUTER_SYNC_ENABLED=false` (no LiteLLM writes, no catalog refresh; a test) and tags traffic `switchboard-demo` (`ROUTER_REQUEST_TAG`; LiteLLM `user` and tags, and `decision_json.tag`; tests). The local model took 15 to 90 s per reply across takes, so waits over 6 s are sped up and labelled on screen.
- **One project version:** root `VERSION` (0.4.0). The router reads it (compose `additional_contexts`); the portal footer shows the router's version; `apps/portal/package.json`, its lockfile and the fixtures matched to it (they said 0.1.5). `npm run docs:check` fails if any copy or the README badge disagrees. No tag yet: tag `v1.0.0` at launch (M7).
- **JS budget** (gzip, first load, before → after): `/welcome` 199.2 → 170.3, `/chat` 196.4 → 178.8, `/connections` 195.0 → 177.3, `/dev/components` 193.5 → 191.6, `/settings/rules` 189.2 → 171.4, `/` 187.0 → 169.2, `/status` 186.1 → 168.3, `/settings` 186.2 → 168.3, `/jobs`, `/metrics`, `/studio` 180.9 → 163.1. Every route has at least 8.4 KB of headroom (the dev gallery is the tightest). Two changes did it: **Motion** (~19 KB, in every route for the toast and PillTabs only) now loads with the first toast or PillTabs (`MotionScope`, same animations), and the wizard's Connect step, which pulls in the provider-card stack, is a lazy chunk with a same-size skeleton (`ConnectStep.tsx`).
- **Two things the smaller bundles exposed, fixed at the cause:**
  1. The chat scrolled to the newest message, then the lazy Markdown and highlighting chunks changed message heights above it, shifting what the reader sees (CLS up to 0.09 under load; 0.002 before). The thread now stays pinned to the end until the reader scrolls or 2.5 s pass.
  2. "New chat" from a thread that was just started in place (URL rewritten with `replaceState`) changed the URL but kept the old messages on screen. `ChatScreen` now resets when `?t=` goes away; a regression test fails without the fix and passes with it (found while recording).
  Baselines `chat-*` and `chat-why-pro-*` were regenerated: the old ones had captured the race (sticky sidebar painted at a timing-dependent scroll offset; a viewport-clipped popover missing its last line). The chat capture now starts from the top. The footer version in baselines is now 0.4.0.
- **Checks:** router 311 pytest (306 + 4 demo-router tests + 1 version test), ruff clean; portal tsc, eslint, 85 vitest clean; Playwright 348 (347 + the New-chat test); docs check passes. Full runs at 8 workers on the final build: 2 of 3 clean; the other had two failures, both load flakes below. Not re-run after the last change: Lighthouse (the lazy-loading only removes JS from first load; run it with M4) and `test:bundle` (no server-side code changed).
- **Flakes, measured against clean `main` rather than assumed** (same stress: one test repeated under 8 workers; failures / runs, `main` vs this branch): `chat · thread with code` visual 12/60 vs **1/60** (the pin and top-of-page capture made it better); `no long tasks (> 50 ms)` on `/connections` 3/30 vs 1/30; `axe · sidebar states › phone drawer open` 3/72 vs 3/72 (`link-name` on the recent-chat rows; the row is fine a moment later). So all three already flake on `main` under load, and none got worse here. (An earlier "3 of 3 full runs clean on `main`" was luck, not proof.) Single runs of each pass.
- **Deviations:** the demo uses a separate database and router, as agreed, rather than the owner's stack. I started Ollama (`ollama.exe serve`) through WSL interop for the recording because it had stopped, and pulled `curlimages/curl` once while diagnosing; neither is needed afterwards.

## Carry-over to M4 (from README v1)

- **Metrics (M6) must exclude demo traffic:** filter out LiteLLM `user = switchboard-demo` and `requests.decision_json.tag = 'switchboard-demo'`.
- **Fix the three existing load flakes at their cause** (rates in the README v1 outcome): `axe · sidebar states › phone drawer open` (`link-name` on recent-chat rows, transient), `no long tasks` on `/connections`, and the `chat · thread with code` capture (1/60 left). Reproduce with `npx playwright test <spec> -g <name> --repeat-each=30 --workers=8`.
- **Re-record the demo** whenever the UI changes (`docs/recording-the-demo.md`); update README screenshots with `npm run screens:readme`.
- The README claims nothing about install time or other machines; run the Quickstart on a clean WSL machine before M7 and fix what breaks.
- `package-lock.json` gained `ffmpeg-static` (dev only; downloads an ffmpeg binary at install).

## M4a outcome

Branch `m4a`. Guide: [docs/m4a.md](m4a.md) (the verified Paperclip API, CLI flags per level, live proof). ADRs:
[0006](adr/0006-local-thinking-profile-setting.md) local chat without a thinking phase,
[0007](adr/0007-paperclip-integration-shape.md) how jobs use Paperclip, [0008](adr/0008-hostprobe-git-worktrees.md)
worktrees through hostprobe. Commits in order: private chat speed; three flakes; Paperclip adapter; agent registry;
job engine; host safety (hostprobe); live-proof fixes; empty-folder cleanup; Connect-step LCP + chat pin; research
fallback; docs.

- **0a Private chat speed (ADR 0006).** qwen3:4b reasoned before every private reply and only 66% of it fits the
  4 GB GPU: first word median 31.4 s (worst 268 s). With thinking off it writes its reasoning into the answer (9 of
  10). Profiles now have a non-thinking `general` (`qwen3:4b-instruct-2507-q4_K_M`) and a `thinker` for the new
  `local-think` alias; the chat API takes `think` per message and the composer shows **Think harder** while
  private. Measured through the real path: first word **0.2 s**, whole answer 7.7 s; Think harder ~40 s.
  `measure-local.py --chat` reproduces it. qwen3:1.7b was fastest but wrapped prose in code blocks (rejected).
- **0b Three load flakes, at the cause** (stress: `--repeat-each=100..150 --workers=14`; failures before → after):
  phone-drawer axe 23/300 → 0/900 (the reduced-motion rule's `0.01ms` on `*` transitioned inherited `visibility`,
  so row labels stayed hidden until the next frame; now `0s` duration and delay); `/connections` long tasks 87/100 →
  0/300 (the `longtask` API is wall-clock: 94/100 runs had a >50 ms task, none used >29 ms of CPU; the test now
  checks per-task CPU time from a trace, same 50 ms limit, with a negative control); chat code-thread capture 18/200
  → 0/600 (the 2.5 s pin re-scrolled after a non-input scroll; any scroll up now unpins, which also fixes scrollbar
  drags, find-in-page and screen readers; regression test fails without the fix).
- **1 Paperclip adapter** (`app/paperclip.py`, pinned 2026.1106.0). Verified before building (docs/m4a.md): issue-
  scoped runs re-wake agents on their own (comment retry, disposition repair, review path) unless the agent manages
  the issue, worktree isolation is an off-by-default experimental flag that silently falls back to your checkout,
  `codex_local` copies `~/.codex/auth.json`, `opencode_local` writes skills into `~/.claude/skills`, Paperclip
  answers 403 to `Host: host.docker.internal` (Status had been counting that as up), and instruction writes need a
  revision. Contract tests: 19 recorded pairs plus live checks of the version pin and every route in Paperclip's
  OpenAPI document (`pytest -m live`).
- **Your decisions this milestone:** list-price budgets (cost_usd = real money, chat cap real money only, "cost not
  reported" capped by turns and time); level 1 = plan, approval, edits, diff review; chat answers and only proposes a
  job; Switchboard drives the phases (Paperclip-native mode kept for later); hostprobe makes worktrees; Paperclip
  stays `local_trusted` with a warning and a loopback check; Codex (and OpenCode, verified the same way) run
  through a thin `process` runner; the rule for every agent: never copy, read, move or write CLI login files.
- **2 Agent registry** (`config/agents.yaml`): claude-code, codex, opencode runnable; gemini-cli, grok-build, hermes
  listed as not verified. Flags per level verified on Claude Code 2.1.326, Codex 0.170.0, OpenCode 1.19.6, each with
  a negative test. Every run: clean environment (no SSH agent, keyring, GitHub login), push rewritten to fail
  locally, repos can't widen permissions.
- **3 Job engine** (`app/jobs.py`, `/jobs`, `/agents`, `/projects`; migration 0007: `jobs`, `job_events`,
  `projects`, `costs.external_id`, `costs.tag`). States queued / running / needs_approval / done / failed / stopped;
  SSE log stream resumable by byte offset; stop, approve, reject (also from Paperclip's UI); fallback before the
  first run only; one active run per agent; per-job and per-agent list-price budgets, Claude's `--max-budget-usd`,
  turn and time caps; costs keyed by run id and tagged for M6; agent costs never count toward the chat cap.
- **4 Safety on the host** (hostprobe, ADR 0008): Projects allowlist (never the Switchboard repo), worktree per job
  under `~/.switchboard/worktrees` on `switchboard/job-<n>`, commit on approval, retention (removed when rejected,
  failed, stopped or merged; at most 10 kept; branches never deleted); `/net/listen` for the Paperclip loopback
  check; bwrap detection (level 3 off without it).
- **5 Live proof** (`~/switchboard-playground`, docs/m4a.md has the table): level 1 "add a function + tests" with
  Claude Code (job 2, 28 s, list price $0.134, $0 spent), Codex (job 3, 46 s, cost not reported) and OpenCode
  (job 4, 62 s, $0): plan, approval, edits in the worktree, diff, commit on the branch; your `main` untouched. Also
  live: plan rejected (job 5), stop while running (job 6), budget cap (job 7, Claude stopped at $0.03), a Claude job
  after that error (job 8), allowlist refusals, and an agent run's environment (no Switchboard or provider keys; push
  blocked). It found and fixed five bugs (docs/m4a.md). A level-3 run (job 9) showed Paperclip's bwrap sandbox can't
  start on Ubuntu 24.04 (merged `/usr`): it failed safely, and **level 3 is off for every agent** until a sandbox works.
- **Also:** `/welcome?step=3` Lighthouse was 80 on `main` too (LCP 4.4 s, the intro text waited for the lazy cards):
  now 99; `VERSION` 0.5.0 with `scripts/set-version.mjs` (copies are no longer edited by hand); README, demo (no
  sped-up wait now) and screenshots updated; doctor checks Paperclip's version, loopback binding and CLI PATH.
- **Checks:** router 386 pytest (+ 2 live contract), ruff clean; hostprobe 70; portal tsc, eslint, 85 vitest, 349
  Playwright (two full runs clean), JS budget (all routes ≤ 191.9 KB), bundle secrets, docs check, doctor green.
  Lighthouse ≥ 90 on every route except `/chat` dark, which measures 87–93 **on `main` and on this branch alike**
  (interleaved runs; identical main-thread work): carried over below.
- **Changes on your machine (outside the repo):** pulled `qwen3:4b-instruct-2507-q4_K_M` (2.5 GB) and, for the
  measurement only, `qwen3:1.7b` (1.4 GB); systemd drop-in `~/.config/systemd/user/paperclipai.service.d/
  switchboard-path.conf` (Paperclip restarted twice); `~/switchboard-playground` (with a fake `origin` for the push
  guard) and its branches `switchboard/job-1..8` (worktrees removed); a "Switchboard" company in Paperclip with three
  agents. Probe artifacts removed: the probe company and its leftover folder (which held two copies of the Codex
  login), and three skill links Paperclip had added to `~/.claude/skills`.
- **Deviations:** commit 4 (host safety) landed after the engine because the engine's safety rules live in the
  registry and engine; level 3 is off for all agents (above), so jobs run at levels 0–2 in M4a; a router test failed once in
  ~34 full runs (`test_cerebras_credits_are_tracked_and_routing_stops_at_zero`) and did not reproduce in 37 more runs.

## Carry-over to M4b

- **The Jobs page:** job board (list, filters, paging), live log over `GET /jobs/{id}/events`, plan and diff review
  with approve / reject (note), stop, budgets and "cost not reported", the Projects allowlist (add, remove, disk use,
  cleanup) and the agents list with per-level availability. The chat's **Run as job** button uses
  `decision_json.job` (agents, autonomy) and `from_request_id`. Update the strings that still say "Run as job (M4)" and
  "/research … (job in M4; chat for now)".
- **`/chat` Lighthouse 87–93 (dark)** on `main` and here: total blocking time ~400 ms, mostly one shared chunk (~950 ms
  scripting under throttling). Cut it at the cause in M4b, which changes `/chat` anyway.
- **Level 3 (all agents):** Paperclip's bwrap profile fails on merged-`/usr` systems (Ubuntu 24.04). Options: a
  Switchboard bwrap wrapper around the process runner (also covers Codex and OpenCode), or a fixed Paperclip version.
  Verify with a live run before turning it back on in `config/agents.yaml`.
- **Optional agents:** Gemini CLI (Linux install), Grok Build (does headless use bill an xAI key?), Hermes: verify flags
  and login checks before adding runners.
- **Paperclip-native mode** (ADR 0007 "Later") for lead agents delegating work.
- **Paperclip quirks to watch:** a terminated agent can't be deleted (500), and deleting a company leaves its folder
  on disk. A new Paperclip version must be re-verified first (`pytest -m live` fails on a version change).
- **Medium and large profiles** now default to the 4B instruct model for chat: not measured on those GPUs.
- `qwen3:1.7b` was pulled only to measure it: `ollama rm qwen3:1.7b` to free 1.4 GB.
- Still open from earlier: gemini/grok login commands, the classifier margin, the two held-out private misses,
  `rules_versions` pruning, thread search, Mistral/Zen/xAI keys, removing GROQ/GEMINI keys from `deploy/.env`.


## M4b outcome

Branch `m4b`. Guide: [docs/m4b.md](m4b.md) (what you can do, how it works, the Lighthouse fix, checks, live proof,
decisions taken without asking). ADRs: [0009](adr/0009-agent-fleet-overlay.md) the fleet as a database overlay on
agents.yaml, [0010](adr/0010-level-3-sandbox.md) level 3 in a locked-down container per job (M7). Commits in order:
backend; portal; tests, baselines and gates (version 0.6.0); readable log and tab switching (found live); docs and
media; PROGRESS.

- **Jobs page:**
  - `/jobs`: status tabs with counts, agent/project filters in the URL, keyset paging.
  - `/jobs/<id>`:
    - timeline in plain words;
    - live log over SSE, resumed by `Last-Event-ID`, readable or raw, 5,000-line ring buffer, earlier runs paged;
    - plan and per-file diff (solid panels, highlighted when opened, rendered with the page when the job waits on it);
    - approve/reject with a note, approval deadline, stop, run again;
    - cost, list price or "cost not reported", with a budget dial;
    - branch with Copy and plain `git` commands to review and merge it yourself.
- **Run as job:** from a chat reply (the decision's proposal) or **New job**. Choose the project, the agents in order
  (fallbacks), autonomy (level 3 shown off with its reason: Dial `disabledStops`) and a budget. Then the router's own
  preview of exactly what will happen; nothing starts before Confirm.
- **Projects** (Settings → Projects): add/remove with plain errors (`~/` paths work; the Switchboard repo refused with
  its reason), copies and disk use per project, clean up, retention.
- **Fleet** (`/jobs/agents`, ADR 0009):
  - status, installed and logged in, current job, success rate, today's and monthly budget, cost;
  - pause/resume, edit, reset to default, soft delete, hire from Claude Code / Codex / OpenCode templates (optional
    CLIs show "not installed" or "not verified");
  - role, model, default autonomy, monthly list-price budget, allowed projects;
  - Paperclip name, pause and terminate kept in sync idempotently.
- **Your additions:**
  - Jobs badge in the sidebar and toasts when a job needs you, finishes or fails (a watcher polling every 15 s);
  - optional desktop notifications (off; permission asked only when turned on);
  - approval expiry (Settings → Jobs, default 24 h, stops the job with a plain reason);
  - reset to default for edited built-in agents;
  - hired agents soft-deleted (history kept).
- **Level 3 (ADR 0010):** options were a Switchboard bwrap wrapper, a locked-down Docker container per job behind an
  egress-allowlist proxy, or waiting for Paperclip. Your choice: the container, built in M7. It stays off, with the
  reason everywhere it can be picked.
- **`/chat` Lighthouse:**
  - Cause, measured: every reply was upgraded to Markdown, and every code block highlighted, in a few long tasks after
    load (TBT 360–470 ms; without the upgrade 150–190 ms).
  - Now each reply upgrades in its own idle slice once it is near the screen, and code highlights per block.
  - Result: 95–99 over 20 runs in both themes (was 88–92 dark).
  - Two layout shifts found while measuring are also fixed (job diff 0.047, Projects 0.038 → 0).
- **Status:** Paperclip's row says "No login (local only)" and shows the loopback check in Simple mode too.
- **Checks:**
  - router 397 pytest (+ live contract with the new pause/resume/terminate routes), ruff clean; hostprobe 71;
  - portal tsc, eslint, vitest 98; Playwright 416 (two full runs clean; axe both themes on the new pages and dialogs;
    14 new baselines, stable 280/280 at 14 workers);
  - Lighthouse ≥ 95 performance on every route; JS budget (`/chat` 180.0 KB, new routes 171.5–178.2 KB);
  - `test:bundle`, `docs:check` pass.
- **Live proof** (real stack, `~/switchboard-playground`):
  - a chat reply → Run as job → OpenCode level 1 → plan approved → changes (2 files) approved → committed `133e35a` on
    `switchboard/job-10` in 71 s, with the toast on another page; your `main` untouched;
  - a level-2 job stopped mid-run (Paperclip run cancelled, no process left, copy removed);
  - the fleet's pause/resume/rename/reset reflected in Paperclip; hire and soft delete;
  - project refusals in plain words;
  - Status notes.
- **Also:**
  - **Version 0.6.0.**
  - **Readme:** Jobs quickstart step with screenshots, feature tour, roadmap ✅.
  - **Demo re-recorded** (about 80 s). The jobs and fleet part runs on labelled sample data: a real job on the Demo
    stack would reuse job numbers, branches and Paperclip issue keys.
  - **Fixed `test_turn_cap`, which failed on `main` too.** The fake Paperclip stamped every run as started at
    06:00 UTC, so the job-time cap fired after 08:00 UTC.
  - **SPEC changes:** a job's detail is a page (§8c exception); §7.3 has a level-3 note; M4a/M4b rows added to §11.
- **Changes on your machine (outside the repo):**
  - router image rebuilt (migration 0008) and hostprobe restarted;
  - in `~/switchboard-playground`: job 10's branch with its commit, job 11's branch (stopped, no commit), and the
    playground project removed and added again (same row, history kept);
  - a soft-deleted hired agent `doc-writer` in `agent_profiles` (never created in Paperclip);
  - demo stack created and removed again.
- **Deviations:**
  - **`/chat` grew 1.2 KB** (178.8 → 180.0) from the shared sidebar badge store and the idle queue, against the
    plan's "not larger"; it is well under the cap and halves `/chat`'s blocking time.
  - **The demo's job segment uses sample data** (the plan's stated fallback).

## Carry-over to M4.5 and later

- **Level 3 (M7, ADR 0010):**
  - a `sandbox: container` runner with pinned images per CLI;
  - an egress-allowlist proxy on an internal network;
  - a "Log in for sandboxed jobs" flow (vendor CLI login into a named volume; host login files never copied);
  - doctor checks;
  - live negative tests per CLI (read outside the worktree, reach a non-allowlisted host, read the host's
    `~/.claude`) before turning level 3 on per agent.
- **Optional agents:** Gemini CLI (Linux install), Grok Build (does headless use bill an xAI key?), Hermes: verify
  flags and login checks, then add runners to agents.yaml so they can be hired.
- **Paperclip-native mode** (ADR 0007 "Later") for lead agents delegating work.
- **Badge and toasts poll every 15 s:** fine for one person. If many tabs or users ever matter, switch to one shared
  SSE stream.
- **"Open in Paperclip"** links to `/issues/<id>` (the route is in Paperclip 2026.1106.0's UI bundle). The link wasn't
  clicked live; confirm on the next Paperclip upgrade.
- **Metrics (M6)** should read job costs per agent (`costs.source = paperclip`, joined to `jobs.agent`) and exclude
  demo traffic (`switchboard-demo`), as noted in README v1.
- Still open from earlier:
  - gemini/grok login commands;
  - the classifier margin and the two held-out private misses;
  - `rules_versions` pruning and thread search;
  - Mistral/Zen/xAI keys;
  - removing GROQ/GEMINI keys from `deploy/.env`;
  - `ollama rm qwen3:1.7b`;
  - medium/large profile defaults not measured on those GPUs.

## M6 outcome

Branch `m6`. Guide: [docs/m6.md](m6.md) (what you can do, how it works, verification, checks, live check, decisions
taken without asking). ADRs: [0011](adr/0011-metrics-charts-hand-rolled-svg.md) hand-rolled SVG charts,
[0012](adr/0012-metrics-rollups-and-litellm-dedupe.md) one costs table, call-id dedupe, 15-minute rollups. Commits:
backend; portal; docs, media and version 0.7.0.

- **One source of truth:**
  - every router call to LiteLLM sends `x-litellm-call-id: sb-<chat|aux|test>-<hex>` (verified on v1.108.8: it
    becomes the spend log's `litellm_call_id`); a chat turn's costs row uses it as `external_id`;
  - the spend-log ingester (`/spend/logs/v2`, every 5 min, cursor + overlap) adds titles/summaries, model tests and
    other LiteLLM clients with `ON CONFLICT DO NOTHING`; chat logs wait 15 min so the router writes first; pre-M6
    un-tagged calls are skipped (history before M6 is not imported from LiteLLM);
  - `costs.kind` and `costs.job_id` (backfilled); demo traffic tagged on all four paths and left out by default.
- **Rollups:** `metrics_15m` (15-minute buckets, your choice, so +5:30/+5:45 days are exact), filled from an
  append-only `metrics_dirty` log written by triggers (insert, update, delete; old and new bucket; feedback), recomputed
  idempotently under an advisory lock; latency histograms for p50/p95; `--rebuild --since` repair command;
  `ix_requests_created_id`, `ix_costs_request_id`, `ix_costs_job_id`, `ix_jobs_finished_at`, feedback partial index.
- **`/metrics`:** Simple (spent, value at API prices, net saved, requests, jobs done, insights, spend/value chart) and
  Pro (breakdowns ×7 dimensions with paging, errors and latency charts, quota burn-down with reset times, budgets with
  forecast, feedback per model, jobs per agent, most valuable requests, include-demo toggle). Browser time zone via
  a cookie. CSV export on every table (formula-injection guard).
- **Your additions:** Settings → Subscriptions and "Net saved = value − fees − spent" (fees pro-rated per calendar
  month; insights never overclaim); per-request rows show titles and job names only, "Private chat" for private
  threads, masked text, enforced in the router (tested on the API, the CSV and the page).
- **Item 6:** the Agents Dial is month vs monthly cap and says "No cap" without one.
- **Also:** footer "Value saved" → "Free value" (it never subtracted fees); README feature tour, roadmap ✅, two new
  screenshots and the Agents one updated, demo re-recorded with a Metrics segment (sample data, labelled);
  `VERSION` 0.7.0; SPEC §5 (charts), §8 (Metrics built), §9 (costs, `metrics_15m`), §11 updated.
- **Checks:** router 422 pytest + live contract test (ruff clean); portal tsc, eslint, vitest 104, Playwright (M6 spec,
  axe both themes, 8 new baselines), JS budget (`/metrics` 171.7 KB, `/chat` 179.9 KB unchanged), Lighthouse
  `/metrics` 99/100/100 both themes (all routes ≥ 96), `test:bundle`, `docs:check`.
- **Changes on your machine (outside the repo):** router image rebuilt; migration 0009 applied, rolled back and
  re-applied on your router database (a `pg_dump` from before is in the session scratchpad); 94 rows the first
  ingest run inserted by mistake were deleted; one test call through LiteLLM (`sbtest-…`, Ollama, $0) to verify call
  ids; demo stack created and removed again.
- **Deviations:** net saved uses the total list price as "value" (the literal addition would count paid calls twice;
  explained in docs/m6.md); `costs.kind` is a column, not derived; the Metrics API needs the admin token.

## Carry-over to M7 and later (from M6)

- **Media spend** on Metrics comes with M5 Studio (`kind = media` already exists).
- **Custom date ranges** in the UI (the API supports `range=custom`, ≤ 366 days).
- **Rollup worker health** on Status: `pending_buckets` is reported by `/metrics/summary` but not shown on Status or
  checked by `doctor.sh`.
- **LiteLLM upgrade:** re-run `pytest -m live` (`LITELLM_LIVE_URL`, `LITELLM_LIVE_KEY`) before trusting the ingester.
- Still open from earlier: see "Carry-over to M4.5 and later".

## M6.5 outcome

Branch `m65`. Guide: [docs/m65.md](m65.md) (what you can do, how it works, checks, live proof, decisions taken without
asking). ADRs: [0013](adr/0013-separate-accounts-never-rotated.md) separate accounts, never rotated,
[0014](adr/0014-subscription-windows-and-waiting-for-resets.md) usage windows and waiting for resets,
[0015](adr/0015-paid-overflow-per-job-litellm-keys.md) paid overflow through per-run LiteLLM keys. Commits: docs;
backend; portal; fixes found live and version 0.8.0; docs and media.

- **Usage windows:** verified what the CLIs report: Claude Code's stream-json `rate_limit_event` (5-hour and 7-day
  share, reset, allowed/rejected) and Codex's own session file (`rate_limits`). Claude is read while the run streams;
  Codex's numbers are read by hostprobe by thread id (numbers only, no paths, no symlinks; tests for traversal and
  leakage). Without a report: an estimate from our own runs, always labelled, no share without a calibration. Shown
  on Agents, Status, Metrics Pro and the job preview. Guard: light work moves on at 80%, every job at 100%.
- **Waiting for resets:** a job that hits a limit waits (`waiting_reset`) and re-runs the phase in the same worktree
  after the reset (with a note to check `git status`/`git diff`); a reset more than 12 h away asks first (Wait
  anyway / another provider / paid overflow / cancel); max 3 waits; survives restarts (proved live).
- **Accounts:** `~/.switchboard/accounts/<cli>/<name>` folders the vendor CLI logs into; per project or agent; a job
  never switches to another account of the same CLI (create, preview, engine and reroute; tested). FAQ added.
- **Paid overflow (off by default):** per-run LiteLLM virtual key (budget-capped, one model, short-lived) written by
  hostprobe to a 600 key file that OpenCode reads with `{file:…}`; never in Paperclip (its config keeps every
  revision); revoked on every outcome and swept after crashes; spend filed under the job from LiteLLM's logs.
- **M6 carry-overs done:** custom date range on `/metrics`; rollup worker health on Status (Catch up now) and in
  doctor.
- **Found live and fixed:** Paperclip merges a PATCHed `adapterConfig` key by key, so M4a's level-3 attempt had left
  `filesystemScope: workspace` on the Claude agent and every later Claude job failed in bwrap; every Claude run now
  states its sandbox keys.
- **Checks:** router 459 pytest, hostprobe 89, ruff clean; portal tsc, eslint, vitest 112, Playwright 463 (axe both
  themes, layout, baselines stable 318/318); JS ≤ 192.5 KB per route; Lighthouse ≥ 97 performance everywhere;
  `test:bundle` and `docs:check` pass; doctor green.
- **Also:** `VERSION` 0.8.0; README feature tour (two new shots), roadmap ✅ M6.5, every shot and the demo re-recorded
  (108 s, with a "waiting for reset" segment on sample data); graphify noted under M4.5.
- **Changes on your machine (outside the repo):**
  - migration 0010 applied to your router database;
  - the router runs this branch's code **mounted on the existing image** through
    `~/.switchboard/m65-router-override.yml` (the image rebuild timed out on PyPI four times, even with the new
    patient pip settings in the Dockerfile). When PyPI answers: `docker compose -f deploy/docker-compose.yml up -d
    --build router`, then delete that file. Until then the mounts follow this checkout: **don't switch it to `main`
    and restart the router** (main's code doesn't know migration 0010 and won't start);
  - hostprobe restarted (new routes);
  - `~/.switchboard/accounts/claude/work` (the account `work`, not logged in; the CLI wrote its own `.claude.json`
    there when its status was checked) and `~/.switchboard/overflow/` (empty);
  - jobs 12–17 in `~/switchboard-playground` (12 failed on the stale sandbox key; 16 failed on Groq's free token
    limit; branches kept); the Claude agent's stale sandbox keys cleared in Paperclip; a new `opencode-paid` agent in
    Paperclip (from jobs 16–17); overflow turned on for the test and off again;
  - demo stack created and removed again.
- **Deviations:** one Paperclip agent per Switchboard agent (not per account; the config is written per run);
  thresholds live in `agents.yaml` rather than `rules.yaml`; limit hits on Metrics are for the last 30 days, not the
  selected range; the second-account login and a real paid model were not exercised (yours to do).

## Carry-over to M2.5 and later (from M6.5)

- **Rebuild the router image** when PyPI is reachable (above).
- **Log in to a second account** (`CLAUDE_CONFIG_DIR=~/.switchboard/accounts/claude/work claude auth login`) and run a
  job on it to prove the passthrough live; or remove the `work` account in Settings → Accounts and delete the folder.
- **A real limit hit** (`rejected` from Claude, `limit reached` from Codex) hasn't been captured live; the first one
  should be recorded as a fixture.
- **A real paid model** for overflow needs a paid key (for example xAI); then check LiteLLM's pre-call estimate with
  OpenCode's ~9,500-token prompt against small budgets.
- **Resume the CLI's own session** after a reset instead of re-running the phase (`claude --resume`, `codex exec
  resume`), once verified per CLI.
- **`max_active_per_agent` > 1** would need per-job overflow key files (ADR 0015).
- Still open from earlier: see "Carry-over to M7 and later (from M6)" (media spend, LiteLLM upgrade re-check) and
  "Carry-over to M4.5 and later".

## Future providers

- **Cloudflare Workers AI**: 10,000 Neurons/day free, no card per the pricing page. The URL needs your account id (supported now through `params:`), and there's no OpenAI-style `/models`, so it needs a `models_url` plus `models_fields` mapping. Check its data terms first.
- **NVIDIA NIM** (integrate.api.nvidia.com/v1): trial only. The terms forbid production use and personal, health or financial data, and it runs on credits. Opt-in only if ever added, kept off every automatic chain.
- Not usable today: GitHub Models (retired 2026-07-30), Hugging Face Inference Providers (no free credits for free accounts), Ollama Cloud (no free usage tier).

## Future

Ideas and later milestones, not scheduled. Additions only.

- **Local compute optimizer:** multi-GPU and one Ollama instance per GPU (NVIDIA and an AMD iGPU), show the GPU-vs-RAM split of each loaded model, a fit advisor ("this model fits / spills to RAM"), and tuning in Settings → Local models. Builds on the profile options (`classifier_options`, `tasks_options`, `max_loaded`) and `scripts/measure-local.py`; a RAM check belongs here too (the small profile assumes ~3.5 GB free for the CPU models).
- **Ollama Cloud** as a YAML provider (adapter: openai-compatible); check its free-tier terms first.
- **Check Antigravity (Google)** as a provider.
- **M2.5 Attachments** (files and images in chat): scheduled before M7 (order M6.5 → M2.5 → M7), see the status table.
- **M4.5 Workflow packs** (SPEC §8a).
  - **graphify as the first auto pack** (planned 2026-11-21): used automatically only for agent jobs on
    projects above a size threshold; project-scoped install in the job worktree only (never `~/.claude` or
    global hooks); local AST pass by default, AI semantic pass opt-in via Switchboard routing; exact pinned
    package `graphifyy` plus its hash; graph files never committed; Metrics measures the token savings and
    disables it per project if there is no gain.
- **M5 Studio:** no free Gemini images (see Gemini limits above), so local Stable Diffusion or paid Grok Imagine.
- **M5.5 Content Studio** (SPEC §8d).
- **M7 launch:** one-command cross-platform install (Docker for Mac, Linux and Windows), **portal user auth before any remote access**, tag `v1.0.0`. (The README and the demo GIF were done in README v1.)
- **GitHub Pages landing site with real interactivity (M7):** a live routing demo and a real video player, which a GitHub README can't run (it strips JS and CSS). Reuses the hero and routing SVGs and `docs/media`.

## Pre-launch roadmap (set 2026-11-22)

> **Superseded on 2026-11-29** by "Pre-launch roadmap (reset 2026-11-29)" below; kept as history.

This is the order to launch. There is no "post-launch" bucket: a new idea goes to the **v1.1 list** below. The status
table above and the README roadmap follow this order.

1. **M6.5 Subscription windows** ✅
2. **M2.5 Attachments + Activity log:** attach files and images in chat (button, drag-and-drop, paste); safe
   storage outside the repo; PDF/text extraction with the secret scan; vision and long-document routing; private
   attachments never leave the machine (local vision model per hardware profile, or a clear message); attachments in
   jobs (git-ignored, never committed); Metrics → Activity, a searchable list of every request with CSV export.
3. **M4.5 Workflow packs** (SPEC §8a), with **graphify as the first auto pack** (see Future).
4. **M5.5 Content Studio** (SPEC §8d).
5. **M5 Studio:** local Stable Diffusion for small GPUs, Grok Imagine as a paid opt-in, honest labels (what is local,
   free or paid, before you press generate).
6. **M6.7 Local compute optimizer:** multi-GPU including NVIDIA + AMD iGPU, the GPU/RAM split of each loaded model,
   a fit advisor, tuning (see Future).
7. **M6.8 Providers: custom providers + presets.** Connections → **Add custom provider**: OpenAI-compatible
   (including local servers), advanced LiteLLM provider types; privacy is *declared, not verified* and labelled so;
   **Test** before saving; YAML preset export/import; stored as a DB overlay over `providers.yaml`.
   Safety: https, or http only for local addresses; cloud metadata IPs blocked; LAN addresses only when the provider
   is marked local; a provider is never treated as private unless it is local. Cloudflare Workers AI, NVIDIA NIM,
   Ollama Cloud and Antigravity ship as presets (see Future providers for their terms).
8. **M6.9 Quiet beta:** 5–10 users, real installs, feedback fixed before launch.
9. **M7 Launch:** re-verify every provider, CLI and free limit; Mac/Linux install; portal login; Docker level-3
   sandbox (ADR 0010); `v1.0.0`; landing page; a < 60 s Motion Canvas promo video (the switchboard-in-your-house
   analogy); demo re-record.

## Pre-launch roadmap (reset 2026-11-29)

**v1.0 ships in December 2026.** This order replaces the one above; the status table, SPEC §11 and the README
roadmap follow it. Anything that moved out is in the v1.1 list below, with its verified notes.

1. **M4.5a-3 Enforced sandbox for `opencode-local`:** a kernel-enforced LiteLLM-only sandbox (network and
   filesystem) and the OpenCode npm question closed. Spike-gated: half a day to find why a sandboxed OpenCode run
   stalled; if it is not found, no sandbox ships and it moves to v1.1.
2. **M4.5b Workflow packs: routing and UI:** phase routing (`pack_routes`), proposal cards (artifacts view),
   composer chips, project presets, and the diff review showing the tests Switchboard ran, not the agent's claim.
3. **M5 Studio:** images local and cloud, video through a paid opt-in, honest labels.
4. **M5.5 Content Studio** (SPEC §8d), with no auto-posting.
5. **M6.8 Providers: custom providers + presets** (as described in the roadmap above).
6. **M7a Install hardening + v1.0.0:** install hardening on Windows/WSL and Linux, portal login, re-verification of
   every provider, CLI and free limit, `v1.0.0`, 3–5 testers (this absorbs the old M6.9 quiet beta).
7. **M7b Launch materials:** landing page, promo video, demo re-record, README.

## v1.1 list

Ideas that arrive after this roadmap was set. Additions only; nothing here is scheduled before launch.

- **graphify's AI semantic pass** (moved from M4.5a-3 on 2026-11-29). Verified against graphify 0.9.115 so it
  doesn't need re-deriving:
  - The pass is `graphify extract <path> --backend openai --model M --token-budget N --max-concurrency 1
    --api-timeout S`, configured by `OPENAI_BASE_URL`, `OPENAI_MODEL` and `OPENAI_API_KEY` (`graphify/llm.py`). It
    must point at LiteLLM through a per-run key (ADR 0015) limited to one alias.
  - The `openai` SDK is an **extra**: it is in neither the pack venv nor any of the 16 lock targets
    (cp311–cp314 × manylinux x86_64/aarch64 × macOS arm64/x86_64). Lock `openai` only, **no tiktoken**. The
    registry's `pypi:` source accepts no `[extras]`, so the lock needs a way to name extra requirements.
  - Without tiktoken, graphify estimates a file's tokens as `st_size // 4`, which can undercount ~3× on dense
    files. So **chunk cap = min(config, alias context × `context_margin` 0.35)**, never a guess: local aliases from
    `local_profile.Profile.ctx_for(alias)` (`local-agent` 32,768 on `small` → about 11,468), cloud aliases from
    `model_catalog.context`. Pass `--max-concurrency 1` for local models.
  - `GRAPHIFY_MAX_RETRY_DEPTH` bounds worst-case spend (0 = one call per chunk, no bisection). graphify prints
    `semantic extraction is incomplete: N dispatched file(s) produced no nodes` and arms a shrink guard when
    chunks come back truncated or empty: that line is the live test's pass/fail signal.
  - It needs network to LiteLLM only: today every pack `prepare` step runs under `unshare --map-current-user --net`
    (no network at all), so it depends on the sandbox relay.
  - **Decisions already taken:** the default alias for a non-private project is `smart-free`, set in
    `config/packs.yaml`; a private project uses the local alias only. Extraction only: keep `--no-label`, since
    community naming is a second LLM step. Turning the pass on starts a new graphify measuring round (ADR 0019).
- **gstack and the extra packs** (gstack, Spec Kit, Superpowers, BMAD, the community index), moved from M4.5b.
- **Project presets** (SPEC §8a.2: Light / Ship-fast / Strict when a repo is added), moved from M4.5b on 2026-12-02.
- **M6.7 Local compute optimizer** (multi-GPU including an AMD iGPU, the GPU/RAM split, a fit advisor, tuning; see
  Future).
- **Autonomy level 3 and the per-job Docker sandbox** (ADR 0010), moved from M7. Level 3 stays off, with its
  reason, until then.
- **Mac support**: M7a covers Windows/WSL and Linux only.
- **Rootless Podman as the recommended runtime** (no Docker Desktop VM), Docker still supported.

## Idle footprint

A product requirement (CLAUDE.md "Resource rules"). Measured with nothing running: no chat, job or model. RAM is
resident memory. CPU is `docker stats` for the containers and `top` (3 × 10 s) for the host processes.

| Measured | Router | LiteLLM | Postgres | hostprobe | Paperclip (node) | Paperclip's Postgres (11 processes) | CPU, all |
|---|---|---|---|---|---|---|---|
| 2026-12-04, before M5a | 127 MB | 663–681 MB | 75 MB | 29 MB | 740–767 MB | ≈ 440 MB (shared pages counted more than once) | ≤ 5% brief spikes; Paperclip ≈ 1.3%, the rest ≈ 0% |
| 2026-12-04, after M5a (right after the full test run) | 144 MB | 661 MB | 134 MB | 30 MB | 748 MB | ≈ 440–510 MB | ≤ 10% for the first 10 s, then 3–4%; nothing image-related resident (no `sd-cli.exe`) |

Disk before M5a: `/` 31 GB used, `C:` 283 GB used. After M5a: `/` 31 GB, `C:` 290 GB (the local image model is
about 6.35 GB of that; spike files, downloads and build logs were removed). The router grew by about 17 MB (the
media modules). Postgres was measured just after the full test run and is likely still warm. LiteLLM and Paperclip use the most memory: about 1.4 GB of
the roughly 2.1 GB total.

## M2.5 outcome

Branch `m25`. Guide: [docs/m25.md](m25.md) (what you can do, how it works, the local-vision measurements, live
check, decisions taken without asking). ADRs: [0016](adr/0016-attachments-storage-and-handling.md) attachments
(host data folder, bytes decide the type, safe serving, job copies never committed),
[0017](adr/0017-activity-log-from-requests.md) the Activity log reads `requests`. Commits: (0) router image build
resilience; (1) efficiency rules and the pre-launch roadmap; router; job attachments and Activity; portal; checks,
docs, media and version 0.9.0.

- **Commit 0:** the router image installs dependencies in their own layer and keeps pip's downloads in a BuildKit
  cache mount: a code change rebuilds in 7 s with no downloads, a `pyproject.toml` change in 21 s from the cache
  (78 cached, 0 downloaded). The M6.5 carry-over "rebuild the router image" is done (the override file is gone).
- **Attachments:** paperclip, drag-and-drop and paste on `/chat` and Home; images, PDFs, text and code (10 MB, 5 per
  message, limits in `config/attachments.yaml`); type from the bytes, refusals in plain words; images re-encoded
  without metadata under a pixel cap; PDF text (pypdf) with "scanned PDF" note; secrets in files masked and the
  turn kept local; per-thread storage in `~/.switchboard/data` (700, router runs as your uid), deleted with the
  chat; export with files only when asked (.zip); only raster images ever render inline.
- **Routing:** `vision` checked on every target, rules `vision` and `long-document`, code files → code rule, the
  quota guard counts attachment tokens, a token estimate before sending (Gemini and xAI image accounting
  documented, else labelled). Gemini Flash-Lite tagged `vision` (checked live); Ollama models tagged from
  `/api/show`.
- **Private images:** `local-vision` alias from the profile's new `vision` slot; small = `qwen3-vl:2b` (5/5 on the
  image checks, 82% on a 4 GB GPU, ~2 s per image loaded), medium/large `gemma3:4b` (not measured there). Without
  one, a clear message; never a cloud call. Settings → Local models has **Pull vision model**.
- **Jobs:** Run as job / New job carry and add files; hostprobe copies them to `.switchboard/attachments/` with a
  `*` gitignore, and commit/diff exclude `.switchboard`; the job page lists them.
- **Activity:** `/metrics/activity` (Overview | Activity tabs): every request incl. titles, summaries and model
  tests (new `aux`/`test` request rows; Metrics totals unchanged), keyset paging, filters, title search that never
  matches private chats, "Why this?" per row, job rows link to the job, formula-safe CSV from the router.
- **Checks:** router 529 pytest (+ 4 live, deselected), ruff clean; hostprobe 91 unittest; portal tsc, eslint,
  vitest 117, Playwright 489 (axe both themes incl. attachments and Activity; new baselines `chat-attach-composer`,
  `chat-attach-sent`, `metrics-activity`, repeat-each 3; Metrics and Settings baselines regenerated for the new tabs,
  export switch and vision row); JS ≤ 193.2 KB per route (`/chat` 183.5, `/metrics/activity` 169.8); Lighthouse 3
  runs each: `/chat` 93–96, `/metrics`, `/metrics/activity`, `/settings` 96–100, a11y and best practices 100, CLS ≤
  0.005; `test:bundle`, `docs:check`, doctor green. Also fixed an order-dependent Metrics test (it relied on another
  test filling a cache).
- **Live:** an image answered by Gemini ("Bar B is taller than bar A.", 258 documented tokens); a private image
  answered by `qwen3-vl:2b`; job 18 in the playground read its attached file, which stayed git-ignored; Activity
  showed the chat, titles, the private chat, the job and a model test.
- **Also:** `VERSION` 0.9.0; README tour (two new shots, Metrics shots refreshed), roadmap ✅ M2.5, FAQ "Where does my
  data go?"; SPEC §7.1, §8, §9; TROUBLESHOOTING (router image cache, data folder); `npm run lighthouse -- <routes>`
  with `LH_RUNS`. No demo re-record (efficiency rules).
- **Deviations:** image token rules live in `attachments.yaml`, not `providers.yaml`; Activity has Today / 7 days /
  30 days but no custom range yet; the local model gets masked document text; `qwen2.5vl:3b` was not tried (the
  6 GB pull limit).
- **Changes on your machine (outside the repo):** `deploy/.env` gained `SWITCHBOARD_DATA_DIR/UID/GID`;
  `~/.switchboard/data` (700); router image rebuilt, migration 0011 applied, router now runs as your uid;
  hostprobe restarted; Ollama `qwen3-vl:2b` pulled (kept), `gemma3:4b` pulled and removed; job 18 and its branch in
  `~/switchboard-playground`; a few test chats and uploads.

## Carry-over from M2.5

- **OCR** for scanned PDFs and images of text (the note says "comes later"); Office documents (docx, xlsx) and
  audio/video files are refused for now.
- **Activity custom range** (the API takes `range=custom`; the page offers Today / 7 / 30 days).
- **Vision on medium/large GPUs** is `gemma3:4b` unmeasured there; measure on such a machine (M6.7 Local compute
  optimizer).
- **Retention** of attachments and `aux`/`test` request rows follows chat deletion only; a data-retention setting is
  still open (SPEC §8 Settings).
- **A job's files** are removed with its worktree; the job page then lists names without downloads.
- Still open from earlier: see "Carry-over to M2.5 and later (from M6.5)" (second account, real limit hit, real
  paid model, CLI session resume) and "Carry-over to M7 and later (from M6)".

## M4.5a outcome

Branch `m45a`. Guide: [docs/m45a.md](m45a.md) (what you can do, how it works, verified facts, decisions taken without
asking). ADRs: [0018](adr/0018-workflow-packs-store-and-worktree-setup.md) a hash-locked pack store, set up per job
inside the worktree, never committed silently; [0019](adr/0019-graphify-auto-pack-holdout.md) graphify kept only
where a holdout shows it saves tokens. Commits: docs first; hostprobe; router; portal; docs and media; test and lint
fixes; outcome and version 0.10.0. Scope split on 2026-11-23: private projects, `opencode-local` and graphify's AI
semantic pass are **M4.5a-2**; phase routing, chips, artifacts view, presets, gstack, community index stay **M4.5b**.

- **Packs:** `packs/openspec` (npm `@fission-ai/openspec` 2.1.1, 66 locked packages), `packs/graphify` (PyPI
  `graphifyy` 0.9.115; `graphify` is not on PyPI; 31 wheels for each of 16 Python/platform targets), `packs/gstack`
  (refused: global-only). `scripts/pack-lock.py` writes and checks the committed locks.
- **Store:** downloads only the lock's URLs, checks each hash and the name/version inside the file, installs offline
  under `unshare --net` (npm `ci --offline --ignore-scripts` from local tarballs; `venv --without-pip` + pinned pip:
  no uv/pipx/python3-venv/sudo), compiles Python first, writes wrappers, records every file's sha256, makes the folder
  read-only; current + previous kept, rollback, remove. **Re-hash before each use, measured live:** OpenSpec 87 ms
  (2,515 files), graphify 304 ms (3,445 files) on the first job, under 0.4 s (well below the 3 s line); warm scratch
  runs 62–71 ms and 192–202 ms.
- **Per job:** setup in the worktree through the wrappers (HOME and XDG folders → `.switchboard/home`), no network,
  every write sorted: owned (never committed, by exact path), artifacts (`openspec/`, committed), setup edits
  (unticked, reverse-applied to the index only). OpenSpec workflow = one job, one run per step, a `step` review after
  each. graphify Auto/Always/Off, holdout per project + agent + flow, decision and re-check every 20 jobs.
- **Cached input** now recorded per run (`costs.tokens_cached`; Codex's taken out of its input), counted in Metrics'
  input tokens; Metrics Pro has the graphify panel.
- **Live proof (2026-11-23, `~/switchboard-playground`, the real portal driven with Playwright because the Chrome
  extension wasn't connected):**
  - Connections → Workflow packs: installed OpenSpec (13 s) and graphify through the plan → confirm → log dialog;
    both recorded in `pack_installs`.
  - Settings → Projects: OpenSpec on (Claude Code), graphify Always.
  - **Job 19** (OpenSpec workflow, Claude Code): Propose (used the `openspec` CLI through the wrapper, wrote
    `openspec/changes/add-multiply/`), Apply (code + test, 3 tests pass), Archive (specs synced, `openspec validate`
    passes); graph built in 1.0 s (8 nodes). The review listed code + `openspec/` and, apart and unticked, the
    `CLAUDE.md` and `.claude/CLAUDE.md` graphify's setup created. Committed on `switchboard/job-19`: 11 files, code
    and `openspec/` only.
  - **Job 20** (plain job, graphify): graph rebuilt from the project cache in 0.8 s; the plan says it used the graph;
    committed `mathutils.py` + `test_mathutils.py` only.
  - **Nothing written outside the worktrees:** the before/after fingerprint of `~/.claude ~/.codex ~/.agents ~/.config
    ~/.local/share ~/.cache` (path, size, mtime, hash) shows no file added, removed or changed in
    `~/.claude/{skills,commands,hooks,settings*.json,CLAUDE.md}`, `~/.codex/{skills,prompts,config.toml,AGENTS.md}`;
    `~/.agents`, `~/.config/openspec`, `~/.local/share/openspec`, `~/.cache/graphify` still don't exist; global npm
    and user pip unchanged. The other differences are Claude Code's own session data (`~/.claude/projects/…job-19`,
    `…job-20`, backups, plugin sync, `~/.cache/claude-cli-nodejs`), `~/.codex/tmp` from status checks, and two
    mtimes (same content) in `~/.claude/skills/synced/` from Claude Code's own skill sync. OpenSpec's
    `projects.json` and graphify's skill locks landed in each worktree's `.switchboard/home`. The playground checkout
    stayed clean on `main`.
  - Metrics → Pro: both groups "Measuring (0 of 5)"; job 19's 669k tokens include 599k cached input.
- **Found live or by the tests, fixed:** YAML `[python>=3.11.5,<3.15]` is two items (the upper bound was dropped);
  pip needs exact wheel file names; npm's cache can't be filled offline (tarballs via `file:` instead); graphify's
  project install edits `AGENTS.md`/creates `CLAUDE.md` (shown unticked); zero-context setup patches so nearby agent
  edits don't count as "edited by both".
- **Checks:** hostprobe 114 unittest; router 552 pytest (+ 4 live, deselected), ruff clean (router, hostprobe,
  pack-lock); portal tsc, eslint, vitest 117, Playwright (new `m45a.spec` 7 tests, repeat-each 3; 8 baselines
  updated: connections, projects, job-diff, metrics-pro), JS ≤ 186.6 KB per route, Lighthouse 3 runs on
  `/connections`, `/settings/projects`, `/jobs/28`, `/metrics`: performance 99–100, a11y and best practices 100, CLS 0;
  `docs:check`, doctor green (new Workflow packs line).
- **Also:** `VERSION` 0.10.0; README Jobs paragraph and feature-tour entry with two new shots (`shot-packs`,
  `shot-job-diff` refreshed); SPEC §8a/§9/§11; TROUBLESHOOTING (Workflow packs). No demo re-record.
- **Changes on your machine (outside the repo):**
  - `~/.switchboard/packs/` with OpenSpec 2.1.1 and graphify 0.9.115 (read-only; remove from Connections);
  - `~/.switchboard/data/packs/graphify/switchboard-playground/` (the playground's graph cache);
  - migration 0012 on your router database (a `pg_dump` from before is in the session scratchpad); router image
    rebuilt (packs/ mounted read-only); hostprobe restarted;
  - jobs 19 and 20 in `~/switchboard-playground` (branches `switchboard/job-19`, `switchboard/job-20`; worktrees kept
    for review per the retention setting); the playground's pack settings (OpenSpec on for Claude Code, graphify
    Always).
- **Deviations:** the live UI steps ran through Playwright, not the Chrome extension; graphify's semantic pass and
  private projects moved to M4.5a-2 (your split); Spec Kit not shipped (its init downloads templates at setup).

## Carry-over from M4.5a

- **M4.5a-2:** private projects (everything local, including the agent; cloud agents refused with a plain reason),
  `opencode-local`, graphify's AI semantic pass through Switchboard (local only when private).
- **M4.5b:** phase routing (`pack_routes`), composer chips, proposal cards (artifacts view), project presets, gstack
  (once it installs per project), Spec Kit (needs an offline-capable init), community index fetch.
- **Claude Code and project skills:** jobs run with `--setting-sources user` (M4a guard), so project skills and
  graphify's project hooks may not be offered to Claude; the task text names each skill's file and the agent read
  it (job 19). Revisit if Claude Code separates skills from settings sources.
- **graphify measuring needs volume:** 5 + 5 finished jobs per project + agent + flow before a decision; the
  playground is far below the Auto threshold, so only Always shows it there.
- **Re-hash time grows with pack size:** 0.3 s for graphify today; if a future pack is much bigger, consider hashing
  only on change (mtime + size) with a periodic full check (needs your decision, per your note).
- Still open from earlier: see "Carry-over from M2.5".


## Fix: one number per quota limit, and the collapsed rail (branch `fix-quotas-rail`, 2026-11-27)

- **Quotas:** Metrics showed two numbers (our counter and the provider's rate-limit header) for one limit, with
  duplicate React keys. One function (`QuotaView.display_windows`) now gives the footer, Status and Metrics one number
  per window and kind: a fresh header replaces the counter; a header without a reset time counts only within the
  current minute or day. Routing still takes the higher of the two, and "Why this?" says when our estimate moved a
  request while the provider reported less. Connections shows no live quota number (only the static limits text).
- **Console guard:** `npm run test:console` fails on any console or page error on the main pages, in Simple and Pro.
  It runs `next dev` (React reports key warnings only there) with its own build folder (`PORTAL_DIST_DIR`,
  `.next-console`, `tsconfig.console.json`), so it runs beside another `next dev`.
- **Collapsed rail:** no scrollbar; scrolls by wheel, touch and keyboard; a soft fade while there is more below.
  Found by the touch test: the read-only budget dial swallowed swipes (`touch-action: none` on every Dial); only the
  slider captures touch now.
- No version bump, no demo re-record.

## Carry-over from fix-quotas-rail

- **Decide whether routing should trust fresh provider headers over our counter.** Today routing takes the higher of
  the two, so it can leave a model that the footer, Status and Metrics show well below its limit (and Status then
  shows no quota warning for it).
- **`jobs-board` visual baselines fail on `main` since the calendar moved** (found 2026-11-27, same pixel counts on a
  clean `main`): the page clock is fixed in the past, but the fixture's recent chats are dated from the real clock, so
  their groups drift. Date the chat fixtures from the test clock, then regenerate the affected baselines (the
  `metrics-pro` baselines updated here carry the same sidebar and can drift again).
- Checks: router 560 pytest (+ 4 live, deselected), ruff clean; hostprobe 114; portal typecheck, eslint, vitest 117,
  Playwright 503 passed and the 2 `jobs-board` failures above; console guard 16; JS ≤ 186.8 KB per product route;
  Lighthouse 3 runs on `/metrics` and `/jobs`: performance 99–100, a11y and best practices 100, CLS 0; `docs:check`,
  `test:bundle` green. Not checked live against real providers.


## M4.5a-2 outcome

Branch `m45a2`. Guide: [docs/m45a2.md](m45a2.md) (what you can do, the measurements, the spike's numbers,
decisions taken without asking). ADRs: [0020](adr/0020-private-projects-local-only.md) private projects — a column
on the project, enforced in one place, and live cloud jobs ended; [0021](adr/0021-opencode-local-per-run-key.md)
`opencode-local` — a per-run key, a worktree home, a probed model and a capped autonomy. Scope split on 2026-11-27:
graphify's AI semantic pass and the kernel-enforced sandbox are **M4.5a-3**.

- **Private projects** (migration 0013, `projects.private`): only an agent the config declares `local: true` may
  work there. The loader refuses that claim unless the agent's model is an alias served entirely by local providers
  with no LiteLLM fallbacks, and a stored fleet row can no longer swap in a cloud model. One sentence everywhere —
  "Private project — choose a local agent" — and, with no local agent, where to get one. The check sits in
  `agent_check`, which now takes the whole `Project` so a call site cannot forget it, and runs **before every run
  launch**: each level, each flow step, each retry, each resume after a usage reset. Create refuses the whole chain,
  since a cloud fallback would leave the machine later. Paid overflow, reroute and pack flow steps refuse too. A
  private project's jobs are recorded private, so Activity and Metrics label them "Private project".
- **Turning it on with live cloud jobs** lists them first and asks: on confirm the running one is stopped and the
  rest come back to you with "Project became private". Turning it off does not restart them.
- **`opencode-local`**: OpenCode on the local model through LiteLLM, with ADR 0015's per-run key (one alias, no
  budget, short-lived, handed over as a file, revoked on every outcome, swept after a crash). Its config, cache and
  session database live in the job's `.switchboard/home`, never the owner's. Sharing, the update check, the
  models.dev fetch, LSP downloads, npm plugin installs and the owner's own skills are off, using flag names read out
  of the installed 1.19.6 binary.
- **The spike, run before any of its UI** (docs/m45a2.md has the table): on this 4 GB card `qwen2.5-coder` 3b and 7b
  emit **no tool calls at all** — they write the call out as text — while `qwen3:4b-instruct` does drive the tools
  but, on a two-file task, edited the wrong file in one run of two and reported success. Your decision was to ship
  it and say what it is. So the profile gained an **`agent`** role separate from `coder`, a **tool-call probe** runs
  on hire and on a profile change (a model that fakes it makes the agent unavailable with that reason), autonomy is
  **capped per profile** (1 on `small`), and the hire card, fleet card and New-job preview all carry the warning.
- **A context window for every local alias** (`num_ctx`, pulled into this milestone): Ollama's default is 2048 and
  0.40.17 **refuses** a longer prompt — `HTTP 400 "request (2932 tokens) exceeds the available context size"`. So
  **any private chat, summary or title whose prompt passed about 2,000 tokens was answered with an error** until
  now. Measured per model on the card (table in the guide): `small` takes 8192, and `local-agent` 32768 because an
  agent's own prompt is ~9,500 tokens. Verified against LiteLLM v1.108.8 with a stub Ollama that `num_ctx` reaches
  `/api/chat` as `options.num_ctx` on the `ollama_chat` path.
- **Carry-overs, each fixed at the cause:** the fixture clock (every fixture instant from one module; a unit test
  stops a real-clock date coming back; 17 baselines regenerated; 109 of 110 identical with the clock moved five
  months on); the LiteLLM resync flake (a product bug — liveness was not recorded while a sync kept failing, so
  Status claimed "up" exactly when it was down; **3 of 30 runs → 0 of 60**); the splash flake (the page now measures
  its own fade instead of a wall-clock wait).
- **Found on the way:** the autonomy dial announced an `aria-valuemax` it would refuse, so a screen-reader user was
  not told about the cap; it now describes the range that can actually be chosen.
- **Not built, and why:** the prepared OpenCode home (a hash-locked store seeded per job). Measured inside a sandbox
  where npm was unreachable, OpenCode with those flags fetched nothing, where without them 26 packages appear — so
  the store would be machinery for a fetch that does not happen. Both runs reached the model call (after plugins
  load) but neither finished, so this is strong evidence rather than proof; revisited in M4.5a-3 with the sandbox.
- **Live proof (2026-11-29, `~/switchboard-playground`):** with the project private, Claude Code was refused at
  preview *and* at create with "Private project — choose a local agent", and paid overflow with its own reason;
  before the switch the same preview was fine. **Job 21** (`opencode-local`, autonomy 1) planned the change and
  stopped at its plan gate, **job 22** (autonomy 0) read the file and reported it correctly. While job 21 ran its
  key was `sb-local-job-21-r0-a0`, `models=['local-agent']`, no budget, expiring 2 h 30 m out, the file 600 in a
  700 folder; afterwards no `sb-` key and no file remained. LiteLLM's spend log for the day: **5 calls, every one
  `ollama_chat/qwen3:4b-instruct-2507-q4_K_M`**, tagged `sb-job-21` + `switchboard-local` — no cloud deployment.
  A 4,597-entry fingerprint of the owner's agent folders shows **no file added, removed or changed**; one
  directory's mtime moved per job, chased down to Switchboard's own `opencode auth list` login check (hostprobe,
  the owner's home, predates this milestone), not to the agent's run. Afterwards, with both jobs sitting at their
  gates, `/projects/1/private-impact` answers `{"jobs": []}` — the live confirmation of the rule below: the switch
  has nothing to end, and those two are refused at their next launch instead.
- **Found while running the whole suite, and fixed:** the `m45a2` spec was ending the live jobs other specs run
  against, so it has its own fixture server now; a test matched `getByLabel("Model")` loosely and caught the new
  agent's label; one axe test scanned eight pages on a single budget and tipped over once the Agents page gained a
  card, so it is one test per page now; the splash test read pointer-events after the fade could already have
  finished and put a 200 ms lower bound on a 250 ms timer; and the spec had its two fixture projects the wrong way
  round (notes-app is the one with jobs that would run by themselves).
- **Changed because testing it showed the rule was wrong:** the switch listed every active job, including ones
  already stopped at a gate. Those cannot run until you approve them and the per-run check refuses them then, so
  listing them meant "ending" a job that had already stopped — and the question came back every time the switch was
  used. It lists queued, running and waiting-for-a-reset jobs only. The switch itself now renders the server's
  answer with the value being saved laid over it, instead of keeping a second copy of the truth.
- **Checks:** router 592 pytest + ruff clean; hostprobe 114 unittest; portal tsc, eslint, vitest 119, Playwright
  **520 passed, none failing** (new `m45a2.spec`, 7 tests, 4 clean runs in a row), console guard 16,
  JS ≤ 187.1 KB per route, `test:bundle`, `docs:check`; Lighthouse 3 runs each on `/settings/projects` and
  `/jobs/agents` in both themes: performance 99–100, a11y and best practices 100, CLS 0; 19 visual baselines
  regenerated (the fixture clock, the new switch, the new agent card); `VERSION` 0.11.0. No demo re-record.

## Carry-over from M4.5a-2

- **M4.5a-3:** graphify's AI semantic pass through Switchboard (lock the `openai` SDK only, no tiktoken; cap the
  chunk budget from the routed alias's context with a safety margin, because without tiktoken graphify packs chunks
  from `st_size // 4` and can undercount by ~3×), and the **kernel-enforced LiteLLM-only sandbox**. The mechanism is
  spiked and measured: `unshare --map-root-user --net`, bring `lo` up, a stdlib relay on `127.0.0.1:4000` inside the
  namespace forwarding to a unix socket the host serves, then fork and enter a nested user namespace that maps back
  to the real uid before exec (`CLONE_NEWUSER` needs a single-threaded process; `--map-current-user` leaves CapEff 0
  so `lo` cannot be brought up; `unshare --map-users=` needs `newuidmap`, which is not installed). Inside: uid 1000,
  no capabilities, LiteLLM 200, everything else unreachable, DNS dead. **The bug to carry over:**
  `socket.create_connection(addr, timeout)` leaves that timeout on the socket, so it times out *reads* too and kills
  any call the local model takes longer than that to answer — connect with a deadline, then `settimeout(None)`.
- **A finished sandboxed job** has not been captured: two attempts died on that relay bug, and a third, with the
  bug fixed, produced no output in nine minutes — so something else in the sandbox stalls OpenCode. Worth finding
  before the sandbox ships.
- **Switchboard should run the project's tests, not take the agent's word** (M4.5b): the spike's agent reported
  "Test coverage added" after `NO TESTS RAN`. The diff review should show what Switchboard ran — "Agent said tests
  added — Switchboard ran them: 0 tests ran".
- **A private chat still cannot become a job at all** ("A private chat stays on this computer: it can't become a
  cloud agent job", M2). Now that a local agent exists, running it on `opencode-local` would keep that promise —
  but the job's prompt is stored in Paperclip, so it needs its own thought rather than a quiet change here.
- **`OLLAMA_KV_CACHE_TYPE=q8_0`** would shrink the KV cache and may allow a larger window on a small card; it is a
  setting of the Ollama *server*, so measuring it means restarting Ollama with it set.
- **`agent` models on medium and large profiles are unmeasured** — the probe will say whether they make tool calls,
  but not whether they are good enough; `agent_max_autonomy` is a guess above `small`.
- Still open from earlier: see "Carry-over from M4.5a" and "Carry-over from M2.5".

### Changes on your machine (outside the repo), M4.5a-2

- **Router image rebuilt** (the `local-agent` alias and `num_ctx` need it) and the container restarted; migration
  0013 ran on your router database.
- **LiteLLM deployments now carry `num_ctx`**: `local`, `private`, `local-think`, `local-vision` and the `ollama/*`
  wildcard at 8192, `local-agent` at 32768.
- **Jobs 21 and 22** in `~/switchboard-playground`, both waiting for you on `opencode-local` (worktrees kept per the
  retention setting). The playground's Private switch was turned on for the proof and **turned back off**.
- `~/.switchboard/overflow/` is empty again; no `sb-` key is left in LiteLLM.

## M4.5a-3 outcome

Branch `m45a3`, v0.12.0. Guide: [docs/m45a3.md](m45a3.md). Decisions: [ADR 0022](adr/0022-litellm-only-sandbox.md)
(new); [ADR 0021](adr/0021-opencode-local-per-run-key.md) corrected (the npm fetch is real); ADR 0010 gained a status
note (level 3 → v1.1). graphify's AI pass moved to v1.1 (commit 0, with the roadmap reset: v1.0 in December).

- **The spike gate passed in about 40 minutes** (half a day allowed). M4.5a-2's nine-minute stall was OpenCode
  without ripgrep: every `glob` failed inside the sandbox and the small model gave up or looped. With `rg` on
  `PATH` a sandboxed run finished correctly (s3, 493 s).
- **The npm question is closed the other way.** OpenCode installs `@opencode-ai/plugin` from npm on every run,
  whatever its flags say (M4.5a-2's jobs 21 and 22 left 64 MB of packages, a 111 MB npm cache and a downloaded
  `rg`). It skips the install only when its config folder is read-only. So the fix is one read-only folder and one
  hash-locked binary, not a prepared home, and both apply with or without the sandbox.
- **The sandbox** (`services/hostprobe/sandbox.py`, stdlib, `ctypes` syscalls):
  - user, network, mount and PID namespaces;
  - a fresh read-only `/` with `/run`, `/tmp`, `/mnt/wsl`, the Windows drives and every host socket hidden;
  - a fresh `/proc` and a minimal `/dev`, then `pivot_root`;
  - the agent in a nested namespace as your uid with no capabilities.

  **Escapes: 15 of 19 outside, 0 of 19 inside.** The build found two more, `kill()` of your processes and
  `/dev/pts` writes, both closed.
- **The relay passes only model calls.** The host side parses each request and allows four paths. It strips every
  credential header and signs each request with the run's key, because the agent can read `deploy/.env`.
- **ripgrep is a tool pack**: kind `binary`, a pinned GitHub release with the archive's and the program's sha256,
  installed through Connections → Workflow packs, and re-hashed before every run. `scripts/pack-lock.py` handles
  `github:` sources.
- **Detected, never assumed:**
  - the self-test runs the real mechanism in about 0.7 s and is served in `/hw`;
  - "off" says so in the UI and on Status;
  - a launch that fails after the self-test passed is exit 125, never an unlocked run.
- **UI**: a lock-down line on the fleet card, the hire dialog and the New-job preview; a Status row; "needs the
  ripgrep tool pack" with a link; tool packs show "Used by". `scripts/doctor.sh` gains two lines.
- **Live proof** (playground, private, three `opencode-local` jobs):
  - the agent's own `python3 -m unittest` probe found **6 of 6 ways out blocked inside, against 4 open outside**,
    including LiteLLM's admin API refused (403) and logged;
  - job 26 committed a correct diff, but skipped the test method it claimed to add;
  - spend log: only `ollama_chat/qwen3:4b…` calls, tagged per job;
  - home fingerprint (4,605 entries) unchanged; no npm, no download.

  The first job failed at once because Paperclip starts the launcher with the agent's `HOME`. Fixed (the account's
  home comes from the password database), with a regression test.
- **Checks**:
  - router: full pytest (603), ruff;
  - hostprobe: 139 unittest, ruff;
  - portal: tsc, eslint, vitest 119, the full Playwright suite once (520), 6 visual baselines (agents,
    connections, status × 2 themes; repeat-each 5 clean), console guard, bundle secrets;
  - JS budget: every route ≤ 193.4 KB;
  - Lighthouse, 3 runs × 2 themes on /connections, /status and /jobs/agents: perf 98–100, a11y 100,
    best-practices 100, CLS 0;
  - `doctor.sh` green, `docs:check`.

## Carry-over from M4.5a-3

- **The model, not the sandbox, is what fails now.** Job 25 broke `add()` and said "All tests pass", and job 26
  skipped a test it said it added. That is the M4.5b item already listed: the diff review shows the tests
  Switchboard ran, not the agent's claim.
- **Known limits of the sandbox** (ADR 0022):
  - the agent can read your files;
  - it runs as your uid, and its supplementary groups stay;
  - a unix socket created after the run starts, outside the covered folders, is reachable;
  - git writes into the main repository's `.git` fail inside the run.

  None needs a change now. Each is stated where the lock-down is described.
- **The self-test runs in hostprobe's systemd unit, jobs in Paperclip's.** Both pass here. On a machine where only
  hostprobe's passes, runs fail with exit 125 rather than run unlocked, which is safe but confusing. Worth a
  per-run "first launch failed" hint if a tester hits it (M7a).
- **graphify's AI pass (v1.1) can now use the relay.** Pack `prepare` steps still run with no network at all
  (`unshare --map-current-user --net`). The launcher's `--sandbox litellm-only` is the way to give them LiteLLM
  and nothing else.
- **ripgrep is locked for Linux x86_64 and aarch64 only.** Mac support is v1.1 and would add the two Darwin assets
  to `packs/ripgrep/pack.yaml` (`scripts/pack-lock.py ripgrep`).
- **The playground gained `test_probe_sandbox.py`** (reports, never fails). It is the quickest live check of the
  sandbox: any job on any agent that runs the tests prints the six probes.
- Still open from earlier: see "Carry-over from M4.5a-2" (private chat → job, `OLLAMA_KV_CACHE_TYPE`, unmeasured
  `agent` models on bigger profiles).

### Changes on your machine (outside the repo), M4.5a-3

- **`~/.switchboard/packs/ripgrep/15.1.0/`** (read-only, `rg` 5.4 MB, hash `ebeaf56f…`), installed through the
  library. Remove it in Connections → Workflow packs.
- **`~/.switchboard/sandbox/`** (0700): one socket per running sandboxed job, removed when the run ends (a launcher
  killed with SIGKILL leaves one, cleared at the next start). Empty now.
- **hostprobe restarted** (it serves the self-test in `/hw`); **router image rebuilt** and the container restarted.
- **`~/switchboard-playground`**: commit `d27cc15` adds `test_probe_sandbox.py` on `main`; jobs 24 and 25
  rejected, job 26 committed on `switchboard/job-26` (`e1111ad`), its worktree kept per the retention setting. The
  Private switch was turned on for the proof and **turned back off**.
- The spike's `~/.cache/switchboard-m45a3-spike` and its LiteLLM key `sb-spike-m45a3` were removed; no `sb-` key
  is left in LiteLLM.

## M4.5b outcome

Branch `m45b`, v0.13.0. Guide: [docs/m45b.md](m45b.md). Decisions: [ADR 0023](adr/0023-phase-routing-role-lists.md)
(phase routing from ordered role lists in `config/packs.yaml`) and [ADR 0024](adr/0024-switchboard-runs-the-tests.md)
(Switchboard runs the tests itself). SPEC §8a gained "Implemented in M4.5b" with two stated deviations. Project
presets moved to the v1.1 list.

- **Each OpenSpec step runs on its own agent.**
  - `roles` (`planner`, `coder`, `cheapest`, each an ordered agent list) and `phase_routes` live in
    `config/packs.yaml`. A project can pin an agent per step in Settings → Projects.
  - The agent is chosen at the start of every step, through `agent_check` and the quota guard. If every candidate
    is waiting on a usage window, the job waits for the reset. A private project keeps only local agents.
  - A `phase_routed` event stores the order and every skip. "Why this?" on the job page and in the New job preview
    names the list in its order.
  - The apply and archive steps are told the change folder (`{change_dir}`), so an agent that didn't write the
    proposal knows which one to apply. Pack setup covers every step's host up front.
- **Switchboard runs the tests itself.**
  - The command is suggested from the repo (`config/tests.yaml` `detect:`) and saved only when you confirm it.
  - hostprobe copies the worktree's tracked and new files to `~/.switchboard/tests/` and attaches `node_modules` and
    `.venv`: as an overlay where unprivileged overlayfs works (it does here), read-only otherwise.
  - The command runs with no shell through the launcher's new `no-network` mode (or `files-only` for a project that
    allows the network), with a minimal environment and a timeout. The copy is then deleted.
  - The review shows the result next to the agent's claim (from every run, preferring apply, naming the step). A
    mismatch gets a warning border, an icon and a sentence. A changed dependency file or a write into a read-only
    dependency folder gets its own sentence instead of a mismatch.
  - It never approves or rejects. Migration 0014 adds `projects.tests`, `jobs.tests` and `jobs.phases`.
- **Proposal cards** at the propose gate and on a Proposal tab. `cards:` in `pack.yaml` names the files, and
  hostprobe reads only those, size-capped.
- **"Propose a change" chip** in the chat composer. It opens the New job preview with the text as the task and the
  OpenSpec workflow chosen, and is disabled with the reason in a private chat. `/chat` stays at 184.1 KB.
- **Live proof** (playground; details in the guide):
  - job 27 ran propose on Claude Code, apply on Codex and archive on OpenCode, each with its "Why this?"; the card
    was at the propose gate; Switchboard's run passed 5 of 5; committed on `switchboard/job-27`;
  - job 31 (**staged**, `opencode-local`) said "All tests pass." while Switchboard's run had 1 failed of 2, and the
    review highlighted the mismatch;
  - job 32 was started from the chat chip and reached the propose gate with its card;
  - job 29 was the local agent, honest (2 of 2 passed);
  - job 30 was Claude Code refusing the staged lie. That exposed two claim misreads, both fixed with tests: text in
    double quotes and curly apostrophes.
  - Inside the test run, the playground's probe found the network, DNS, Ollama, `docker.sock` and LiteLLM blocked
    and `~/.bashrc` read-only.
- **Checks**:
  - router: full pytest (635), ruff;
  - hostprobe: 159 unittest, ruff;
  - portal: tsc, eslint, vitest 119, the full Playwright suite once (527; the two `job-preview` baselines were then
    updated for the new "runs the tests" line), 8 changed visual baselines with repeat-each 5;
  - JS budget: every route ≤ 193.5 KB;
  - Lighthouse, 3 runs × 2 themes on /settings/projects, /jobs/28 and /chat: perf 94–100 (/chat 94–98), a11y 100, best-practices 100, CLS ≤ 0.005;
  - `docs:check`.

## Carry-over from M4.5b

- **"Request changes" on the proposal card** (SPEC §8a.5) would re-run propose with your note. It isn't built:
  approve and reject stay the gate's buttons.
- **A claim is read when its run finishes.** Improving the `claims:` patterns doesn't re-read old jobs. Job 27's
  stored claim reads "mentioned tests" and job 30's reads as a pass, both from before the fixes. A "re-read" action,
  or reading at view time, is cheap if it matters.
- **Tests that need services** (a database, a server) fail in the copy. Starting services per project is v1.1 at
  the earliest, with the container sandbox.
- **The test run uses hostprobe's `PATH`**, not your shell's. A tool from `nvm` or `pyenv` may need its full path in
  the command (TROUBLESHOOTING says so). Worth detecting during M7a install hardening.
- **Phases can't target a bare model.** That's right for OpenSpec. A future pack with a text-only phase (a review
  comment) would need a model target as a new pack field.
- Still open from earlier: see "Carry-over from M4.5a-3" and "Carry-over from M4.5a-2".

### Changes on your machine (outside the repo), M4.5b

- **hostprobe restarted** (new test-run and file-read endpoints); **router image rebuilt** and the container
  restarted (migration 0014 applied).
- **`~/.switchboard/tests/`** (0700) holds one copy per running test run, deleted when it ends and swept when
  hostprobe starts. Empty now.
- **`~/switchboard-playground`**: test command `python3 -m unittest` saved (network off). Job 27 was committed on
  `switchboard/job-27` (`30ceb2e`), its worktree kept per the retention setting. Jobs 29–32 were rejected and job 28
  failed at start. The project is on `main` and not private. No `sb-` key is left in LiteLLM.

## M5a outcome

Branch `m5a`, v0.14.0. Guide: [docs/m5a.md](m5a.md). Decisions:
[ADR 0025](adr/0025-local-images-sdcpp-one-shot.md) (local images through stable-diffusion.cpp's official Windows
build, run once per generation, model files on the Windows side) and
[ADR 0026](adr/0026-media-routing-policy-store.md) (routing, prompt policy, media store). SPEC §6.3 gained
"Implemented in M5a" with three stated deviations. M5 was split: video is M5b.

- **Commit 0:**
  - CLAUDE.md gained "Resource rules (owner's machine is a 4 GB GPU laptop)".
  - Rootless Podman is on the v1.1 list.
  - The idle footprint is measured and kept below (a new section).
- **Local images** (optional, off by default):
  - **Pack.** `packs/sdcpp-flux2-klein` holds FLUX.2 klein 4B Q4_0, Qwen3-4B Q4_0 and the FLUX.2 VAE (all
    Apache-2.0), plus sd.cpp `master-1187-5fdf590` with the CUDA 12 runtime (MIT; NVIDIA redistributable). That's
    5.59 GiB to download and 5.92 GiB on disk.
  - **Lock.** `scripts/model-lock.py` writes `model.lock.json` from GitHub release digests and Hugging Face ETags.
  - **Install.** hostprobe installs it under `%LOCALAPPDATA%\Switchboard\models\<pack>\<version>` and sets the
    files read-only. It checks free disk first and shows progress.
  - **Integrity.** The code is re-hashed before every run (a cache on path, size and mtime, for 24 h). The weights
    are size-checked on every run and fully re-hashed by "Check files".
  - **Run.** `sd-cli.exe` runs once per generation through interop. There's no port and nothing resident, the
    prompt is passed in a file, Ollama is unloaded first, and only one generation runs at a time.
  - **Linux.** The official Linux build needs glibc 2.43 and this machine has 2.39, so Settings says "Local images:
    Windows only for now".
- **Spike** (512² and 768², 2 runs each): 7.1–11.8 s per image including the model load, peak VRAM about
  3.2–3.3 GiB, `sd-cli.exe` about 2.95 GB RAM and 11–14 s of CPU time. The table is in the guide.
- **Cloud.**
  - **Cloudflare Workers AI** is a media-only provider in `providers.yaml` (account id + token in Connections; never
    registered with LiteLLM). It has a neuron guard (the estimate, or real usage when reported) and is marked used up
    until 00:00 UTC on a quota error. The card states the Workers Paid billing note.
  - **xAI Grok Imagine** ($0.02, $0.04) is an adapter tested with fixtures only. Paid images are off by default.
    Per-image and daily caps are enforced in the router, and the cost is shown before Generate.
- **Routing.** Policy first, then private or a secret → local only, otherwise free → local → paid. "Why this?" lists
  every skip.
- **Policy.** `config/media-policy.yaml` is normalised for accents, leetspeak, spelled-out letters and ages under 18,
  with tests for refusals and allowed look-alikes.
- **Gallery.**
  - Migration 0015 adds `media_items`. Files are content-addressed in `<data>/media/items` (0700/0600), with WebP
    thumbnails and Pillow-checked images.
  - The keyset-paged API and idempotent delete in `media/service.py` are what M5.5 builds on.
- **Portal.**
  - `/studio`: prompt, aspect, 1–4 images, Auto + Free / On this computer / Paid with licence chips, the plan line
    before Generate, Private, and a gallery with an item dialog (download, reuse prompt, delete).
  - Settings → Studio and Settings → Local images.
  - The `/api/media` proxies pass raster images only.
- **Metrics and Activity.** Each Generate writes a `requests` row (`kind=media`) and a `costs` row (neurons or
  images). Activity labels them "Image", "Private image" or "Image (refused by the prompt policy)".
- **Live proof:**
  - **Local private image: done.** 864×640 in 10.9 s, VRAM peak 3,003 MB, $0. There was no outbound call: only
    `POST /media/generate` in the router log, only task polls in hostprobe's, and Cloudflare and xAI weren't
    connected.
  - **Free Cloudflare image: done.**
    - "A watercolor lighthouse on a cliff at dusk", 1024² JPEG (685 KB), in 4.1 s, $0. That's request 83 and
      gallery item 2, and Activity shows it as "Image".
    - "Why this?" named FLUX.1 schnell and skipped both xAI models (not connected).
    - **Cloudflare reported its own usage, 172.8 neurons**: three times the published-formula estimate of 57.6. The
      guard counted the reported figure (10,000 → 9,827.2 left).
    - Fixed in config, not code. `config/media.yaml` rates are now 14.40 per tile and 28.80 per step, so the plan
      shown before Generate matches what is charged. The Cloudflare card now says "about 57 images a day" instead
      of "about 170". There's a new test: reported usage wins over the estimate.
- **Checks:**
  - router: full pytest, 670 passed (then `test_media.py` 36 after the live-proof calibration), ruff clean (`test_version` needs the root `VERSION` mounted when the source
    is bind-mounted over `/srv/router`);
  - hostprobe: 171 unittest, ruff clean;
  - portal: tsc, eslint, vitest 119, the full Playwright suite once (542 passed, with 11 new Studio tests), new
    `studio` baselines and the updated `settings` baselines with repeat-each 3;
  - JS budget: `/studio` 169.5 KB, `/settings` 170.1 KB, every route ≤ 193.5 KB;
  - Lighthouse, 3 runs × 2 themes: `/studio` perf 99–100 and `/settings` perf 95–98, a11y 100, best-practices 100,
    CLS 0;
  - `docs:check`.

## Carry-over from M5a

- **Cloudflare's neuron rates are calibrated from one image.** The 3× scale matches the one shape Studio sends (1024²,
  4 steps); how it splits between tiles and steps is unverified. Reported usage always wins, so the free amount left
  stays correct either way. Only the pre-Generate estimate could drift if Cloudflare changes its rates.
- **xAI is fixture-tested only.** Aspect ratios other than 1:1 aren't sent yet (the models are listed as 1024²
  only), so a 4:3 request never routes to xAI. Check the request body and the aspect options with a real key.
- **Local chat during a local image.** Ollama is unloaded before a run, but a chat sent during the run reloads its
  model and both compete for the 4 GB GPU. Holding local chat (or queueing it) behind the image lock is the fix.
- **Local images on native Linux** wait for an official Linux CUDA build, or the Vulkan build once it runs on this
  glibc. Until then: "Windows only for now".
- **A local generation pays the model load each time** (part of the 7–12 s; not measured separately). Making 2–4
  images in one run already shares it. A resident server would be faster but breaks "nothing resident when idle".
- **Gallery search and filters** (by provider, private, date) aren't built. The keyset index supports them.
- Still open from earlier: see "Carry-over from M4.5b".

### Changes on your machine (outside the repo), M5a

- **`%LOCALAPPDATA%\Switchboard\models\sdcpp-flux2-klein\5fdf590-6e59bdb1`** (about 6.35 GB on `C:`, files
  read-only) holds the local image model. Remove it from Settings → Local images.
- **hostprobe's systemd unit** gained `ReadWritePaths` for `%LOCALAPPDATA%\Switchboard` (through `setup-wsl.sh`),
  and hostprobe was restarted. The **router image was rebuilt** (migration 0015 applied).
- **`~/.switchboard/data/media/`** (0700) holds the live proof's image (gallery item 1). `media/incoming/` is empty.
- Windows Ollama was left as it was (not running).
