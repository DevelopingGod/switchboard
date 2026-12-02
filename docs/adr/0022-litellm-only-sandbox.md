# 0022. A LiteLLM-only sandbox for the local agent: namespaces, a confined filesystem and a filtering relay

Status: accepted (2026-12-02, M4.5a-3)

## Context
`opencode-local` is the one agent a private project may run (ADRs 0020, 0021). Until now, two things limited it:
the **model**, through a per-run LiteLLM key that can call only the `local-agent` alias, and **OpenCode's own
reaching-out**, through its flags and permissions. The process itself still had the machine's ordinary network
and filesystem. Measured from a worktree as the same user (docs/m45a3.md), **15 of 19 escapes worked**:
`docker.sock` (and with it `docker run`), `systemd-run --user`, Windows programs through WSL interop,
`~/.bashrc` and `~/.config/systemd/user`, other runs' sockets, public addresses and DNS.

M4.5a-2 had tried a network-only sandbox, and its third run sat silent for nine minutes. The cause had to be
found within half a day, or no sandbox would ship. It was found in about 40 minutes. OpenCode's file search
runs ripgrep and downloads it when it's missing. Inside the sandbox the download failed, every search failed,
and a small model gave up or looped. The same spike showed OpenCode **does** install `@opencode-ai/plugin` from
npm on every run, whatever its flags say, unless its config folder is read-only. That corrects ADR 0021.

Facts measured on WSL2 Ubuntu 24.04 (kernel 6.18, no `newuidmap`):

- A user namespace plus a network namespace works unprivileged. A nested user namespace maps back to the real uid.
- Capabilities in the nested namespace start **full**, not empty. The bounding set has to be dropped **before**
  `capset()`, because `capset` removes CAP_SETPCAP, which the drop needs.
- Making `/` read-only in place fails ("busy") whenever any file on it is open for writing. A fresh recursive
  bind of `/` has no writers.
- `chroot` breaks the nested user namespace: the kernel refuses `CLONE_NEWUSER` from a chrooted process.
  `pivot_root` doesn't.
- Two more escapes turned up while building it: `kill()` of the user's other processes and writes to their
  terminals through `/dev/pts`. `/proc/<pid>/root` was already refused by the cross-namespace ptrace check.

## Options
**The mechanism.**
- (a) **bwrap**: can't express "this one address only", and its `--unshare-net` leaves no network at all.
  Its filesystem scope failed on merged `/usr` (ADR 0010).
- (b) **A container per job**: ADR 0010's level-3 design. It's v1.1, and heavy for one local agent.
- (c) **Namespaces + a relay**, stdlib only, in hostprobe's own launcher. **Chosen.**

**Who owns the host end of the relay.**
- (a) hostprobe serves a socket per run, with open/close endpoints and a sweep.
- (b) **The launcher owns both ends**: the socket lives exactly as long as the run, so cleanup needs no
  bookkeeping. **Chosen.**

**What the relay lets through.**
- (a) Bytes, unchanged. The agent can read `deploy/.env` (it can read your files), so the master key would work
  through it.
- (b) **A filter outside the sandbox.** **Chosen.** It allows only `POST /v1/chat/completions`, `POST
  /chat/completions`, `GET /v1/models` and `GET /models`, with no query strings. It removes every credential
  header and signs each request with the run's own key.

**How the sandbox gets ripgrep.**
- (a) A copy in each job's home.
- (b) **A "binary" pack in the existing pack store** (your choice, 2026-12-02). **Chosen.** It's a pinned GitHub
  release with the archive's sha256 and the program's sha256. It installs through Connections → Workflow packs
  (plan → confirm → log), is read-only, and is re-hashed before every run.

## Decision
- **`services/hostprobe/sandbox.py`**, one program with three parts. It's started as
  `sandbox.py run --worktree W --sandbox litellm-only --port P [--key-file F] [--tool ID]... [--lock-dir D]... -- CMD`.
  - **Outside**, as your user: it binds a 0600 socket in `~/.switchboard/sandbox/` (0700) and runs the filter.
    It forwards only to LiteLLM's port from `deploy/.env` on 127.0.0.1. The router never supplies the address.
  - **Namespaces**: user, network, mount and PID namespaces. `lo` comes up and relay listeners bind on
    `127.0.0.1:P` and `[::1]:P`. `/etc/resolv.conf` is covered.
  - **The filesystem**: a fresh read-only bind of `/` with tmpfs over `/run`, `/var/run`, `/tmp`, `/var/tmp`,
    `/mnt/wsl` and `/mnt/wslg`, and every `/mnt/<drive>` hidden.
    - Fresh `/proc`. A minimal `/dev` with its own `devpts`.
    - This run's socket at a private path, and the socket folder hidden.
    - Every unix socket the host had when the run started covered with `/dev/null`.
    - The worktree bound back read-write, then `pivot_root`.
  - **The agent**: a nested user namespace back to your uid, no capabilities (bounding set, ambient, `capset`),
    `no_new_privs`, then `exec`. Signals are forwarded. Pid 1 reaps the namespace, and its exit ends everything
    left in it.
- **Detected, never assumed.** `sandbox.py self-test` runs the real mechanism against a stand-in LiteLLM and
  reports `available`, a `reason` and each check. hostprobe serves it in `/hw` (cached for 5 minutes).
  - Self-test fails: the run starts with `--sandbox off`, says so in the UI and on Status, and keeps the ripgrep
    pack and the read-only config folder.
  - Self-test passes but a launch fails: the job fails with exit 125. **It never runs unlocked on its own.**
- **Config over code**: `config/agents.yaml` gives `opencode-local` `sandbox: litellm-only` and `tools: [ripgrep]`.
  - `sandbox` is allowed only on a local or paid process agent with a loopback LiteLLM address.
  - `tools` are allowed only on process agents.
  - OpenCode's `external_directory` permission is `deny`.
  - Its config folder is read-only (`--lock-dir`), which stops the npm install.
- **The UI says what is enforced.** The sentence appears on the fleet card, the hire dialog and the New-job
  preview. Status gains a "Local agent lock-down" row, and `scripts/doctor.sh` gains two lines. Each run records
  a `sandbox` event (`enforced`, `reason`).

## Consequences
- In the live job (docs/m45a3.md), the agent's own allowed command reached nothing but LiteLLM's model path:
  - **public IP, DNS, the Windows host's Ollama and `docker.sock`** were all refused;
  - **LiteLLM's admin API** was refused (403, logged in the run);
  - **`~/.bashrc`** was read-only.

  The same probe outside opened 4 of the 6. A 4,605-entry fingerprint of your agent folders didn't change.
- **What is not enforced, stated plainly:**
  - **The agent can read your files.** Everything readable by you stays readable, including `deploy/.env`.
    It can't send them anywhere except to the local model, and the relay refuses every other credential.
  - **Same uid.** The agent runs as you, in its own namespaces. The kernel stops it from signalling or reading
    your other processes and from writing outside the worktree. It isn't a different user.
  - **Supplementary groups stay** (shown as `nogroup`), because `setgroups` is denied in an unprivileged
    namespace. Files writable only through a group were already read-only, since the whole tree is.
  - **A unix socket created after the run starts**, in a folder that isn't covered, is reachable. Sockets in
    `/run`, `/tmp` and the socket folder are always hidden.
  - **Git writes into the main repository's `.git` fail** inside the run, because only the worktree is
    writable. Commits are made by Switchboard after you approve the diff, outside the sandbox.
  - The self-test runs inside hostprobe's systemd unit (`NoNewPrivileges`, `ProtectSystem=strict`,
    `PrivateTmp`); jobs run under Paperclip's. Both pass on this machine. A machine where only one does would
    show "on" and fail runs with exit 125, never silently unlocked.
- **The model is still the weak part.** The same live run showed it breaking `add()` once and skipping a test
  method once while claiming success. Autonomy stays capped at 1, and the diff gate is what catches it.
- **Linux only**, needing unprivileged user namespaces. docs/TROUBLESHOOTING.md lists the usual blockers:
  Ubuntu's AppArmor restriction, `max_user_namespaces=0`, old Debian kernels and nested containers.
- **Cost**: the self-test takes about 0.7 s, once per 5 minutes. A run adds one process and two threads per
  connection. Model calls are unchanged.
