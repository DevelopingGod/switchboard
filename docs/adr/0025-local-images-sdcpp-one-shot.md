# 0025. Local images: stable-diffusion.cpp's official Windows build, run once per generation, models on the Windows side

Status: accepted (2026-12-04, M5a)

## Context
Studio needs a local image model for private prompts and for when the free cloud amount runs out. The owner's
machine is a 4 GB GPU laptop running WSL2, and the resource rules (CLAUDE.md) forbid building ML toolchains from
source, new Docker images for ML runtimes, and anything resident when idle. Facts checked on 2026-12-03:

- Ollama 0.40.17 has no image generation.
- stable-diffusion.cpp (MIT) publishes an official Windows CUDA build (`sd-cli.exe`, `sd-server.exe`, about 1 GB
  with the CUDA runtime).
- There is no Linux CUDA build. The Linux builds are CPU or Vulkan and target Ubuntu 26.04's glibc.

## Options
**Runtime.**
- (a) ComfyUI or diffusers in Python: a multi-GB CUDA Python stack, a new image or venv, a resident server.
- (b) `sd-server.exe` started per generation: a port to guard, a model load per start anyway.
- (c) **`sd-cli.exe`, one process per generation, through WSL interop. Chosen.**
  - No port, no server, nothing resident: it writes PNGs and exits.
  - `-b` makes 1–4 images in one load.

**Model.** FLUX.2 klein 4B Q4_0 (Apache-2.0) with its Qwen3-4B text encoder and VAE (both Apache-2.0); 6.0 GB in
total with the runtime. sd-turbo, sdxl-turbo, SD 3.5 and FLUX.1-dev have restrictive licences; SD 1.5 (OpenRAIL-M)
is the fallback if a smaller model is ever needed.

**Where the files live.**
- (a) In WSL's pack store, read by the Windows process over `\\wsl$`.
- (b) **On the Windows side: `%LOCALAPPDATA%\Switchboard\models\<pack>\<version>\{bin,weights}`, read-only
  attribute set. Chosen** (owner, 2026-12-04): the reader is a Windows process, so its files are local to it.

## Decision
- **Image-model packs.** `packs/<id>/model.yaml` names the runtime zips and members, the weights (Hugging Face,
  pinned to a commit), the run arguments and a timeout. `scripts/model-lock.py` writes `model.lock.json` with every
  file's URL, sha256, size and licence, from GitHub release digests and Hugging Face's linked ETags.
- **Install** (hostprobe, a job with byte progress):
  - checks free disk first (download + largest zip + 1 GB) and refuses with a plain message when short;
  - downloads over HTTPS to `.part`, hashing as it streams, then renames;
  - extracts only the locked members and sets the files read-only.
- **Integrity before each run.**
  - `sd-cli.exe` and the DLLs are re-hashed, through a cache keyed on (path, size, mtime) with a 24-hour limit.
  - The weights are size-checked on every run and fully re-hashed by "Check files" in Settings.
  - Re-hashing 5 GB on every run would add about 10 s.
- **Run.**
  - The router allows one generation at a time and unloads Ollama's GPU models first.
  - hostprobe holds a single-flight lock, writes the prompt to a file (`--prompt-file`, so it is never in a process
    list), runs with a timeout, and kills the process tree on timeout or cancel.
  - The PNGs land in `<data>/media/incoming/<run>/` (0600). The router moves them into the store and deletes the
    folder.
- **hostprobe** is a systemd user unit with `ProtectSystem=strict`, so `setup-wsl.sh` adds the Windows folder to
  `ReadWritePaths`.
- **Linux without WSL interop**, or no NVIDIA GPU: Settings says "Local images: Windows only for now"; cloud images
  still work.

## Consequences
- Each generation pays the model load (about 7–12 s for 1 image at 512–768 px on the owner's GPU; see docs/m5a.md),
  and nothing stays in memory afterwards.
- Peak VRAM is about 3.2 GB with `--offload-to-cpu`. A local chat model running at the same time would contend for the
  GPU, which is why Ollama is unloaded first.
- A native Linux build path waits for an official Linux CUDA binary (carry-over).
- Updating the model or the runtime means changing `model.yaml` and regenerating the lock; the version folder
  changes with it, so old and new never mix.
