# Switchboard — One-Portal AI Command Center (Build Spec)

> Hand this file to Claude Code. Put it in the repo root as `SPEC.md` and reference it from `CLAUDE.md`.
> Working name: **Switchboard**. Rename freely.
> Status of facts: checked Nov 2026. Provider terms, free tiers and CLI flags change often — **verify before implementing** (see §12).

---

## 1. Goal

One local portal where I can:

1. **Chat and build code** in a simple UI.
2. **Generate images and videos** without visiting provider sites.
3. **Connect providers in one click** — subscription CLIs (Claude, ChatGPT/Codex, Gemini, Grok) and API keys (Groq, Gemini, Mistral, OpenRouter, OpenCode Zen, Cerebras, xAI).
4. **Route automatically** to the right agent/model, or **pick manually**.
5. **Set rules as admin**: per request type → target, fallbacks, autonomy level, temperature, cost cap, privacy.
6. **Monitor everything**: tokens, cost, quotas, errors, latency, agent runs, approvals — one dashboard.

Free-tier first, plus 1–2 paid subscriptions. Open source (MIT), runs on one Windows machine, reusable on others.

## 2. Non-goals

- Do **not** rebuild agent orchestration, a model gateway, or a task queue. Reuse Paperclip and LiteLLM through their APIs.
- Do **not** scrape browser chat sites (chatgpt.com, claude.ai, grok.com).
- Do **not** extract subscription OAuth tokens and pass them to any other tool or gateway. Subscription access goes **only** through each vendor's official CLI.
- No Kubernetes, no microservices sprawl. Docker Compose + WSL2.

## 3. Target machine

- Windows 11, 32 GB RAM, 4 GB VRAM GPU.
- **Run everything inside WSL2 (Ubuntu)** with Docker Desktop (WSL backend). Hermes and Grok Build need Linux/macOS/WSL.
- **Ollama**: keep the native Windows install (uses the GPU). Reach it from WSL/Docker at `http://host.docker.internal:11434` (or enable WSL mirrored networking and use `localhost`).
- Local model budget: ≤ ~4B params at Q4 fully on GPU. 7–8B spill to RAM (slow). Local = routing + private tasks, not the main workhorse.

## 4. Architecture

```
                ┌──────────────────────────────────────────────┐
                │          Switchboard Portal (Next.js)        │
                │ Chat · Studio · Agents · Connections · Rules │
                │              · Metrics · Settings            │
                └───────────────┬──────────────────────────────┘
                                │ REST/SSE
                ┌───────────────▼──────────────────────────────┐
                │      Switchboard Router API (FastAPI)        │
                │ classify → apply rules → dispatch → log      │
                └──────┬───────────────────┬───────────────────┘
          chat/image/  │                   │ jobs (code, research, ops)
          video calls  │                   │
        ┌──────────────▼───────┐   ┌───────▼─────────────────────────┐
        │  LiteLLM Proxy       │   │  Paperclip (control plane)      │
        │  API-key models,     │   │  agents, tasks, approvals,      │
        │  fallbacks, spend    │   │  budgets, run logs, costs       │
        └──┬────────┬──────────┘   └───┬──────┬──────┬──────┬────────┘
           │        │                  │      │      │      │
   Groq · Gemini · Mistral ·      Claude  Codex  Gemini  Grok   OpenCode  Hermes
   OpenRouter · Zen · Cerebras ·  Code    CLI    CLI     Build  (Zen)     (→ LiteLLM)
   xAI · Ollama (local)           (Pro)  (ChatGPT)(Google)(SuperGrok)
```

Two kinds of request — the router's **first** decision:

| Kind | Example | Path | UX |
|---|---|---|---|
| **Chat** | "explain this error", "draft an email" | Router → LiteLLM → model | Streams in Chat |
| **Media** | "make a logo", "8s product video" | Router → LiteLLM image/video endpoint (or local ComfyUI) | Studio gallery |
| **Job** | "fix failing tests in repo X", "research competitors" | Router → Paperclip issue assigned to an agent | Job card with live status, approvals, diff/report |

Subscription CLIs talk directly to their vendors, so LiteLLM never sees that traffic. **Metrics must merge LiteLLM spend logs + Paperclip run/cost records + Router decision log.**

## 5. Components

| Component | Role | Notes |
|---|---|---|
| **Portal** (build) | The single UI | Next.js (App Router) + TypeScript + Tailwind + shadcn/ui; charts are hand-rolled SVG (ADR 0011, replaces Recharts for the JS budget) |
| **Router API** (build) | Classify, apply rules, dispatch, log, connection checks | Python 3.12 + FastAPI + SQLAlchemy |
| **LiteLLM Proxy** (reuse) | One OpenAI-compatible endpoint for all API-key models; fallbacks; image + video generation; spend tracking | Needs Postgres for spend logs. Admin API to add models/keys |
| **Paperclip** (reuse) | Agent registry, tasks, approvals, budgets, run history | `npx paperclipai@latest onboard --yes`; UI/API on `:3100`. Node ≥ 24.11. Subscription CLIs need Python 3 + the CLI on host |
| **Paperclip plugin** (build, later) | "Routing & Quotas" panel inside Paperclip | Optional; portal is primary |
| **Ollama** (reuse) | Local models + router model | `hf.co/katanemo/Arch-Router-1.5B.gguf:Q4_K_M`, plus a 3–4B general model |
| **ComfyUI** (optional) | Local image generation | 4 GB VRAM: SD1.5 / small SDXL variants only; slow. No local video |
| **Postgres** | Router DB + LiteLLM spend DB | One instance, separate databases |

## 6. Providers and agents

### 6.1 Subscription CLIs (agents, driven by Paperclip)

| Provider | CLI | Login | Use for | Caveat |
|---|---|---|---|---|
| Claude Pro | Claude Code (`claude`) | `claude` → browser login | Heavy coding, refactors, tests | Scarce (rolling usage windows; M6.5 shows them and jobs wait for resets). Use only via the official CLI |
| ChatGPT (Free now, Plus optional) | Codex CLI (`codex`) | `codex login` | Second coder / fallback | Free access is limited and has been promotional |
| Google account | Gemini CLI (`gemini`) | Google login | Long-context reading, research helper | Free limits apply |
| SuperGrok ($30) | Grok Build (`grok`) | `grok auth login` | Parallel coding subagents, plan mode, Imagine (image/video) inside CLI | Beta. **Headless use may bill an xAI API key, not the subscription — verify before routing autonomous jobs to it** |
| OpenCode Zen | OpenCode (`opencode`) | Zen API key | Bulk/cheap coding on free models (Big Pickle, DeepSeek V4 Flash Free, etc.) | Free lineup rotates; some free models may use your data |
| — | Hermes Agent | n/a | Research agent with web/browser tools + memory | Point its model at LiteLLM (`gw/gemini-flash`) |

### 6.2 API-key models (in LiteLLM)

| Alias in LiteLLM | Provider | Use | Privacy note |
|---|---|---|---|
| `fast` | Groq (e.g. gpt-oss-120b) → Cerebras | Quick chat, classification | Groq states no training on API data |
| `smart-free` | Gemini Flash (AI Studio free) | Long context, analysis | Free tier may train on data outside EEA/UK/CH |
| `general` | Mistral (free/experiment) | Summaries, extraction | May train unless opted out |
| `explore` | OpenRouter `:free` models | Fallback / testing | ~50 req/day free (more after $10 credit). M3a: dynamic, the best available `:free` chat model in the live catalog (`pick: best-free`), because pinned free models kept being retired |
| `code-free` | OpenCode Zen free models | Code chat | Rotating availability |
| `grok` | xAI API (paid, optional) | Grok text, Imagine image/video | Pay per token / per image / per second |
| `local` / `private` | Ollama | Private tasks, routing | Never leaves the machine |

### 6.3 Media

| Need | Default | Fallback | Reality |
|---|---|---|---|
| Image | Gemini image models (Nano Banana): **no free access** on the free tier (owner's AI Studio, 2026-11-19; `providers.yaml` limits are 0, so they are never routed to there) | xAI Grok Imagine API (~$0.02–0.07/image) → local ComfyUI / Stable Diffusion | Other accounts may differ: the quota guard learns from headers and 429s. Plan M5 without free Gemini images |
| Video | xAI Grok Imagine Video (~$0.05/s at 480p) | Veo / Sora via LiteLLM (paid) | **No reliable free video API.** Enforce a media budget |

Implement media through LiteLLM's image and video generation APIs where supported (it supports Sora and Veo with cost tracking). For xAI Imagine, use LiteLLM if supported in the installed version; otherwise a thin adapter in the Router API calling xAI's OpenAI-style `/v1/images/generations` and `/v1/videos/generations`, with cost logged to the Router DB.

**Implemented in M5a (images; ADRs 0025, 0026; docs/m5a.md).** Three deviations from the table above, all stated:
LiteLLM 1.108.8 supports neither Cloudflare nor xAI images, so both are thin router adapters
(`services/router/app/media/providers.py`); the free default is **Cloudflare Workers AI** (FLUX.1 schnell, 10,000
neurons a day), not Gemini; the local model is **stable-diffusion.cpp's official Windows CUDA build** running
FLUX.2 klein 4B (Apache-2.0) one-shot, not ComfyUI (no Python ML stack to install, nothing resident). Order: free →
local → paid (paid only when turned on, within per-image and daily caps). Private, or a secret in the prompt →
local only. A prompt policy (`config/media-policy.yaml`) runs before every provider. Video stays in M5b.

### 6.4 Model catalog and in-provider recommendation

Routing chooses the **provider and the model**, not just the provider.

**Catalog**
- On startup and every 24 h, pull each connected provider's live `/models` list (via LiteLLM where possible, else the provider API).
- Store per model: provider, model id, display name, capability tags (`chat`, `code`, `reasoning`, `vision`, `long-context`, `fast`, `image`, `video`, `audio`), context window, max output, free-tier limits (from `config/providers.yaml`), price per 1M tokens / per image / per second, privacy flag (`no-training` | `may-train` | `local`), status (`available` | `deprecated` | `missing`).
- Tags come from `config/model-tags.yaml` (curated, human-editable), with provider metadata as fallback. Unknown new models show as "untagged" until tagged.

**Recommendation**
- Hard filters first: privacy, budget, context size, required capability.
- Then score = capability match for the task + measured quality (thumbs up/down) + measured latency + success rate + quota headroom + cost, within the privacy constraint.

**Learning**
- Record per model and task type: latency p50/p95, error/429 rate and user feedback. Recompute scores daily.
- Never auto-pick a model with fewer than 5 samples over a proven one, unless the user enables "explore".

**Explainability.** The "Why this?" chip shows provider, model, the top 3 reasons, and the runner-up.

**Implemented in M3a** (`services/router/app/routing/recommend.py`, docs/m3a.md):
- **Score.** `score = Σ weight·term / Σ weight`. The terms run 0..1: capability (has the tag, +0.3 for the task's own tag), feedback (`(up+1)/(up+down+2)` per task type), latency (`1 − p50/8 s`), success (`(ok+1)/(n+2)`), quota headroom, cost (free = 1) and privacy (no-training/local 1, varies 0.5, may-train 0.3). The weights are in `rules.yaml` → `recommender`.
- **Samples.** "Samples" are a model's real answers over every task type (the 1-token test pings count only for latency).
- **Explore.** "Explore" is the Settings → Routing switch: unproven models then compete on score, and the reason says so.
- **Where it applies.** The recommender serves `best:<capability>` targets and dynamic aliases (`explore`).

**UI**
- Connections provider cards list recommended models with badges ("Best for code", "Fastest", "Largest context", "Free") and a "Use for…" action that writes a rule override.
- The Composer's model picker groups models by provider with the same badges.
- Manual choice always overrides.

**Rules.** A rule target can be a specific model (`model:groq/openai/gpt-oss-120b`), an alias (`model:fast`) or a capability (`best:code`, `best:fast`, `best:long-context`) resolved by the recommender.

**Data** (Router DB)
- `model_catalog(id, provider, model_id, tags_json, context, prices_json, privacy, status, updated_at)`
- `model_stats(model_id, task_type, samples, p50_ms, p95_ms, error_rate, thumbs_up, thumbs_down, score, updated_at)`

## 7. Routing

### 7.1 Pipeline

1. **Explicit override wins**: model/agent picked in the composer, or a slash command: `/chat /code /research /image /video /private /bulk`.
2. **Hard rules**: attachments (image in + "edit" → image edit; repo path → code job), `private` toggle → local only.
3. **Classifier**: Arch-Router-1.5B on Ollama with route descriptions from `rules.yaml`. ~~Fallback: `fast` model with a JSON-schema classification prompt.~~ M3a: strong keyword signals decide first, with no model call. The fallback, when the classifier is down, reloading, slower than 1.5 s or unclear, is the keyword heuristics, including a first-person sensitive check (docs/m3a.md).
   - **Auto-private (M3a).** A message classified as sensitive (health, finance, legal, personal) goes local and makes the thread private, with a "Not sensitive — use cloud" override. Settings → Privacy can turn it off.
   - **Secrets (M3a).** A pasted secret (API key, token, private key, password, card number) always goes local, with no override, and is masked in everything stored.
   - **Attachments (M2.5, ADR 0016).** An image needs a model tagged `vision` (every target is checked); a long
     document (over `long_document_tokens`) prefers `best:long-context`; a code file sets the intent to code. A secret
     in an attached file keeps the turn local like a pasted one. A private image only goes to the profile's local
     vision model (`local-vision`), or the reply says none can read it. The quota guard counts the attachments' tokens.
4. **Rule match** → target + fallbacks + autonomy + temperature + caps.
5. **Health/quota check**: skip targets that are down, out of quota, cooling down after 429, or over budget.
6. **Dispatch** and **log the decision** (inputs, matched rule, chosen target, skipped targets with reasons, latency).

### 7.2 Rules file (`config/rules.yaml`, editable in the Rules UI)

```yaml
defaults:
  temperature: 0.4
  autonomy: 1          # see 7.3
  max_cost_usd: 0.50   # per request
  private: false

rules:
  - id: private
    when: { private: true }
    target: model:local
    fallbacks: []

  - id: code-heavy
    when: { intent: code, size: large }
    target: agent:claude-code
    fallbacks: [agent:grok-build, agent:codex, agent:opencode]
    autonomy: 2
    temperature: 0.2

  - id: code-light
    when: { intent: code, size: small }
    target: model:code-free
    fallbacks: [model:fast]
    temperature: 0.2

  - id: research
    when: { intent: research }
    target: agent:hermes
    fallbacks: [agent:gemini-cli]
    autonomy: 1

  - id: image
    when: { intent: image }
    target: media:image-default
    max_cost_usd: 0.10

  - id: video
    when: { intent: video }
    target: media:grok-imagine-video
    autonomy: 0          # always confirm cost before generating
    max_cost_usd: 1.00

  - id: default
    when: {}
    target: model:fast
    fallbacks: [model:general, model:smart-free, model:explore, model:local]
```

Per-user overrides stored in DB; admin rules are the base. Rule edits are versioned (keep history, allow rollback).

M3a adds these `rules.yaml` blocks: `classifier:` (timeout, breaker, `routes` with descriptions and facts), `recommender:` (weights, `min_samples`), `quota:` (`reroute_at` 0.8, `block_at` 1.0) and `summary:` (`start_at` 0.75, `keep_last` 6). The local-model profiles live in `config/local-models.yaml`.

Implemented in M2 as `config/rules.yaml` (docs/m2.md). It adds `defaults.daily_cap_usd`, `max_context_tokens`, `max_output_tokens`, a `slash:` map (command → rule), `presets:` (free / balanced / best overlays and a paid policy), `when: { command: … }` and `job: true`. Until M4, `agent:` targets are skipped with a reason, and the chat models at the end of a rule's fallbacks answer in chat. DB overrides and versioning came with the Rules UI (M3b, below).

### 7.3 Autonomy levels (one scale, mapped per agent)

| Level | Meaning | Maps to (verify exact flags per CLI version) |
|---|---|---|
| 0 Suggest | Plan/answer only, no changes | Claude Code plan mode; Codex read-only; Paperclip task requires review |
| 1 Ask | Edits and commands need approval | Default permission modes; Paperclip approval gate before completion |
| 2 Auto-edit | Edits allowed in a git worktree; commands/network need approval | Claude Code accept-edits; Codex workspace-write sandbox |
| 3 Full auto | Runs end-to-end in sandbox/worktree; human reviews result | Only inside Docker/worktree; never on real accounts or secrets |

Default is 1. Level 3 requires: sandbox on, budget set, git worktree, no production credentials.
**Level 3 is off until M7** (ADR 0010): Paperclip's bwrap sandbox can't start on merged-`/usr` systems, and the chosen
sandbox (a locked-down container per job, behind an egress-allowlist proxy) is built with M7 packaging. The autonomy
dial shows level 3 but can't land on it, with the reason next to it.

**Implemented in M3b** (ADR 0004, docs/m3b.md): `rules.yaml` stays the read-only base; the owner's edits are one partial document (`defaults`, `rules` by id with `disabled` / `before`, `slash`, `presets`, `classifier` route descriptions, `recommender`, `quota`, `summary`) stored as append-only versions in `rules_versions` and merged onto the base before the same `parse()` validates it. The `private` rule cannot leave the machine, be removed or be changed by a preset. Endpoints: `GET /rules`, `POST /rules/validate`, `PUT /rules/overrides`, `GET /rules/versions[/{id}[/diff]]`, `POST /rules/versions/{id}/rollback`; `POST /route/dry-run` accepts an unsaved `draft`. A saved override that stops fitting a changed `rules.yaml` is ignored (routing uses the file) and reported until fixed.

## 8. Portal screens

1. **Chat** — threads, streaming, file/image attach (**built in M2.5**, docs/m25.md: paperclip, drop, paste; chips with
   the token estimate; thumbnails and download chips on the message; only raster images render inline), composer with: `Auto` / manual target picker, temperature slider, autonomy selector, private toggle. Each reply shows a chip: *routed to X by rule Y* (click → decision log). "Convert to job" button.
2. **Studio** — image and video generation, gallery, prompt history, per-item cost, re-run with another provider. Cost confirmation for video.
3. **Agents & Jobs** — list Paperclip agents with status; job board (queued / running / needs approval / done); live log stream; diff or report view; approve / reject / stop. Deep-link to Paperclip for advanced config.
   **Built in M4b** (docs/m4b.md): `/jobs` board (status tabs with counts, agent/project filters, paging), `/jobs/<id>` (timeline, live log, plan, per-file diff, approve/reject with a note, stop, cost or "cost not reported", branch and plain merge instructions; Switchboard never pushes), "Run as job" from a chat reply, `/jobs/agents` (fleet: hire from templates, edit, pause, reset, delete; ADR 0009), Settings → Projects (allowlist, copies, retention) and Settings → Jobs (approval expiry, desktop notifications).
   **M6.5** (docs/m65.md, ADRs 0013–0015): each subscription agent's usage window on Agents, Status and Metrics
   (reported by the CLI, or a labelled estimate); a job that hits a limit waits (`waiting_reset`) and re-runs the
   phase after the reset, or asks first when the reset is more than 12 h away; named accounts per CLI (Settings →
   Accounts; per project or agent; a job never switches accounts of one provider); opt-in paid overflow (Settings →
   Paid overflow; "Paid — up to $X" per job; per-run LiteLLM key in a key file, never in Paperclip).
4. **Connections** — one card per provider:
   - *CLI providers*: detect installed (`<cli> --version`), detect logged-in, **Install** and **Log in** buttons (opens a terminal/browser OAuth via the CLI itself), **Test** button.
   - *API-key providers*: paste key → stored server-side → registered in LiteLLM → **Test** → shows models + current limits.
   - Health dot, quota remaining (where the provider exposes it), last error.
5. **Rules** (`/settings/rules`, M3b) — Simple mode: the presets (active one, paid policy) and the tester; Pro mode: rule table + form editor, slash commands, classifier wording, weights/quota/summary/defaults, version history with diff and rollback. The tester ("try a message") shows the decision, the classifier's answer, the order targets would be tried, the reasons, the per-factor score breakdown and the runner-up, and includes unsaved changes.
6. **Metrics** — date range filter; tokens and cost by provider / model / agent / rule; requests, errors, 429s, latency p50/p95; quota burn-down; media spend; Paperclip budget status; top expensive requests.
   **Built in M6** (docs/m6.md, ADRs 0011/0012): `/metrics` in the viewer's time zone (Today / 7 days / 30 days). Simple: spent, value at API prices, net saved (after Settings → Subscriptions fees and spend), requests, jobs done, one-sentence insights, spend/value chart. Pro: breakdowns by provider / model / agent / rule / intent / project / kind, errors and fallbacks, latency p50/p95, quota burn-down with reset times, budgets with a straight-line forecast, 👍/👎 per model, job success per agent, most valuable requests (titles and job names only; private chats show "Private chat"), include-demo toggle. Every table exports CSV. Media spend arrives with M5.
   **M2.5 (ADR 0017):** Metrics → **Activity** (`/metrics/activity`): every request (chats, jobs, titles and summaries,
   model tests), keyset-paged, filters, title search (never private chats), "Why this?" per row, formula-safe CSV.
7. **Settings** — users/roles (admin, user), budgets, data-retention, export/import config.

Design: calm "dreamy sky" glass (Day sky / Dusk), keyboard-first (⌘K command palette), mobile-friendly read-only. See §8c.

## 8a. Workflow packs (gstack, OpenSpec, Spec Kit, Superpowers, BMAD)

These are **not models**. They are folders of Markdown skills / slash commands that live in a repo (or `~/.claude/skills`, `.agents/skills`) and run **inside** a coding agent. The gateway supplies models; packs supply the method. Switchboard manages both.

| Pack | What it adds | Install (verify) | Host agents | Notes |
|---|---|---|---|---|
| **OpenSpec** | Spec-first changes for existing code: propose → apply → archive (`openspec/changes/<name>/`) | M4.5a: pinned 2.1.1 in the pack store → `openspec init --tools <ids> --scope project` in the job's worktree | Claude Code, Codex, OpenCode, Cursor, 20+ | Node ≥ 22.20 (2.x; was 20.19). No API keys. 2.x commands are skills (`openspec-propose`, `openspec-apply-change`, `openspec-archive-change`). Best default for brownfield |
| **gstack** | Role skills: plan reviews, `/review`, `/qa`, `/ship`, `/cso` security, `/browse`, `/codex` second opinion | `git clone https://github.com/garrytan/gstack ~/.claude/skills/gstack && ./setup` (`--host codex` for Codex) | Claude Code first; Codex and others | Needs Bun; `/browse` builds a native binary → run in WSL |
| **GitHub Spec Kit** | Gated pipeline: specify → plan → tasks → implement | `specify` CLI (Python/uv) | 30+ agents | Heavier; good for greenfield |
| **Superpowers** | Enforced brainstorm → plan → TDD → review loop | Claude plugin marketplace / skills | Claude Code, Codex, Gemini CLI, more | Very popular; strict discipline |
| **BMAD** | Agile roles and documents (PM, architect, dev, QA) | Its installer | Multiple | Large; optional |

### Portal features for packs

1. **Pack library** (Connections → Packs): install / update / remove per agent (global) or per project (repo). Shows version, host compatibility, what it does in one line.
2. **Project setup**: when a repo is added, offer a preset: *Light* (OpenSpec), *Ship-fast* (OpenSpec + gstack review/qa/ship), *Strict* (Superpowers or Spec Kit).
3. **Composer actions**: installed pack commands appear as chips in the composer when a project is selected (e.g. *Propose change*, *Review*, *QA*, *Ship*, *Security audit*). The chip sends the slash command to the job's agent.
4. **Phase routing** (this is where the gateway pays off): rules can target a pack phase, so each phase uses a different agent/model.

```yaml
pack_routes:
  openspec.propose:   { target: model:smart-free,  temperature: 0.3, autonomy: 0 }   # cheap spec writing
  openspec.apply:     { target: agent:claude-code, fallbacks: [agent:grok-build, agent:opencode], autonomy: 2 }
  gstack.review:      { target: agent:codex,       autonomy: 0 }   # second model reviews first model's work
  gstack.qa:          { target: agent:claude-code, autonomy: 1 }
  gstack.ship:        { target: agent:claude-code, autonomy: 1 }   # always asks before push/PR
```

5. **Artifacts view**: render the pack's files (proposal.md, design.md, tasks.md, review reports) as clean cards with approve / request-changes buttons, instead of raw Markdown.
6. Packs are **opt-in and lazy**: never load every skill into every session (context cost). Load only the pack bound to the project and phase.

Hosting rule: packs run inside official CLIs (Claude Code with the Pro login, Codex, etc.) or API-key agents (OpenCode, Hermes via LiteLLM). Never inject subscription tokens elsewhere to "make a pack work".

### Pack registry: any pack, installed on demand (nothing pre-installed)

The table above is the **starter catalog**, not a fixed list. No pack is pre-installed. The user picks a pack in the portal → the backend installs it → the portal refreshes → its commands appear as composer chips. New packs (e.g. graphify or any future skill pack) are added by dropping a manifest, with no code changes.

`packs/<id>/pack.yaml`:

```yaml
id: openspec
name: OpenSpec
summary: Agree on a spec before code; propose → apply → archive.
source: npm:@fission-ai/openspec@2.1.1       # exact version; or pypi:<exact name>==<version>
requires: [node>=22.20]                      # checked before install
scope: [project]                             # M4.5a: project only; a global-only pack is refused
hosts: { claude-code: claude, codex: codex, opencode: opencode }   # host -> the pack's own tool id
project:
  setup: [[openspec, init, --tools, "{tool_ids}", --scope, project]]
detect: [openspec, --version]
owned: [".agents/skills/openspec-*/**", ".claude/skills/openspec-*"]   # never committed
artifacts: ["openspec/**"]                   # the work product: reviewed and committed with the code
flows:                                       # a job can run these steps, with a review after each
  - { id: change, steps: [propose, apply-change, archive-change] }
```

**Implemented in M4.5a** (ADRs 0018, 0019; docs/m45a.md): manifests plus a committed `pack.lock.json` per pack
(every artifact's URL and hash, transitive dependencies included); the program is installed once per version into
Switchboard's pack store (`~/.switchboard/packs`, read-only, re-hashed before every use, current + previous kept),
never into the user's global npm/pip or agent folders; per-project files are written **only** into a job's worktree
by the pack's setup, through wrappers that keep the tool's own state in the worktree's git-ignored `.switchboard/`.
Files the setup wrote are never committed; the pack's artifacts (`openspec/`) are; anything else it changed is shown
as an unticked item in the diff review. graphify (PyPI `graphifyy`) is the first automatic pack (§8a below and ADR
0019). Not yet: phase routing, composer chips, the artifacts view, presets (M4.5b); gstack and the community index (v1.1);
private projects and `opencode-local` (M4.5a-2); graphify's AI pass (moved to v1.1 on 2026-11-29).

**Implemented in M4.5b** (ADRs 0023, 0024; docs/m45b.md):
- **Phase routing (item 4).** Each step of a flow runs on its own agent, chosen at the start of that step from
  ordered role lists. The default is `planner` for propose, `coder` for apply and `cheapest` for archive. It goes
  through the usual agent, private and quota checks. A project can pin an agent per step in Settings → Projects, and
  "Why this?" names the list and what happened down it.
- **Artifacts view (item 5)**: proposal cards at the propose gate and on a Proposal tab.
- **Composer actions (item 3)**: a "Propose a change" chip that opens the New job preview. It never sends a slash
  command straight to an agent.
- **New: Switchboard runs the project's tests itself** in a sandboxed throwaway copy (no network unless the project
  allows it, nothing installed). The diff review shows the result next to the agent's claim, flags a mismatch, and
  never approves or rejects.

**Deviations, stated:**
- The routes live in `config/packs.yaml` (`roles` + `phase_routes`), not in `rules.yaml` `pack_routes` as written
  above, and they target **agents only**: a phase writes files, which a bare model call can't do.
- Item 5's "request changes" loop (re-run propose with your note) isn't built. Approve and reject stay the gate's
  buttons (carry-over).
- Project presets (item 2) moved to v1.1.

Installer service rules:
1. Runs install commands in a **sandboxed job** inside WSL with live log streaming to the UI; never as root (M4.5a: never, no approval path; downloads only the lock's URLs, then installs offline).
2. Shows the exact commands, source URL and pinned version **before** running (one-click confirm).
3. Pins versions; supports update and rollback; records every install in the activity log.
4. After install: run `detect`, register commands, hot-reload the portal (no restart).
5. Community catalog: the portal can fetch an index of manifests from a GitHub repo; unverified packs are labelled and require an extra confirm.

## 8b. Onboarding and in-product explanations

Users must always know **what** they are using, **why** it was picked, and **what it costs**.

**First-run wizard (≤ 5 minutes, skippable, resumable)**
1. *Welcome*: one sentence on what Switchboard does; choose mode **Simple** (default) or **Pro**.
2. *What do you want to do?* checkboxes: chat, writing/content, code, research, images, video, private work. The goal → provider mapping lives in `config/providers.yaml` (`goals:`).
3. *Connect*: only the providers needed for the chosen goals. Each card answers in plain words: what it is · free or paid · limits · whether data may be used for training · one-click login/test.
4. *Pick a preset*: **Free only** / **Balanced** (free + your subscriptions) / **Best quality**. Presets write `rules.yaml`; editable later. (M1b saves the choice in the Router DB, `system_meta` key `onboarding`; the M2 rules engine applies it.)
5. *Try it*: three sample tasks (a chat, an image, a small code job) that show routing, cost and approvals live.

**Always-on explanations**
- Every reply / job / media item has a **"Why this?"** chip: rule matched, model/agent chosen, fallbacks skipped and why, cost, tokens.
- `?` icon on every setting opens a 2–3 line explanation + "learn more".
- **Glossary** drawer: agent, model, gateway, autonomy, pack, quota, fallback, worktree — one line each.
- Empty states teach (e.g. empty Jobs board explains what a job is and offers a sample).
- `doctor` results shown in plain language with a **Fix** button where possible.
- Cost and privacy warnings appear **before** an action (video, paid model, data-training provider), never after.
- Simple mode hides: raw YAML, temperatures, fallbacks, logs. Pro mode reveals them.

## 8c. Design system: calm, glassy "dreamy sky", low cognitive load

**Mood.** Calm, premium, airy. One accent (periwinkle/lavender, `#8B8FE8` family); everything else is white, glass or neutral. Status colors only for state (healthy / warning / error).

**Themes** (default follows the OS; manual override in the Appearance menu)
- **Day sky** (light): pastel sky gradient: peach, pink, sky blue, lavender, with slow cloud drift.
- **Dusk** (dark): deep indigo to violet.
- Backdrop is CSS gradients by default (0 KB). An optional **Sky image** toggle swaps in our own AVIF (`public/sky/*.avif`, < 150 KB each, generated by `npm run gen:sky`; no third-party assets).

**Typography.** Huge, tight-tracked display headings; tiny uppercase tracked labels. Plus Jakarta Sans (display) + Geist (UI) + Geist Mono, all OFL, self-hosted through `next/font`. Three type sizes per screen at most.

**Surfaces**
- Glass is for **containers only** (nav pill, cards, composer, modals): `backdrop-filter` blur 14 / 24 px, translucent white fill, 1 px hairline border, 20–28 px radius, soft shadow.
- **Text sits on near-opaque surfaces** (`glassStrong`, >= 90% opaque) and must meet WCAG AA (4.5:1); enforced by `design-tokens.test.ts` over every sky stop in both themes.
- **Code, diffs and logs live on solid panels** (`solid`, 7:1).
- At most **two stacked blur layers**: `GlassPanel` tracks depth and drops a third layer's blur.
- `prefers-reduced-transparency` and a manual **Solid surfaces** switch replace glass with opaque panels; `prefers-reduced-motion` removes animation (Motion `reducedMotion="user"` plus CSS).

**Signature component: the Dial.** A 270° ring with a periwinkle arc and a dot handle. Read-only (`role="meter"`) for quotas and budgets; interactive (`role="slider"`, arrows/Home/End/PageUp/PageDown, pointer drag) for the autonomy selector, which snaps to the four stops in §7.3.

**Layout and interaction**
- **Left sidebar (M3b, ADR 0003)** replaces the top pill bar: logo, collapse (⌘B), New chat, Search (⌘K), then Chat · Studio · Jobs · Connections · Metrics · Status, global recent chats (grouped, pinned, searched on the server), and at the bottom the day's budget as a small Dial, a breathing health dot, Simple/Pro, Appearance, Settings and profile. Glass rail over the sky; collapsed = 4.75 rem icon rail with tooltips; under 768 px it is a drawer (focus trapped, Esc closes, the page behind is inert). A slim sticky page header holds the section name and a slot for page actions. Never horizontal scroll at any width ≥ 360 px or at 125%/150% zoom; grids use container-friendly `auto-fill` columns, not viewport breakpoints. Rules live at Settings → Routing rules.
- **Home**: "Hello, {name}. What do you want to build today?" and one large glass composer.
- One primary action per screen. Details in side drawers, not new pages. Exception (M4b): a job's detail is its own
  page (`/jobs/<id>`): its live log, plan and per-file diff need the full width, and a job is something you link to.
- Progressive disclosure: summaries first, expand for detail. Cards carry three numbers at most.
- ⌘K command palette for navigation and preferences; keyboard-first, visible focus rings everywhere.
- Notifications batched in one toast region; approvals are the only thing that interrupts.
- **Comfortable / Compact** density toggle. Responsive: desktop, tablet, phone (phone is read-only).
- The columns motif (original artwork) appears only on onboarding and login.

**Motion.** 150-300 ms for every UI transition (tokens: fast 150, base 200, slow 250, enter 220, exit 150, stagger 30 ms; `ease`, `easeOut`, `easeIn`; spring presets), 90 s cloud drift, 3 s "breathing" status dots. Transform and opacity only; nothing scroll-linked. Page transitions animate client navigations only (never the first paint); lists stagger at most 8 items and never start fully transparent; cards lift 1 px on hover; buttons press to 0.97; toasts spring; streamed Markdown blocks fade in once. Everything stops under `prefers-reduced-motion` **or** Settings → Appearance → Motion: Reduce (`html[data-motion]`). Motion (`motion/react`) with `LazyMotion` so animation features load after first paint; simple transitions are CSS (the Dial too, M1.5).

**Ambient cursor (M1.5).** The native cursor and the text I-beam are never hidden or replaced. A soft periwinkle glow follows the pointer behind the content, and the edge of the glass card under it lights up. Desktop with a fine pointer only; off on touch, under reduced motion and via Settings → Appearance. CSS variables + one requestAnimationFrame per frame, no React renders.

**Tooltips (M1.5).** One tooltip, driven by `data-tip` (or `data-tip-truncated` for cut-off text). Only on icon-only buttons and jargon terms, at most one short sentence. Opens after ~500 ms of hover, closes after 100 ms, shows on keyboard navigation, Esc closes it, one at a time, collision-aware, never on touch.

**Scrollbars (M1.5).** Thin and themed; thumbs hidden at rest and shown on hover, focus or while scrolling (gutter reserved, so nothing shifts). No horizontal scrolling in lists or panels; long titles use a single-line ellipsis with the full title in the tooltip.

**Chrome (M1.5).** A slim glass footer (health dots → Status view, today's spend and value saved, quota, version, links; an icon row on phones), a CSS-only first-load splash (≤ 1.2 s, never blocks input, once per session, none under reduced motion), route skeletons sized like the page (CLS < 0.05), and a keyboard shortcuts sheet on `?` built from the same registry as the handlers.

**Errors (M1.5).** Never show raw JSON or HTTP text on cards or in chat: one plain sentence and at most one action, from a stable error code; the raw detail only in Pro mode under "Details".

**States.** Every component has loading (soft shimmer), empty, error and disabled states. **Status is never conveyed by color alone**: icon + text + color.

**Copy.** All UI strings live in `apps/portal/src/i18n/`: core text in `strings.ts`, feature text in its own module next to it (`chat.ts`, `connections.ts`, `wizard.ts`, `dev.ts`) so each route ships only its own strings (M2, JS budget).

**"Non context heavy" (performance and tokens)**
- UI: initial JS < 200 KB gzip per route (checked by `npm run budget`), heavy overlays (palette, popovers) load on demand, Lighthouse performance / accessibility / best-practices >= 90.
- LLM context: send only what the task needs: auto-summarize long threads, attach files by reference, load pack skills only for the active phase, cap context per rule (`max_context_tokens`). Show context size in the "Why this?" chip.

**Deliverables for this section** (shipped in M0.5): `design-tokens.ts` (both themes, single source for the generated CSS variables), a component kit on shadcn/ui-style primitives (GlassPanel, PillTabs, Dial, StatCard, RouteChip, ProviderCard, JobCard, CostBadge, ExplainPopover, Composer, Toast, Skeleton, EmptyState), the app shell, and the `/dev/components` gallery.

## 8d. Content Studio (text, image, video, audio)

One place for all non-code creation, e.g. LinkedIn posts, blogs, emails, carousels, thumbnails, short videos. Posting stays **manual** (copy / download); no social-network APIs needed.

**Features**
- **Templates**: LinkedIn post, LinkedIn carousel, X thread, blog, newsletter, email, YouTube script, product description. Each template = prompt + length + format + default route.
- **Voice profiles**: paste 5–10 of my past posts → saved style guide (tone, length, hooks, emoji use, banned phrases). Selectable per draft.
- **Drafts library**: status (idea → draft → final → posted), tags, version history, side-by-side variants (generate 3, pick one).
- **Media pairing**: "Make visual" on any draft → Studio image/video with the draft as context; result attached to the draft.
- **Export**: copy-ready text, image/video download, optional calendar note of when I posted.
- **Content metrics**: tokens and cost per draft and per channel; count of drafts/posts per week.

**Rules appended to `rules.yaml`** (additions only)

```yaml
  - id: writing
    when: { intent: writing }            # posts, emails, blogs
    target: model:smart-free
    fallbacks: [model:general, model:fast]
    temperature: 0.8
    autonomy: 0

  - id: writing-premium
    when: { intent: writing, quality: high }
    target: model:grok                    # or a subscription agent in plan mode
    fallbacks: [model:smart-free]
    temperature: 0.7
    max_cost_usd: 0.05

  - id: audio
    when: { intent: audio }              # voiceover / TTS, optional
    target: media:tts-default
    max_cost_usd: 0.20
```

## 8e. Capability coverage (single source of truth)

| Field | Where in portal | Default route | Fallback | Tracked | Limits |
|---|---|---|---|---|---|
| Quick chat / Q&A | Chat | `fast` (Groq) | Mistral → Gemini → OpenRouter → local | LiteLLM spend → Metrics | per-request + daily |
| Writing / social content | Content Studio | `smart-free` (Gemini) | Mistral → fast | LiteLLM → Metrics (tag: content) | per-request + daily |
| Research | Jobs | Hermes agent | Gemini CLI | Paperclip runs + LiteLLM | Paperclip agent budget |
| Coding (heavy) | Jobs / Chat | Claude Code | Grok Build → Codex → OpenCode | Paperclip runs | Paperclip budget + usage windows |
| Coding (light) | Chat | `code-free` (Zen) | fast | LiteLLM | per-request |
| Spec / review workflows | Jobs (packs) | per-phase routes (§8a) | per-phase | Paperclip + LiteLLM | per-phase caps |
| Image | Studio / Content | Gemini Flash Image (if free) | Grok Imagine → ComfyUI local | Router media log | media daily cap |
| Video | Studio / Content | Grok Imagine Video | Veo / Sora | Router media log | confirm + media cap |
| Audio / TTS (optional) | Studio | provider TTS via LiteLLM | — | LiteLLM | media cap |
| Private / sensitive | Any (toggle) | Ollama local | none (never leaves machine) | Router log | — |
| Model & provider handling | Connections + Settings → Rules | presets + rules.yaml | health/quota-aware fallback | Router decision log | global caps |

Every row lands in the same `costs` table → one Metrics dashboard, filterable by field (chat, content, code, research, image, video, audio).

## 8f. Buildability and risks

Buildable by one person with Claude Code: the hard parts (agents, gateway, queues, media APIs) are reused; the new code is a UI, a rules engine, adapters and a metrics merger.

| Risk | Mitigation |
|---|---|
| Free tiers change or vanish | `providers.yaml` registry + health checks + fallbacks; nothing hard-coded |
| Subscription terms change (Claude, OpenAI, xAI) | Subscriptions only via official CLIs; API-key path always available |
| Paperclip / LiteLLM API changes | Thin adapter layer per dependency; pin versions; contract tests |
| Windows/WSL friction | Everything in WSL2 + Docker; `setup-wsl.sh` + `doctor.sh` |
| Video and premium costs | Confirm-before-spend, media cap, daily cap |
| Scope creep | Ship milestone by milestone; each must work on its own |

## 9. Data model (Router DB)

- `users(id, role)`
- `connections(id, provider, kind[cli|api_key|local], status, last_checked, last_error, meta_json)` — secrets **not** stored here; API keys live in LiteLLM / encrypted secret store
- `rules(id, version, yaml, created_by, created_at, active)` — superseded by `rules_versions` (M3b)
- `rules_versions(id, created_at, source[edit|rollback|reset], note, rolled_back_to, base_sha, overrides jsonb)`: append-only history of override documents; the newest row is current; a rollback appends a copy (M3b)
- `user_overrides(user_id, rule_id, json)`
- `requests(id, user_id, kind[chat|media|job], prompt_hash, rule_id, target, fallbacks_tried_json, temperature, autonomy, private, status, latency_ms, created_at, thread_id, intent, model, model_catalog_id, ttft_ms, error, decision_json)`: the M2 columns record the deployment that answered and the full decision
- `costs(request_id, source[litellm|paperclip|router], provider, model, tokens_in, tokens_out, units, cost_usd, list_price_usd)`: `cost_usd` counts toward caps (free-tier calls are $0); `list_price_usd` keeps the provider's price as "value" (M2); M4a/M6: `external_id` (unique: `litellm:<x-litellm-call-id>`, `paperclip-run:<id>`) dedupes every source, `tag` marks demo traffic, `kind[chat|media|job|aux|test|external]`, `job_id`
- `metrics_15m(bucket_start, kind, provider, model, agent, rule_id, intent, project_id, demo, requests, ok, errors, rate_limited, timeouts, fallbacks, tokens_in, tokens_out, cost_usd, list_price_usd, unpriced, jobs_done, jobs_failed, thumbs_up, thumbs_down, lat_hist, ttft_hist)` and `metrics_dirty(bucket_start)`: 15-minute rollups recomputed from the raw tables when triggers mark a bucket dirty (M6, ADR 0012)
- `threads(id uuid, title, title_source[none|words|local|user], private, created_at, updated_at, private_source, summary_json)`: `private` is sticky (M2). `private_source` is user | slash | auto | secret, and only `auto` can be overridden. `summary_json` holds the running summary of older turns (M3a)
- `quota_usage(provider, scope_key, window[m|d], window_start, requests, tokens)`, `quota_headers(provider, scope_key, data, seen_at)`, `cooldowns(target, provider, code, reason, until)`: the quota guard and persisted cooldowns (M3a)
- `messages(id, thread_id, role, content, status[streaming|done|stopped|error|notice|blocked], request_id, private, feedback, meta_json, created_at)`: reasoning text is never stored; `meta_json` holds the "Why this?" data (M2)
- `jobs(request_id, paperclip_issue_id, agent, status, approval_state)`: M6.5 adds `account`, `rule_id`, `resume_at`, `attempt`, `waits`, `paid`, `paid_budget_usd` and the status `waiting_reset`
- `cli_accounts(id, cli, name, label, created_at, deleted_at)` and `usage_windows(cli, account, window, used, resets_at, limited, source[reported|estimate], capacity, hours, seen_at)`; `agent_profiles.account`, `projects.accounts` (M6.5, ADRs 0013/0014)
- `attachments(id uuid, thread_id, message_id, job_id, status[staged|bound], sha256, name, kind[image|pdf|text], mime, bytes, code, pages, pages_read, width, height, text_chars, truncated, secret_kinds, note, created_at)`: the bytes live in the data folder, never in the DB (M2.5, ADR 0016). `requests.kind` also takes `aux` (a title or summary) and `test` (a model test), with `requests.call_id` (ADR 0017)
- M4.5a (ADRs 0018/0019): `projects.packs` (per-project pack settings and graphify's measuring state), `jobs.flow`
  (`openspec.change`), `jobs.packs` (what was set up, graph used or control), `costs.tokens_cached` (cached input
  tokens), `pack_installs(id, pack, version, action[install|rollback|uninstall], status, summary_json, log_tail,
  started_at, finished_at)`
- `media(request_id, type, provider, file_path, cost_usd)`
- `model_catalog(id, provider, model_id, tags_json, context, prices_json, privacy, status, updated_at)` (see §6.4)
- `model_stats(model_id, task_type, samples, p50_ms, p95_ms, error_rate, thumbs_up, thumbs_down, score, updated_at)` (see §6.4)
- `provider_secrets(provider, ciphertext, last4, source, created_at, updated_at)` — the "encrypted secret store" above: Fernet with `SWITCHBOARD_SECRET_KEY`; never returned by the API (M1a)
- `system_meta(key, value, updated_at)` — install facts, e.g. SHA-256 fingerprints of `SWITCHBOARD_SECRET_KEY` / `LITELLM_SALT_KEY` checked by `doctor.sh` (M1a)

Metrics service pulls LiteLLM spend logs and Paperclip run/cost data on a schedule (and on webhook if available) and writes into `costs`, so all dashboards read one table. Built in M6: the router ingests LiteLLM `/spend/logs/v2` every 5 minutes (only calls it didn't record itself, deduped by call id); Paperclip run costs are written per run by the job engine (M4a).

## 10. Repo layout

```
switchboard/
  apps/portal/            # Next.js UI
  services/router/        # FastAPI
  plugins/paperclip/      # optional Paperclip panel
  config/
    rules.yaml
    litellm.yaml
    providers.yaml        # registry: capabilities, limits, privacy flags
  deploy/
    docker-compose.yml    # portal, router, litellm, postgres, (comfyui)
    .env.example
  scripts/
    setup-wsl.sh          # installs CLIs, checks Ollama reachability
    doctor.sh             # health check of every component
  docs/
  CLAUDE.md
  SPEC.md
  LICENSE (MIT)
```

Paperclip runs from its own install (not vendored). Ollama runs on Windows.

## 11. Milestones (each must leave a working system)

| # | Deliverable | Done when |
|---|---|---|
| M0 | Infra: WSL2, Docker, Postgres, LiteLLM with Ollama + Groq + Gemini; Paperclip running; `doctor.sh` | `doctor.sh` all green; a curl to LiteLLM `fast` and `local` works |
| M0.5 | Design system (§8c): tokens, glass component kit, app shell, ⌘K, Simple/Pro mode | `/dev/components` renders in both themes and all states; reduced-transparency fallback works; AA contrast passes; axe clean; Lighthouse >= 90; visual baselines committed |
| M1 | Connections screen + API + first-run wizard (§8b) | Can add/test API keys from UI; CLI cards show installed/logged-in for Claude Code, Codex, Gemini CLI, Grok Build, OpenCode; wizard completes end to end; the model catalog (§6.4) is populated from live provider lists, and provider cards show tagged recommended models |
| M1a | Router backend (§5, §6.4, §9, §13): `services/router` (FastAPI) + hostprobe, connections API, model catalog, LiteLLM reconcile | `doctor.sh` green incl. router; catalog shows live, tagged models for every keyed provider; add/test/remove key via API; CLI detection correct; tests pass |
| M1b | Connections UI + first-run wizard (§8b) + quick-start chips on top of the M1a API | Can add/test API keys from UI; CLI cards show installed/logged-in; provider cards show tagged recommended models; wizard completes end to end |
| M2 | Chat + Router (rules only, no classifier yet) | Manual pick and slash commands work; fallback on 429 verified; decision chip shown |
| M1.5 | Design polish + self-healing (§8b, §8c), built after M2: shell (footer, splash, shortcuts, transitions), chat sidebar and reading column, Settings, motion v2, ambient cursor, one tooltip; idempotent LiteLLM sync, plain-language errors, Status view | Every UI item in §8c below works in both themes; axe clean; Lighthouse ≥ 90; JS ≤ 200 KB per route; CLS < 0.05; LiteLLM restart or a lost deployment resyncs with no user action |
| M3 | Rules UI + Arch-Router classifier | Dry-run tester; ≥ 85% correct on a 50-prompt labelled set in `tests/routing.jsonl`; `best:<capability>` targets resolve via the recommender, the "Why this?" chip shows model + top reasons, and feedback updates `model_stats` |
| M3a | Routing brain (backend first): Arch-Router classifier, recommender scoring, quota guard, generic OpenAI-compatible adapter, long-thread summaries, local-model profiles, auto-private + secret masking | ≥ 85% on ≥ 60 labelled prompts (`services/router/tests/routing.jsonl`); quota guard reroutes before a 429 (test + live demo); a provider added with YAML only (test); summaries work; M1.5 carry-overs fixed |
| M3b | Rules UI: table + form editor over `rules.yaml`, DB overrides and versioning with rollback, dry-run tester; left-sidebar app shell; small-GPU profile (classifier + tasks on CPU); real Gemini limits | Edit a rule in the UI, test a prompt, roll back; history kept; `/chat` first-load JS not larger than before; sidebar clean at 360–1920 px and 125%/150% zoom |
| M4 | Jobs via Paperclip | "Fix tests in repo X" creates a Paperclip issue for the right agent; live status, approve/reject, diff view |
| M4a | Agents & jobs backend: Paperclip adapter, agent registry, job engine, worktrees through hostprobe, budgets | Level 1 job (plan → approve → edit → diff → commit on a branch) proven live with Claude Code, Codex and OpenCode; allowlist and push refusals verified |
| M4b | Jobs page and agent fleet: board, job detail (live log, plan, diff, decisions), Run as job, Agents (hire, pause, edit), Projects and Jobs settings, level-3 sandbox decision | A job started from a chat reply is planned, approved, reviewed and committed on its branch from the portal; axe, Lighthouse ≥ 90 (incl. `/chat`), JS ≤ 200 KB per route |
| M4.5 | Workflow packs (§8a): library, project presets, composer chips, phase routing, artifacts view | OpenSpec propose (free model) → apply (Claude Code) → gstack review (Codex) runs on a sample repo with each phase logged |
| M4.5a | Workflow packs foundation (§8a, ADRs 0018/0019): registry + locks, pack store and installer via hostprobe, per-project pack settings, setup in the job's worktree only (never committed silently), OpenSpec propose → apply → archive in one job, graphify auto-pack (AST pass) with a holdout, Data export warning | OpenSpec and graphify installed from the UI and used by one job each in the playground; nothing written to `~/.claude`/`~/.codex`/`~/.agents` or global npm/pip; no pack file committed |
| M4.5a-2 | Private projects (everything local, including the agent), `opencode-local`, a context window for every local alias, three carry-over fixes | A project marked private refuses every cloud agent and paid overflow, at create and before every run, with a plain reason; `opencode-local` runs a job on the local model with a per-run key limited to one local alias and its state inside the worktree; the UI says plainly that a small local model is a weak agent and the profile caps its autonomy; `jobs-board` baselines no longer drift with the calendar |
| M4.5a-3 | Kernel-enforced LiteLLM-only sandbox for `opencode-local` (network **and** filesystem: no other address, no DNS, no host sockets, no Windows interop, read-only outside the worktree), and the OpenCode npm question closed. Spike-gated: if the stall a sandboxed OpenCode run hit is not found in half a day, no sandbox ships (v1.1). graphify's AI semantic pass moved to v1.1 (2026-11-29) | An `opencode-local` job on a private project runs to a committed diff inside the sandbox; from inside, LiteLLM works and every escape fails (a public IP, Ollama, DNS, `docker.sock`, `systemd-run --user`, a Windows `.exe`, writing outside the worktree, another run's relay); uid unchanged, CapEff 0, relay cleaned up on every outcome; where user namespaces are off, the UI says so plainly |
| M4.5b | Phase routing, proposal cards (artifacts view), composer chips, project presets, and the diff review showing the tests Switchboard ran (not the agent's claim). gstack, Spec Kit, Superpowers, BMAD and the community index moved to v1.1 | An OpenSpec flow runs each phase on its routed agent or model with each phase logged; the diff review shows Switchboard's own test run |
| M5 | Studio (image + video): images local and cloud, video through a paid opt-in | Image via a local model or a cloud route; video only after a paid opt-in with a cost confirm; costs logged |
| M5.5 | Content Studio (§8d): templates, voice profiles, drafts library, media pairing, export; no auto-posting | A LinkedIn post + matching image created, versioned, exported; cost shown under "content" in Metrics; nothing is ever posted for you |
| M6 | Metrics dashboard | All three cost sources merged (deduped, demo excluded); breakdowns by provider/model/agent/rule/intent/project; quota burn-down; budgets with forecast; honest net savings; CSV export |
| M6.5 | Subscription windows: usage-window awareness per subscription CLI, jobs that wait for a reset and resume, named accounts per provider (never rotated), opt-in paid overflow | Windows shown (reported or labelled estimate) on Agents, Status and Metrics; a limit-hit job resumes after the reset and survives restarts; no automatic switch between accounts (test); overflow off by default, confirmed "Paid" before running |
| M2.5 | Attachments + Activity log: files and images in chat (button, drag-and-drop, paste), storage outside the repo, extraction with the secret scan, vision/long-document routing, private attachments stay local, attachments in jobs; Metrics → Activity (before M7) | An image, a PDF and a code file are attached, routed ("needs vision" / "long document" / code rule) and answered; a private image never leaves the machine (test); a job gets its attachments in a git-ignored folder and never commits them; Activity lists every request with filters, search and a safe CSV; axe, Lighthouse ≥ 90, JS ≤ 200 KB per route |
| M6.7 | Local compute optimizer: multi-GPU (NVIDIA + AMD iGPU), GPU/RAM split per loaded model, fit advisor, tuning | **Moved to v1.1** (2026-11-29) |
| M6.8 | Providers: Connections → Add custom provider (OpenAI-compatible incl. local servers, advanced LiteLLM types, declared-not-verified privacy, test, YAML preset export/import, DB overlay; https or http-local only, metadata IPs blocked, LAN only when marked local, never private unless local); Cloudflare / NVIDIA / Ollama Cloud / Antigravity presets | Defined when planned |
| M6.9 | Quiet beta with 5–10 users | **Folded into M7a** (3–5 testers, 2026-11-29) |
| M7 | OSS packaging | One-command setup on a fresh Windows+WSL machine; README with screenshots; MIT; CI lint/tests |
| M7a | Install hardening (Windows/WSL + Linux), portal login, re-verification of every provider, CLI and free limit, `v1.0.0`, 3–5 testers. Mac support and autonomy level 3 (ADR 0010) moved to v1.1 | One-command setup on a fresh Windows+WSL machine and on Linux; the portal needs a login; every provider and limit re-checked; 3–5 testers' installs work |
| M7b | Launch materials: landing page, promo video, demo re-record, README | A GitHub Pages site, a < 60 s promo video, the demo re-recorded, the README true on launch day |

Pre-launch order (reset 2026-11-29; v1.0 ships in December 2026): M4.5a-3 → M4.5b → M5 → M5.5 → M6.8 → M7a → M7b.
Moved to v1.1: graphify's AI semantic pass, gstack and the extra packs, M6.7, autonomy level 3 and its Docker sandbox
(ADR 0010), Mac support. (The 2026-11-22 order was M6.5 → M2.5 → M4.5 → M5.5 → M5 → M6.7 → M6.8 → M6.9 → M7.) There is
no post-launch milestone; new ideas go to the v1.1 list in docs/PROGRESS.md.

## 12. Verify before implementing (do not assume)

- Paperclip REST API endpoints for: create issue, assign agent, read run status/logs, read cost records, approvals. Check the installed version's docs/source.
- Paperclip adapter names and config for Claude Code, Codex, Gemini CLI, Grok Build, OpenCode, Hermes.
- Grok Build: whether headless/automated runs use the SuperGrok subscription or require an xAI API key; Windows/WSL install.
- Codex CLI access on ChatGPT Free at build time.
- Claude Code / Codex permission-mode flag names for autonomy mapping.
- LiteLLM support for xAI image/video in the installed version.
- Current free-tier limits per provider (seed `providers.yaml` from `cheahjs/free-llm-api-resources`, then confirm in each console).
- Anthropic, OpenAI, Google and xAI terms for automated use of subscriptions.
- Install commands, host support and Windows/WSL behaviour for each workflow pack (gstack needs Bun; OpenSpec needs Node ≥ 20.19).

## 13. Security rules (non-negotiable)

1. Bind everything to `localhost` by default; remote access only via authenticated tunnel (e.g. Tailscale) later.
2. Secrets server-side only; never in frontend code, logs or git. `.env` in `.gitignore`.
3. Never copy subscription OAuth tokens between tools.
4. Agents with autonomy ≥ 2 run in a git worktree or container; no access to `~/.ssh`, browser profiles or password stores.
5. Every request is traceable: request id, rule, target, fallbacks, tokens, cost, approvals.
6. Hard budget caps: per request, per day, and for media separately.

## 14. Inspiration (read, don't fork blindly)

- Paperclip — agent control plane (core dependency)
- 9Router / OmniRoute — quota dashboard and fallback-chain UX (skip their subscription-OAuth passthrough)
- Plano + Arch-Router — preference-based routing
- RouteLLM (LMSYS) — strong/weak model routing ideas
- Open WebUI — chat UX patterns
- Hermes Agent — research agent
- OpenSpec, gstack, GitHub Spec Kit, Superpowers, BMAD — workflow packs (§8a)
