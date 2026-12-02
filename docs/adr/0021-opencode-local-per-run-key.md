# 0021. `opencode-local`: a per-run key, a worktree home, a probed model and a capped autonomy

Status: accepted (2026-11-29, M4.5a-2). **Corrected 2026-12-02 (M4.5a-3, [ADR 0022](0022-litellm-only-sandbox.md)):**
the npm conclusion below was wrong. OpenCode does fetch, and the fix is a read-only config folder, not a prepared
home. The process is now kernel-confined where the machine allows it.

## Context
A private project refuses every cloud agent (ADR 0020), so without a local agent it can run nothing at
all. The obvious candidate is OpenCode — already installed, already driven as `opencode-paid` through
LiteLLM — pointed at an Ollama model instead of a paid one.

The question was never whether we *can* wire it, but whether a model that fits a 4 GB card can actually
be an agent. Measured before building any of it (docs/m45a2.md, RTX 3050 4 GB, Ollama 0.40.17,
OpenCode 1.19.6), on one task: add `multiply` beside `add` in a two-file repository, add a test, run it.

- **`qwen2.5-coder:3b` and `qwen2.5-coder:7b` emit no tool calls at all.** Both write the call out as
  text (` ```json {"name": "read_file", …} ``` `) and stop. Confirmed straight through LiteLLM with a
  one-tool request, so this is the model, not the harness.
- **`qwen3:4b-instruct-2507` does drive the tools** — 6 calls in one run (glob, read, write, bash). But
  it put `multiply` in a *new* `src/mathutils.py`, overwrote the existing test with a bare fragment, saw
  "NO TESTS RAN" and reported *"Test coverage added"*. A second run globbed twice, announced it would
  proceed, and changed nothing.
- An agent's own system prompt is about **9,500 tokens** before it reads a file, so the alias it uses
  needs a context window far above the chat default (ADR: see `num_ctx` in config/local-models.yaml).
- A fresh `HOME` makes OpenCode install `@opencode-ai/plugin` and 25 dependencies **from npm** on its
  first run — outbound traffic from a job that is supposed to be private.

## Options
**Ship it at all?** (a) not yet, leaving private projects unable to run anything; (b) only on profiles
above some VRAM threshold we have not measured; (c) **ship it and say plainly what it is** (your choice,
2026-11-28). The blast radius is bounded: work happens in the job's worktree and nothing is committed
without the owner approving a diff.

**How the model is chosen.** (a) reuse `coder`: rejected, the measurement above is exactly why — code
completion and tool calling are different jobs; (b) **a separate `agent` role per profile**.

**How OpenCode gets its credential.** The same three options as ADR 0015, with the same answer: a
per-run LiteLLM key handed over as a file, never in Paperclip's stored config.

**The npm fetch.** (a) leave it and document it; (b) share one prepared `HOME` between jobs; (c) build a
hash-locked prepared home like the pack store (your choice, 2026-11-28) — **not built, because the fetch
it was for does not happen**: with OpenCode's own flags set, two runs inside a sandbox where npm was
unreachable left the job's home empty, where without the flags 26 packages appear. Both reached the model
call, which is after plugins load, so that is where an install would have shown; neither *finished*, so
the evidence is strong rather than conclusive. Revisited in M4.5a-3, which is where the sandbox ships.

> **Correction (2026-12-02, M4.5a-3).** That evidence was measured only *inside* a sandbox, where nothing could be
> fetched. The real, unsandboxed jobs 21 and 22 left `@opencode-ai/plugin` plus 26 packages (64 MB), a 111 MB npm
> cache and a downloaded `rg` in their worktree homes. OpenCode runs its plugin install for every config folder
> whatever the flags say, and skips it only when the folder isn't writable. So the fetch was real. The fix is
> **one read-only folder** (`--lock-dir`, with or without the sandbox) and **one hash-locked binary**: ripgrep,
> as a tool pack in the pack store. The prepared home of option (c) was never needed. Details: docs/m45a3.md.

## Decision
- `config/agents.yaml` gains `opencode-local`: `local: true`, OpenCode through LiteLLM on the
  **`local-agent`** alias, never in an automatic chain, hireable. The loader refuses `local: true`
  unless that alias is served entirely by local providers with no fallbacks (ADR 0020).
- `config/local-models.yaml` gains an **`agent`** model per profile (the qwen3 instruct family by
  default), separate from `coder`, and **`agent_max_autonomy`** — 1 on `small`, so the owner approves a
  plan and then a diff. `num_ctx_aliases` gives `local-agent` 32,768 tokens.
- **A tool-call probe** (`app/tool_probe.py`) asks the model to use one tool, on hire and whenever the
  profile changes. A model that answers with text makes the agent unavailable *with that reason*; an
  empty answer counts as unknown rather than a failure, because changing `num_ctx` makes Ollama load the
  model again and the first call can come back empty.
- **Per-run key**, exactly ADR 0015's mechanism with no budget (a local model spends nothing): one
  alias, short-lived, written by hostprobe to a 600 file, read by OpenCode as `{file:…}`, revoked on
  every outcome, swept after a crash. What it buys is the *model* limit — the running agent can reach
  that one local alias and nothing else, even if its config were edited.
- **Its state stays in the job's copy**: `HOME` and the XDG folders point into the worktree's git-ignored
  `.switchboard/home`, like the pack wrappers (ADR 0018).
- **Nothing of OpenCode's own reaches out**: sharing disabled, update check off, models.dev fetch off,
  LSP downloads off, npm plugin install off, and the owner's own skills never read. Every name was read
  out of the installed binary. *(Corrected in M4.5a-3: the flags don't stop the plugin install or the ripgrep
  download. A read-only config folder and the ripgrep tool pack do.)*
- **The UI says what this is** — on the hire card, the fleet card and the New-job preview.

## Consequences
- A private project can run jobs today, on a weak agent, with the owner in the loop at every step.
- What is enforced here is the *model* (by the key) and OpenCode's own reaching-out (by its flags). The
  process still has the machine's ordinary network: the kernel-enforced version, where LiteLLM is the
  only routable address, is M4.5a-3. *(Shipped: ADR 0022.)*
- The probe costs one small local call on hire and on a profile change.
- A profile with no `agent` model serves no `local-agent` alias, and the agent says so rather than
  failing at run time.
- `agent_max_autonomy` is config, not a hard-coded VRAM rule, so a bigger machine raises it by editing
  a profile.
