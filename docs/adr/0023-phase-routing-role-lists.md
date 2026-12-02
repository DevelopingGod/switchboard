# 0023. Phase routing: ordered role lists in config/packs.yaml, resolved at the start of every step

Status: accepted (2026-12-02, M4.5b)

## Context
M4.5a ran OpenSpec's propose → apply → archive as one job, but every step ran on the agent chosen when the job
started. SPEC §8a.4 wanted each phase on its own agent or model, written as `pack_routes` in `rules.yaml` with
`model:` and `agent:` targets.

Two facts shape the choice:

- **A phase needs file access.** Propose writes `openspec/changes/<name>/`, apply edits code, archive moves folders.
  A plain model call through LiteLLM can't do any of that, so only **agents** can run a phase. `model:` targets
  don't fit.
- **The router already checks agents.** `agent_check` covers the private rule, availability, accounts and caps.
  `subscriptions.guard` covers usage windows. Phase routing should reuse those checks, not add a second set.

## Options
**Where the routes live.**
- (a) **`rules.yaml` `pack_routes`**, as SPEC says. The Rules UI, its versions and its dry-run tester all deal with
  chat targets (models). They would need a second kind of target and a second resolver, for no gain.
- (b) **`config/packs.yaml`**, next to the other pack settings. **Chosen.**

**What a route names.**
- (a) One agent per phase, with optional fallbacks.
- (b) **A role (`planner`, `coder`, `cheapest`), which is an ordered list of agents.** **Chosen** (your choice,
  2026-12-02). One list serves every flow that needs that role, and the order says what to try next.

**Where you change it.**
- (a) Per job, in the New job dialog.
- (b) **Per project, in Settings → Projects.** **Chosen** (your choice). Each step is "Auto" (the role list) or one
  pinned agent. A job never asks.

**When the agent is picked.**
- (a) Once, when the job is created.
- (b) **At the start of every step.** **Chosen.** Usage windows and availability change during a long job. A step
  that starts later should see the state at that moment.

## Decision
- `config/packs.yaml`:

  ```yaml
  roles:
    planner:  [claude-code, codex, opencode]
    coder:    [codex, claude-code, opencode]
    cheapest: [opencode, codex, claude-code]
  phase_routes:
    openspec.change: { propose: planner, apply: coder, archive: cheapest }
  ```

  Agent ids are checked against the registry when the file loads; an unknown id fails the load with a plain
  message. `opencode-local` and `opencode-paid` never appear automatically, as before.
- **A project setting**: `projects.packs.openspec.routes = {propose: "auto" | "<agent id>", …}`, stored in the
  existing JSONB, so no migration is needed. The router validates it: the agent exists, is one of the project's pack
  hosts, and is local when the project is private.
  - The settings API returns `choices` for each step: agents that aren't paid, can run, have their host in the
    pack's hosts, and are local when the project is private.
- **Resolution** (`packs.phase_candidates`, `jobs._route_phase`), at every step of a flow job:
  1. The candidates are the pinned agent, or the role's list in order. A private project keeps only local agents.
  2. Each candidate goes through `agent_check` and the quota guard, and the first that passes runs the step.
  3. If every candidate is blocked by a usage window, the job waits for the reset, as in M6.5. If every candidate
     fails for another reason, the job fails with each agent's reason.
  4. Event `phase_routed` records `{step, agent, role, source, order, skipped: [{agent, reason}]}`.
- **"Why this?"** on the job page and in the New job preview is built from that event. It names the role list in
  its order and what happened down it, for example: "coder: Codex → Claude Code → OpenCode; Codex skipped
  (Codex's 5-hour window is at 91%), Claude Code was available. Set in config/packs.yaml (roles.coder)." That makes
  it clear what to reorder.
- **Handing off between agents.** A new agent has no session memory of the step before. After propose, the router
  reads the change folder's name into `job.packs.change`. The apply and archive task text names it through
  `{change_dir}`.
- **Pack setup covers every step's host up front**, so `openspec init --tools` installs the skills for later steps'
  agents too.

## Consequences
- **A deviation from SPEC §8a.4**: the routes live in `config/packs.yaml`, not `rules.yaml`, and target agents only.
  SPEC §8a records this.
- A phase can't be routed to a bare model. That is correct for OpenSpec. A future pack with a text-only phase (a
  review that reads a diff and writes a comment) would need a model target. That would be a new pack field, not a
  change to this design.
- **Changing an order is a config edit, not a code change.** A new flow is a `phase_routes` line.
- Each step can wait on a different agent's window. The job page shows which step is waiting and why.
- SPEC §8a.5's "request changes" loop on the proposal card (re-run propose with your note) isn't built. Approve and
  reject stay the gate's buttons. This is listed as a carry-over.
