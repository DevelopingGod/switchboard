# M5a: Studio images, light

Branch `m5a`, v0.14.0. Decisions: [ADR 0025](adr/0025-local-images-sdcpp-one-shot.md) (local images:
stable-diffusion.cpp's official Windows build, run once per generation, model files on the Windows side) and
[ADR 0026](adr/0026-media-routing-policy-store.md) (routing, the prompt policy and the media store).

The plan was approved on 2026-12-04 with the about 6.0 GB download, and one change: the image-model files live on the
Windows side from the start (`%LOCALAPPDATA%\Switchboard\models\<pack>\<version>`, read-only), since `sd-cli.exe`
runs on Windows.

## What you can do now

| Where | What |
|---|---|
| Studio | Describe an image, pick an aspect (1:1, 4:3, 3:4, 16:9) and 1–4 images, and see who would make it before you press Generate: "free · uses about 173 of today's 9,654 free neurons", "on this computer · nothing is sent anywhere", or the cost with today's spend and cap. **Why this?** lists every model skipped and why |
| Studio → Model | **Auto** (free → local → paid), or pick one. Every model shows its licence; ones you can't use say why ("xAI (Grok API) isn't connected") |
| Studio → Private | Makes it on this computer only. A prompt with a secret in it is treated the same way, and the prompt is stored masked |
| Studio → Gallery | Newest first, 24 at a time. Open an image to download it, reuse its prompt, or delete it (asks first) |
| Settings → Studio | Allow paid image models (off by default), the most per image, the daily image cap (UTC day), and the local size (512 px faster, 768 px sharper) |
| Settings → Local images | The model, the download (5.59 GiB) and disk (5.92 GiB) sizes, the free space on that drive, and every file with its role, size and licence. Install, Check files (re-hashes everything) and Remove |
| Connections → Cloudflare Workers AI | Paste the account id and an API token with Workers AI read and edit access. The card says that on Workers Paid, usage past the free amount is billed |
| Metrics → Activity | Each generation is a row: "Image", "Private image", or "Image (refused by the prompt policy)" |

## How it routes

1. **Prompt policy** (`config/media-policy.yaml`) first, for every route. Sexual content involving minors is refused
   with one plain sentence; nothing is sent anywhere.
2. **Private or a secret** → only the local model. If it isn't installed, Studio says so and sends nothing.
3. **Otherwise in order:**
   - **Free:** Cloudflare FLUX.1 schnell, if it's connected, today's neurons are enough, and the aspect is 1:1
     (it makes 1024² only).
   - **Local:** if installed.
   - **Paid:** xAI, only if turned on, connected, and within both caps.

   A failed provider falls through to the next. A Cloudflare quota error marks it used up until 00:00 UTC.

## Spike (2026-12-04, one candidate)

FLUX.2 klein 4B Q4_0 with Qwen3-4B Q4_0 (text encoder) and the FLUX.2 VAE.
- Runtime: sd.cpp `master-1187-5fdf590`, Windows CUDA 12.
- Settings: 4 steps, cfg 1.0, `--offload-to-cpu --diffusion-fa`.
- Ollama unloaded; the GPU idled at about 855 MiB of 4 GiB.
- Every run exited 0 through WSL interop, also from hostprobe's systemd user unit.

| Run | Seconds (wall, including the model load) | Peak VRAM (whole GPU) | Peak RAM (`sd-cli.exe`) | CPU time |
|---|---|---|---|---|
| 512² #1 | 7.1 | 3,192 MiB | 2,956 MB | 11.4 s |
| 512² #2 | 9.2 | 3,329 MiB | 2,956 MB | 11.1 s |
| 768² #1 | 11.8 | 3,199 MiB | 2,953 MB | 14.4 s |
| 768² #2 | 10.0 | 3,199 MiB | 2,982 MB | 14.2 s |

768² looked clearly sharper for about 2 s more, so it's the default (`local-768`).

**Linux:** the official Linux build needs glibc 2.43; this machine (Ubuntu 24.04) has 2.39, so it doesn't start.
On Linux without WSL interop, Settings says "Local images: Windows only for now", and cloud images still work.

## Live proof

1. **Local private image** (done):
   - a 4:3 image at 864×640, Private on; it took 10.9 s from Generate (hostprobe measured 12.3 s, VRAM peak
     3,003 MB) and cost $0;
   - "Why this?": "Private is on, so only a model on this computer can make it.";
   - the router log shows only `POST /media/generate`, and hostprobe's log only the task polls;
   - Cloudflare and xAI weren't connected, and there were no LiteLLM spend rows.
2. **Free Cloudflare image** (done):
   - "A watercolor lighthouse on a cliff at dusk" as a 1024² JPEG in 4.1 s, $0;
   - "Why this?" chose FLUX.1 schnell and skipped both xAI models;
   - Cloudflare reported **172.8 neurons** for the image, 3× the published-formula estimate (57.6). The router counted
     the reported figure, and `config/media.yaml`'s rates were scaled to match (14.40 per tile, 28.80 per step), so
     the plan line is now right. That's about 57 free images a day, not 170.

## Running the checks

```bash
# router (in the router image)
docker compose -f deploy/docker-compose.yml run --rm --no-deps -T -u 1000:1000 \
  -v $PWD/services/router:/srv/router -v $PWD/config:/srv/config:ro router pytest -q tests/test_media.py
# hostprobe
python3 -m unittest services/hostprobe/tests/test_imagegen.py
# portal (after npm run build)
cd apps/portal && npx playwright test tests/m5a-studio.spec.ts
```

The lock is regenerated with `python3 scripts/model-lock.py sdcpp-flux2-klein` (it reads the runtime zips to list
their members: pass `--from DIR` to reuse ones already downloaded under their release names); `--check` reports a
stale one.
