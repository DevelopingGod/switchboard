<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/hero-dusk.svg">
    <img src="docs/media/hero-day.svg" alt="Switchboard: one calm portal for every AI. Free tiers, subscriptions and local models, routed for you." width="100%">
  </picture>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/github/license/DevelopingGod/switchboard?style=flat-square&color=8b8fe8" alt="License: MIT"></a>
  <a href="VERSION"><img src="https://img.shields.io/badge/version-0.14.0-8b8fe8?style=flat-square" alt="Version 0.14.0"></a>
  <a href="https://github.com/DevelopingGod/switchboard/stargazers"><img src="https://img.shields.io/github/stars/DevelopingGod/switchboard?style=flat-square&color=8b8fe8" alt="GitHub stars"></a>
  <img src="https://img.shields.io/badge/runs_on-Windows_%2B_WSL2-8b8fe8?style=flat-square" alt="Runs on Windows with WSL2 today; Linux coming in M7a, macOS in v1.1">
</p>

<p align="center">
  <a href="docs/media/demo.mp4"><img src="docs/media/demo.gif" alt="Demo, about 80 seconds: ask a question on Home and get a real reply; open Why this? to see which model answered and why; start a private chat that a local model answers at once; look at Connections, where keys show only as dots; try a message in the Rules tester; then, on sample data, approve a job's plan, review its changes per file and approve them, and open the Agents page and the Hire agent dialog." width="860"></a>
  <br>
  <sub>Real replies, recorded on a separate demo profile, in real time; the jobs and Metrics parts use labelled sample data. <a href="docs/media/demo.mp4">Watch the MP4</a> · <a href="docs/recording-the-demo.md">how it was recorded</a></sub>
</p>

> **Status: early, and honest about it.** Chat, routing, the Rules editor, Connections and agent jobs (agents that
> plan and edit a copy of your repo while you approve each step), a Metrics dashboard and Studio images work today;
> Studio video is not built yet. Those are marked *coming in Mx* below. Developed and tested on one Windows 11 + WSL2
> machine, so expect rough edges.

## Why Switchboard

- **The problem.** You have a handful of free tiers, a subscription or two and a small local model. Each lives in
  a different tab with different limits, and you spend your day deciding which to use and hitting rate limits.
- **The fix.** One local portal in front of all of them. Ask once; Switchboard picks the model, or you pick by hand.
  A quota guard moves on *before* a free limit runs out, and fallbacks catch the rest.
- **The difference.** *Transparent*: every reply has a **Why this?**. Simple mode gives a plain reason (which model answered, why, and the price); Pro mode gives the full breakdown (the rule, the score, the runner-up and what was skipped and why).
  *Free first*: free tiers are used before anything paid, and paid models need your say-so. *Private by design*:
  **Private** chats and anything that looks sensitive or like a pasted secret stay on your machine, enforced in code and tested.

## How a message is routed

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/routing-dusk.svg">
    <img src="docs/media/routing-day.svg" alt="Animated diagram: a message dot travels from your message through the classifier, the rules and the quota guard to a model. In a second pass the quota guard sees about 80 percent of a free limit used, or a rate limit, and the dot goes to the fallback instead. Agents and jobs are a dashed side path: a job only starts when you confirm Run as job." width="100%">
  </picture>
</p>

<details>
<summary>Text version of the diagram</summary>

```mermaid
flowchart LR
  M["Your message<br/>or a /slash command"] --> C["Classifier<br/>Arch-Router, on-device"]
  C --> R["Rules<br/>private stays local"]
  R --> Q["Quota guard<br/>reroutes at 80% used"]
  Q -->|"limit has room"| P["Model<br/>Groq, Gemini, local, ..."]
  Q -->|"80% used or 429"| F["Fallback<br/>next model in the rule"]
  R -.->|"Run as job, when you confirm"| A["Agent or job"]
```

A manual pick or a slash command skips the classifier. Every hop is logged, and **Why this?** shows the rule,
the score and what was skipped and why.

</details>

## Quickstart

Four steps. Open one at a time; each ends with a link to the next.

<details open>
<summary><b>1. Install</b></summary>

<details open>
<summary>Windows 11 + WSL2 (supported today)</summary>

You need: **WSL2 with Ubuntu 24.04** (systemd on), **Docker Desktop** with WSL integration, and **Ollama for
Windows** running. A GPU is optional: setup detects your VRAM and picks a local-model size (none, small, medium
or large). Clone into the WSL filesystem (`~`), not `/mnt/c`. In an Ubuntu terminal:

```bash
git clone https://github.com/DevelopingGod/switchboard.git ~/switchboard
```

```bash
cd ~/switchboard && scripts/setup-wsl.sh
```

```bash
scripts/doctor.sh
```

`setup-wsl.sh` installs Node (nvm), generates your secrets, starts Postgres, LiteLLM and the router in Docker, and
is safe to re-run. `doctor.sh` prints green/yellow/red for each piece and one fix per red. Then start the portal,
which listens on `127.0.0.1` only:

```bash
cd apps/portal && npm install && npm run build && npm start
```

Run these in a **new** Ubuntu terminal so the Linux Node from nvm comes first on `PATH` (a Windows Node can win and break `npm install`; the fix is in [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)). Then open <http://127.0.0.1:3000>.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-wizard-goals-dusk.webp">
    <img src="docs/media/shot-wizard-goals-day.webp" alt="The first-run wizard asks what you want to do (chat, writing, code, research, images, video, private) so it only asks for the providers you need." width="720">
  </picture>
</p>

</details>

<details>
<summary>Linux (coming in M7a) and macOS (v1.1)</summary>

One-command setup for Linux is planned for M7a, and macOS for v1.1 (see the [roadmap](#roadmap)). The pieces are
cross-platform (Docker, Node, Python), but nothing outside Windows + WSL2 has been tried, so we don't claim it.

</details>

[Next: 2. Connect ↓](#connect)

</details>

<a id="connect"></a>

<details>
<summary><b>2. Connect</b> (paste a free key, or install a CLI)</summary>

The first-run wizard asks for your name and goals, then only the providers those goals need. Paste an API key and
press **Test**: it is checked against the provider before it is stored, then kept encrypted on your machine (the
UI only ever shows the last four characters). Start with a free one such as Groq or Google AI Studio. Each card
shows its free limits and whether the provider may train on your data. Agent CLIs (Claude Code, Codex, Gemini
CLI, Grok Build, OpenCode) can be installed from the same screen: you read the exact commands first and confirm, and
nothing runs with `sudo`. They are installed and login-checked today, and Claude Code, Codex and OpenCode run agent
jobs.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-wizard-connect-dusk.webp">
    <img src="docs/media/shot-wizard-connect-day.webp" alt="Wizard step three: provider cards for the services your goals need, each with a key field, a Test button, free limits and a privacy label." width="720">
  </picture>
</p>

[Next: 3. Chat ↓](#chat)

</details>

<a id="chat"></a>

<details>
<summary><b>3. Chat</b></summary>

Leave **Target** on *Auto* and ask something. Click the route chip (**Why this?**) to see which model answered and
why. Type `/code`, `/research`, `/bulk` or `/private` to steer a single message, or flip the **Private** switch
to keep a whole chat on your machine. Private replies come from a local model that answers at once; press
**Think harder** for one message when it needs a slower model that reasons first. Attach images, PDFs, text or code
with the paperclip, by dropping them on the box, or by pasting a screenshot: the box shows roughly how many tokens
they will cost, a message with an image goes to a model that can read images, and a private image is read only by a
local model (or you are told none is set up). Press <kbd>Ctrl</kbd>/<kbd>⌘</kbd> + <kbd>K</kbd> anywhere to search.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-chat-why-dusk.webp">
    <img src="docs/media/shot-chat-why-day.webp" alt="A chat where a reply carries a route chip; the Why this route popover names the model, the plain-language reason (the first choice was busy, so this one answered) and the cost (free)." width="720">
  </picture>
</p>

[Next: 4. Jobs ↓](#jobs)

</details>

<a id="jobs"></a>

<details>
<summary><b>4. Jobs</b></summary>

Add a repository in **Settings → Projects** (for example `~/code/myrepo`; never the Switchboard folder). Then ask
for code work in chat, for example "add a function and its tests", and press **Run as job** under the reply, or
press **New job** on the Jobs page. Pick the project, the agents in order (Claude Code, Codex or OpenCode; the next one
only steps in if the first can't start), the autonomy level and a budget, and read **What will happen** before
anything starts.

The agent works on a copy of the repo (a git worktree) on its own branch: it writes a plan, you approve it, it edits
the copy, and you review the changes file by file. Approving commits them on `switchboard/job-<n>`. **Nothing is
pushed**: the job page gives you the branch name and the `git` commands to review and merge it yourself. Jobs run
through [Paperclip](https://github.com/paperclipai/paperclip); a job that waits for you longer than a day (Settings →
Jobs) is stopped. Level 3 ("Full auto") stays off until its sandbox lands (v1.1).

**Workflow packs** (Connections → Workflow packs) add a method on top: with [OpenSpec](https://openspec.dev) turned on
for a project, a job can run **propose → apply → archive**, and you review each step before the next. A pack's
program is installed once from a pinned, hashed lock (you read the exact package, version, hash and commands first);
its files go only into the job's copy of your repo, never into `~/.claude` or `~/.codex`, and are never committed
unless you tick them. [graphify](https://graphify.com) builds a local code graph for agent jobs on large projects and
turns itself off where Metrics shows it doesn't save tokens (its AI pass is coming in v1.1).

**Each OpenSpec step runs on its own agent.**
- By default, propose goes to the best planner, apply to a coder, and archive to the cheapest. Each is an ordered
  list in `config/packs.yaml`, and each step can be pinned to one agent in Settings → Projects.
- The choice is made at the start of each step, with the usual private, usage-window and cap checks.
- **Why this?** on the job page names the list in its order and why any agent was skipped.
- At the propose gate you read the proposal as a **card** (why, what changes, the tasks as a checklist, the specs)
  before approving the next step.
- In chat, **Propose a change** turns what you typed into a New job preview with the OpenSpec workflow chosen.

**Switchboard runs your tests itself**, rather than taking the agent's word.
- After the agent's last step, it runs the project's test command (suggested from the repo, confirmed by you). The
  run happens in a throwaway copy of the job's work, locked down with no network (unless you allow it) and with
  nothing installed.
- The diff review shows the real result next to what the agent said and highlights a mismatch. It never approves or
  rejects for you.
- If the agent changed a dependency file, the review says the run couldn't install it, instead of showing a bare
  failure.

**Private projects** (Settings → Projects) go one step further: mark a repository private and everything for it stays
on this machine. The router refuses every cloud agent and paid overflow before each run, not only when the job is
created, so a project you make private while a job is running stops it and hands the work back to you. The agent for
those jobs is **`opencode-local`**: OpenCode driven by a model on your own GPU, through a per-run key that reaches
that one local model and nothing else, with its config and session data inside the job's copy rather than your home
folder. Small local models are weak agents and Switchboard says so: the model is checked for real tool calls before
the agent is offered, and on a small GPU its autonomy is capped so you approve a plan and a diff before anything is
committed.

Its jobs are also **locked down by the kernel** where Linux allows it (unprivileged user namespaces): the only thing
a job can reach is your model gateway, and only for model calls signed with that run's key. It can't reach any other
address, do DNS lookups, use Docker or other programs' sockets, or run Windows programs, and only the job's copy of
the project is writable. It can still *read* your files; they just can't leave the machine. Its file search
(ripgrep) is a hash-locked tool pack you install once, so jobs download nothing. Status and `scripts/doctor.sh` say
whether the lock-down is on, and why not if it isn't.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-job-run-dusk.webp">
    <img src="docs/media/shot-job-run-day.webp" alt="The New job dialog after Review: a numbered list of what will happen, from making a copy of the project on a new branch, through the plan you approve and the changes you review, to the budget and the note that nothing is pushed." width="720">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-job-diff-dusk.webp">
    <img src="docs/media/shot-job-diff-day.webp" alt="A job waiting for review. A Tests panel with a warning border: Apply said All 6 tests pass after the rename, Switchboard ran python3 -m unittest: failed, 1 failed, 5 passed of 6, the sentence The agent's words don't match Switchboard's run, ran in a locked-down copy with no network, and a Run tests again button. A side panel shows the agent, autonomy, branch and budget used." width="720">
  </picture>
</p>

</details>

## Feature tour

Everything below ships today. Screenshots use fixture data (no real keys, chats or names) and follow your light/dark theme.

<table>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-home-dusk.webp">
        <img src="docs/media/shot-home-day.webp" alt="Home: a greeting, one message box with a target picker, autonomy dial and Private switch, and four quick-start chips.">
      </picture>
      <br><sub><b>One box for everything.</b> Quick starts, a target picker, an autonomy dial and a Private switch.</sub>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-chat-why-dusk.webp">
        <img src="docs/media/shot-chat-why-day.webp" alt="A reply with the Why this route popover open, showing the model, the reason and the cost.">
      </picture>
      <br><sub><b>Why this?</b> Every reply says which model answered and why, including what was skipped (Pro mode shows the scores).</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-chat-private-dusk.webp">
        <img src="docs/media/shot-chat-private-day.webp" alt="A private chat answered at once by a local Ollama model, with a note that it stays on this computer and a Think harder button next to the Private switch.">
      </picture>
      <br><sub><b>Private chats stay local.</b> Only local models, no cloud fallback. Fast by default; Think harder when you need it.</sub>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-connections-dusk.webp">
        <img src="docs/media/shot-connections-day.webp" alt="Connections: API-key provider cards with status, free limits, privacy labels and recommended models.">
      </picture>
      <br><sub><b>Connections.</b> Add and test keys, see free limits and privacy labels, and get recommended models per provider.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-rules-dusk.webp">
        <img src="docs/media/shot-rules-day.webp" alt="Routing rules: presets (Free only, Balanced, Best quality) and a tester that shows where a message would go without sending it.">
      </picture>
      <br><sub><b>Rules you can read and test.</b> Presets in Simple mode; a full rule editor with history and rollback in Pro. Dry-run any message first.</sub>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-wizard-goals-dusk.webp">
        <img src="docs/media/shot-wizard-goals-day.webp" alt="The first-run wizard asking what you want to do, so it only asks for the providers you need.">
      </picture>
      <br><sub><b>A guided first run.</b> Skippable, resumable, and it only asks for the providers your goals need.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-chat-attach-dusk.webp">
        <img src="docs/media/shot-chat-attach-day.webp" alt="A chat message with an attached bar chart shown as a thumbnail and a PDF as a download chip; the reply, from a Google AI Studio model that can read images, describes the chart.">
      </picture>
      <br><sub><b>Files and images.</b> Attach, drop or paste. Images go to a model that can read them; private images stay on your computer; files never run.</sub>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-activity-dusk.webp">
        <img src="docs/media/shot-activity-day.webp" alt="Metrics, Activity: a searchable list of every request with its title (private chats show Private chat), kind, provider and model, value, latency and status, with filters and a Download CSV button.">
      </picture>
      <br><sub><b>Activity.</b> Every request in one list: chats, jobs, titles and model tests. Search titles, filter, open "Why this?", export CSV.</sub>
    </td>
  </tr>
</table>

<table>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-jobs-board-dusk.webp">
        <img src="docs/media/shot-jobs-board-day.webp" alt="The Jobs board: status tabs with counts (Needs you, Running, Queued, Done, Failed, Stopped), filters by agent and project, and job rows with agent, project, autonomy and cost.">
      </picture>
      <br><sub><b>Jobs.</b> Agents work on a copy of your repo on their own branch; you approve the plan and review every change. Nothing is pushed.</sub>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-agents-dusk.webp">
        <img src="docs/media/shot-agents-day.webp" alt="The Agents page: one card per agent with its status, current job, success rate, a monthly budget dial (No cap when none is set), today's spend, the subscription's usage window such as 70% of this 5-hour window, reported by the CLI, and Pause, Edit and Hire agent buttons.">
      </picture>
      <br><sub><b>Your agent fleet.</b> Hire agents from Claude Code, Codex or OpenCode with a role, model, budget, account and allowed projects; see each subscription's usage window.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-job-plan-dusk.webp">
        <img src="docs/media/shot-job-plan-day.webp" alt="A job waiting for plan approval: the plan as a numbered list, Approve plan and Reject buttons with an optional note, and the deadline after which the job stops.">
      </picture>
      <br><sub><b>Plan first.</b> At the default level the agent changes nothing until you approve its plan.</sub>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-job-diff-dusk.webp">
        <img src="docs/media/shot-job-diff-day.webp" alt="A job's review: the agent said all tests pass, Switchboard's own run of python3 -m unittest failed 1 of 6, highlighted with a warning border and a sentence saying the two don't match.">
      </picture>
      <br><sub><b>Review every change, with the real test result.</b> Switchboard runs the tests itself in a locked-down copy and shows the result next to the agent's claim. Per-file diffs, the live log, cost, and the branch with plain merge instructions.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-job-waiting-dusk.webp">
        <img src="docs/media/shot-job-waiting-day.webp" alt="A job that hit its Claude usage limit, waiting for the reset: Resumes at 02:20 PM, with Run on another agent, Use paid overflow and Cancel job buttons.">
      </picture>
      <br><sub><b>Limits don't lose work.</b> A job that hits a subscription limit waits for the reset and carries on in the same copy. Or run it on another provider, or opt in to paid overflow.</sub>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-accounts-dusk.webp">
        <img src="docs/media/shot-accounts-day.webp" alt="Settings, Accounts: the default Claude login and a second account named work for a company Team seat, each with its folder and login state, and a form to add another.">
      </picture>
      <br><sub><b>Separate accounts, never rotated.</b> Keep a personal plan and a company seat apart, per project or agent. Each usage window is shown, reported by the CLI or labelled as an estimate.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-packs-dusk.webp">
        <img src="docs/media/shot-packs-day.webp" alt="Connections, Workflow packs: graphify (verified, installed, an update available, automatic for large projects), gstack (unverified, can't be installed because it only installs into your home folder) and OpenSpec (verified, installed, workflow Propose, Apply, Archive), each with Check files and Remove.">
      </picture>
      <br><sub><b>Workflow packs.</b> OpenSpec's propose → apply → archive as one job, and graphify's code graph. Pinned and hashed, set up only in the job's copy, never committed unless you tick it.</sub>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-projects-dusk.webp">
        <img src="docs/media/shot-projects-day.webp" alt="Settings, Projects: the mathutils project with its job copies, a Private project switch (off), the Claude account choice, and a Tests section with the test command python3 -m unittest and a Tests may use the network switch, off, saying tests run with no network.">
      </picture>
      <br><sub><b>Private projects and tests.</b> One switch and nothing about that repository leaves your machine. Below it, the test command Switchboard runs itself after every job, with the network off unless you allow it.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-job-proposal-dusk.webp">
        <img src="docs/media/shot-job-proposal-day.webp" alt="An OpenSpec job at the Review this step gate: Claude Code finished Propose, step 1 of 3, and the proposal card add-multiply shows Why, What Changes as a list, Tasks 2 of 3 done with a progress bar and checkboxes, and a collapsed spec file.">
      </picture>
      <br><sub><b>Proposal cards.</b> Read an OpenSpec proposal as a card at the propose gate, then approve the next step. Each step runs on its own agent, and Why this? says why.</sub>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-chat-chip-dusk.webp">
        <img src="docs/media/shot-chat-chip-day.webp" alt="The chat composer with the message Add a function power(a, b) to mathutils, with tests, and a Propose a change chip in the corner of the message box.">
      </picture>
      <br><sub><b>Propose a change from chat.</b> The chip turns what you typed into a New job preview with the OpenSpec workflow chosen. Nothing starts until you confirm.</sub>
    </td>
  </tr>
</table>

<table>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-metrics-dusk.webp">
        <img src="docs/media/shot-metrics-day.webp" alt="Metrics in Simple mode: Today, 7 days and 30 days; five numbers (spent, value at API prices, net saved after subscriptions, requests, jobs done), short insights such as Groq handled 62% of your chats for free, and a spend and value bar chart.">
      </picture>
      <br><sub><b>Metrics.</b> Chat, agent jobs and every LiteLLM call in one place, counted once. Net saved is after your subscription fees, never just list price.</sub>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-metrics-pro-dusk.webp">
        <img src="docs/media/shot-metrics-pro-day.webp" alt="Metrics in Pro mode: free quota dials per provider with reset times, budget dials with a forecast such as at this rate you'll reach it today 12:30, and a feedback-by-model table.">
      </picture>
      <br><sub><b>Pro view.</b> Breakdowns by provider, model, agent, rule, intent and project; errors, latency, quotas and budget forecasts. Every chart has a table view and CSV export.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/media/shot-studio-dusk.webp">
        <img src="docs/media/shot-studio-day.webp" alt="Studio: models grouped as Free, On this computer and Paid, each with a licence chip; unconnected paid models say why; above Generate, the plan says FLUX.1 schnell is free and uses about 173 of today's 9,654 free neurons, with Why this? open listing the skipped models.">
      </picture>
      <br><sub><b>Studio images.</b> See who will make it and what it costs, or how much of today's free amount it uses, before you press Generate. Free first, then your GPU, then paid only if you turn it on.</sub>
    </td>
    <td width="50%" valign="top">
      <b>Images, honestly labelled.</b>
      <ul>
        <li><b>Free:</b> Cloudflare Workers AI (FLUX.1 schnell, 10,000 neurons a day).</li>
        <li><b>On your GPU:</b> FLUX.2 klein 4B through stable-diffusion.cpp's official Windows build, installed from Settings with every file's size and licence shown. It runs only while making an image. Linux: Windows only for now.</li>
        <li><b>Paid:</b> xAI Grok Imagine, off until you allow it, with per-image and daily caps enforced by the router.</li>
        <li><b>Private:</b> a private prompt, or one with a secret in it, is made only on your computer.</li>
        <li>A prompt policy runs before every model, and a gallery keeps what you made.</li>
      </ul>
    </td>
  </tr>
</table>

Also shipping: a quota guard with footer and Status readouts, long-thread summaries, a model catalog with recommended
models, thread search, pinning and export, self-healing sync with plain-language errors, Simple and Pro modes,
Day and Dusk themes, and local-model profiles matched to your GPU.

## Privacy and security

- **Local by default.** The portal, router and gateway bind to `127.0.0.1`, and `doctor.sh` goes red if the portal listens on any other interface.
- **Keys stay server-side.** Provider keys are encrypted in your own database and never sent to the browser or logged
  (only the last four characters are shown). A test builds the portal with a sentinel token and fails if it appears in client code.
- **Private means private.** A private chat can only use local models; there is no cloud fallback, and a test
  captures every outgoing call to prove it. Messages that look sensitive (health, finance, legal, personal) are kept local with a one-click override,
  and pasted secrets always stay local and are masked in everything stored.
- **No subscription token passthrough.** Subscriptions are used only through each vendor's own official CLI.
  Switchboard never extracts a login and hands it to another tool, because that risks your account.
- **Agents are fenced in.** Jobs run only in folders you add to the Projects allowlist (never the Switchboard repo
  itself), in their own git worktree on a new branch, never on your checked-out branch. Nothing is pushed: each agent's
  permissions, a sandbox without network (Codex, and the local agent's kernel lock-down) and a git setting in its
  environment all block it. Agents get no
  Switchboard keys, no SSH agent and no GitHub login, and every job has a budget, a turn cap and time limits.
  Switchboard and Paperclip never copy, read, move or write a CLI's login files.
- **Never `sudo`.** Installers are pinned, downloaded to a file, hashed and shown to you before they run.
- **Known limit: the portal has no login yet.** Anyone who can reach port 3000 has full access, which is why it
  listens on loopback only. **Don't expose it to a network** until login lands (M7a). Paperclip, which runs the agents,
  has no login either in its local mode: doctor and Status check that it listens on `127.0.0.1` only.
- Some free tiers (for example Gemini's) may train on your prompts. Each provider card says so; use **Private** for anything you wouldn't send them.

## How it compares

*As of 2026-11-19, from each project's public docs and listings. We have not run them side by side, so cells say
"not stated" where we could not confirm. These are different tools for different jobs; several pair well with Switchboard.*

| | What it is | Routes across providers automatically | Explains each routing choice | Subscription logins | License |
|---|---|---|---|---|---|
| **Switchboard** | Chat portal + router for free tiers, subscriptions and local models | Yes: rules, an on-device classifier and a quota guard | Yes ("Why this?") | Official vendor CLIs only (used for agent jobs) | MIT |
| [Open WebUI](https://github.com/open-webui/open-webui) | Self-hosted chat UI for Ollama and OpenAI-compatible APIs, with built-in RAG | Not stated | Not stated | n/a | Custom "Open WebUI License" with a branding clause |
| [OmniRoute](https://github.com/diegosouzapw/OmniRoute) | AI gateway with tiered fallback (subscription, API key, cheap, free) | Yes (fallback tiers) | Not stated | Routes subscription logins through the gateway, per its project description | MIT, per its listings |
| [9Router](https://github.com/decolua/9Router) | Local OpenAI-compatible endpoint for coding agents with three-tier fallback | Yes (fallback tiers) | Not stated | Routes subscription logins through its endpoint, per its project description | MIT, per its listings |
| [Paperclip](https://github.com/paperclipai/paperclip) | Agent orchestration: org charts, tickets, per-agent budgets (not a chat app or router) | No (it runs your agents) | n/a | Via agent adapters | MIT |
| [Ollama app](https://ollama.com) | Desktop chat for local models, with optional cloud models | No | n/a | n/a | See the project |

Switchboard uses Paperclip to run its agent jobs rather than rebuild it. We chose not to route subscription logins
through a gateway (see [Privacy](#privacy-and-security)); that is a decision about account risk, not a claim about other projects.

## Roadmap

✅ shipped · 🔜 planned or in progress · 💡 idea. Status follows [docs/PROGRESS.md](docs/PROGRESS.md), which is the source of truth.

<!-- roadmap:start -->
| | Milestone | What it is |
|---|---|---|
| ✅ | **M0** Infrastructure | Postgres, LiteLLM, Ollama, Paperclip, `doctor.sh` |
| ✅ | **M0.5** Design system | "Dreamy sky" kit, Day and Dusk themes, accessible and fast |
| ✅ | **M1a** Router backend | Connections API, model catalog, CLI detection and install |
| ✅ | **M1b** Connections and wizard | Add and test keys, install CLIs, first-run wizard |
| ✅ | **M2** Chat and rules | Streaming chat, rules engine, fallbacks with reasons, caps, private |
| ✅ | **M1.5** Polish and self-healing | Footer, Status, settings, self-healing LiteLLM sync |
| ✅ | **M3a** Routing brain | On-device classifier, recommender, quota guard, summaries, auto-private |
| ✅ | **M3b** Rules UI and sidebar | Rules editor with history, dry-run tester, left sidebar, small-GPU profile |
| ✅ | **M4a** Agents and jobs backend | Agent registry, jobs through Paperclip with approvals, worktrees and budgets; fast private chat |
| ✅ | **M4b** Jobs page and agent fleet | Job board, live log, plan and diff review, Run as job from chat, hire and manage agents, Projects |
| ✅ | **M6** Metrics | One dashboard for spend, honest savings, quotas, budgets, errors and latency, with CSV export |
| ✅ | **M6.5** Subscription windows | See each subscription's usage window, jobs that wait for a reset and continue, separate accounts for separate purposes, opt-in paid overflow |
| ✅ | **M2.5** Attachments and Activity log | Attach files and images in chat (button, drag-and-drop, paste); private attachments stay on your machine; attachments in jobs; a searchable list of every request |
| ✅ | **M4.5a** Workflow packs foundation | Install spec and review workflows on demand, from the UI: pinned and hashed, set up only inside a job's copy of the project, never committed without your say. OpenSpec runs propose → apply → archive in one job; graphify builds a local code graph for agent jobs on large projects and turns itself off where it doesn't save tokens |
| ✅ | **M4.5a-2** Private projects and a local agent | Mark a project private and every step stays on your machine: cloud agents and paid models are refused by the router, not just hidden. `opencode-local` runs jobs on your own GPU, with its model checked for real tool calls and its autonomy capped to what a small model can be trusted with |
| ✅ | **M4.5a-3** A locked-down local agent | Jobs on your own GPU can reach your model gateway and nothing else: no other network address, no other program's sockets, and no writes outside the job's copy of the project, enforced by the kernel |
| ✅ | **M4.5b** Workflow routing and honest results | Each OpenSpec step on its own agent from ordered role lists (pin one per project), proposal cards, a Propose a change chip in chat, and a diff review that shows the tests Switchboard ran itself, in a locked-down copy, next to the agent's claim |
| ✅ | **M5a** Studio images | Make images free in the cloud, on your own GPU, or with a paid model you turn on; the cost or free amount shown before you generate, private prompts kept local, a prompt policy, and a gallery |
| 🔜 | **M5b** Studio video | Video as a paid opt-in with a cost confirmation, and honest labels |
| 🔜 | **M5.5** Content Studio | Drafts, voice profiles, media pairing, export; it never posts for you |
| 🔜 | **M6.8** Custom providers and presets | Add any OpenAI-compatible provider, including local servers, with safety checks; presets for Cloudflare, NVIDIA, Ollama Cloud and Antigravity; YAML export and import |
| 🔜 | **M7a** Install and v1.0.0 | One-command install on Windows + WSL and Linux, portal login, every provider re-checked, v1.0.0, first testers |
| 🔜 | **M7b** Launch | A GitHub Pages site, a short promo video, a re-recorded demo |
<!-- roadmap:end -->

This is the full road to v1.0, which ships in December 2026. graphify's AI pass, more workflow packs (gstack and others) and project presets,
the local compute optimizer, full-auto jobs in a container sandbox and macOS are on the
[v1.1 list](docs/PROGRESS.md#v11-list), where 💡 new ideas go too.

## FAQ

<details>
<summary>Is it really free?</summary>

The software is MIT-licensed and free. Models cost whatever your providers charge: free tiers have limits, and
Switchboard tries to spend those first and keeps paid models behind your approval (a per-request and a daily cap apply to paid use).

</details>

<details>
<summary>Does it use my ChatGPT, Claude or Grok subscription?</summary>

Only through each vendor's official CLI, and only for agent jobs, which you start and approve on the Jobs page.
Switchboard and Paperclip never copy, read, move or write a CLI's login files, and never pass a subscription login to
another tool.

</details>

<details>
<summary>Does Switchboard rotate multiple accounts to get around limits?</summary>

No — it falls back to other providers, resumes after resets, and can use paid overflow if you opt in.

</details>

<details>
<summary>Where does my data go?</summary>

Chats, rules and settings live in a Postgres database on your machine; attached files in a folder next to it
(`~/.switchboard/data`, readable only by you). A message goes to the provider it is routed to (the chip tells you
which), unless the chat is private or looks sensitive, in which case it stays on your machine. That includes its
attachments: a private image is read only by a local model, and a file with a secret in it keeps the chat local.

</details>

<details>
<summary>How good is the automatic routing?</summary>

On our own labelled set of 80 prompts the on-device classifier is right 96.2% of the time, and 92.5% on the half
we did not tune on. That set is small and ours, so treat it as a sanity check, not a benchmark
([details](docs/m3a.md)). You can always pick a target yourself, and **Why this?** shows what happened.

</details>

<details>
<summary>Can I add another provider?</summary>

Providers live in YAML ([config/providers.yaml](config/providers.yaml)). Any OpenAI-compatible API can be added
with config only; a test proves it. We have not shipped a provider that way yet.

</details>

<details>
<summary>macOS or Linux?</summary>

Linux is planned for M7a and macOS for v1.1. The stack is cross-platform but only Windows + WSL2 has been tried.

</details>

## Contributing

Bug reports, provider and model config fixes, and docs are the most useful right now. Read
[CONTRIBUTING.md](CONTRIBUTING.md), [SPEC.md](SPEC.md) and [docs/PROGRESS.md](docs/PROGRESS.md) first.

## License

[MIT](LICENSE) © 2026 DevelopingGod

## Star history

<a href="https://star-history.com/#DevelopingGod/switchboard&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=DevelopingGod/switchboard&type=Date&theme=dark">
    <img src="https://api.star-history.com/svg?repos=DevelopingGod/switchboard&type=Date" alt="Star history chart for DevelopingGod/switchboard" width="600">
  </picture>
</a>
