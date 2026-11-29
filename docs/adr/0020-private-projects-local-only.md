# 0020. Private projects: a column on the project, enforced in one place, and live cloud jobs ended

Status: accepted (2026-11-28, M4.5a-2)

## Context
SPEC §7.1.2 and §13 already make "private ⇒ local only" a hard rule for chat (M2/M3a): the `private` rule
cannot be removed or changed, and a private thread never leaves the machine. Projects had no such rule, so a
repository the owner considers private could be handed to Claude Code, Codex or paid overflow, all of which
send the code to a vendor.

A project switch is harder than a chat toggle in three ways. A job is long-lived, so the project can become
private *between* two runs of one job. A job has a chain, so the first agent being local says nothing about
the fallback. And a workflow pack runs one agent per step, so a cloud host would leak at that step.

Verified before building (2026-11-28, this machine):
- Every run launch already funnels through `jobs._maybe_start` (a job returns to `queued` between levels,
  between flow steps, after a rejection and after a usage reset), so one gate there covers them all.
- `jobs.agent_check` was already the single rule set shared by the preview, the create check and the
  fallback choice — the reason the preview can promise what will happen.
- `app.agents._apply` lets a stored fleet row replace an agent's `model`. `fleet.hire`/`edit` only accept a
  model from the template's `models`, but the merge itself did not check, so a row that reached the table
  another way could have pointed a "local" agent at a cloud alias.
- LiteLLM's cross-alias fallbacks live in `config/litellm.yaml` `router_settings.fallbacks`; today no
  `local*` alias has one, and no `local*` alias has a quota-guard stand-in in `providers.yaml` `equivalent:`.

## Options
**Where the flag lives**
1. A key inside the existing `projects.packs` JSONB: no migration, but untyped, unqueryable and easy to
   mistype into silence.
2. **A real `projects.private` boolean column** (your choice): a typo is a load error, not a privacy leak,
   and the impact query can filter on it.

**Where it is enforced**
1. In the UI, by hiding cloud agents: a request made by hand or by an older client still runs.
2. **In the router, at `agent_check`, with the whole `Project` passed instead of its id** (your choice), so
   a call site cannot forget the rule — plus the explicit refusals the preview, create, reroute and paid
   paths need to give a reason.
3. In LiteLLM, by giving private jobs a key limited to local aliases: necessary for the model layer (ADR
   0021) but it cannot stop a *subscription CLI*, which does not go through LiteLLM at all.

**What happens to jobs already running when the switch goes on**
1. Leave them: the owner turns Private on and work keeps going to the cloud for another 20 minutes.
2. Stop them silently: surprising, and loses work without asking.
3. **List them, ask, then end them** (your choice).

## Decision
- `projects.private` (migration 0013), off for every existing project. `PUT /projects/{id}/private`.
- An agent may work in a private project only when `config/agents.yaml` says `local: true`. The loader
  refuses that claim unless the agent's `model` is a LiteLLM alias whose **every** deployment comes from a
  provider with `privacy: local` and which `config/litellm.yaml` gives no fallbacks; `model` naming a
  deployment directly (`ollama/qwen3:4b`) is refused too, so the local-model profile stays in charge.
  `_apply` drops a non-local model from a stored fleet row, so the promise survives a hand-edited database.
- One sentence, everywhere: **"Private project — choose a local agent"**, or, when the fleet has no local
  agent at all, **"Private project — no local agent is available. Hire one on Agents, or set up a local
  model in Settings → Local models."** Paid overflow says why it is off rather than "overflow is off".
- `agent_check` takes the `Project`, checks privacy first, and runs **before every run launch** — each
  level, each flow step, each retry, each resume after a usage reset — not only at create. A job whose
  project became private mid-flight stops at the next launch and is handed back with
  "Project became private", keeping its diff reviewable.
- Refusals: the preview (as its `problem` and per-agent reason), create (**the whole chain**, because a
  cloud fallback would leave the machine later), reroute, paid overflow (create, preview and
  "Use paid overflow"), and `packs.check_flow` for a workflow step.
- Turning Private on returns the live cloud jobs first (`GET /projects/{id}/private-impact`, and a 409
  `private_affects_jobs` with the list if `confirm` is missing). On confirm: a running job is stopped like
  any stopped job, anything queued or waiting is handed back to you. Turning Private off does not restart
  them. Every move is a `job_events` row. **Only jobs that would run without the owner doing anything**
  (queued, running, waiting for a reset) are listed: one already stopped at a gate cannot run until it is
  approved, and the check before every run launch refuses it then — listing it here would mean "ending" a
  job that has already stopped, and the question would come back every time the switch was used.
- A private project's jobs are recorded with `requests.private = true`, so Activity and Metrics label them
  "Private project" instead of showing the job's name, and a title search never matches them — the same
  treatment a private chat already gets.

## Consequences
- Private is useless without a local agent, which is why `opencode-local` lands with it (ADR 0021) and why
  the no-local-agent message names both places that fix it.
- A job the switch stopped loses its worktree, like any stopped job; its branch and its commits stay.
- The rule is about **where the model runs**, not about what the agent can reach. A local agent still has a
  network: what is actually closed off is listed in ADR 0021, and the kernel-enforced version is M4.5a-3.
- `agent_check`'s signature changed from `project_id` to `Project`. That is the point: the type makes the
  rule unforgettable at new call sites.
