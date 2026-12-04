# 0026. Studio images: routing, prompt policy and the media store

Status: accepted (2026-12-04, M5a)

## Context
Studio makes images from three kinds of source:
- a free cloud model (Cloudflare Workers AI: 10,000 neurons a day, reset at 00:00 UTC, no training on your content);
- the local model (ADR 0025);
- paid models (xAI Grok Imagine, $0.02 or $0.04 an image, no free credits).

Chat's rules engine routes text through LiteLLM, which supports neither Cloudflare nor xAI images (1.108.8).

## Options
**Routing.**
- (a) Rules in `rules.yaml`, as for chat. This means a second rule vocabulary for a handful of models.
- (b) **A fixed, explained order in `config/media.yaml`: free → local → paid. Chosen.** Paid is used only when
  it's turned on in Settings → Studio and the image is within the per-image and daily caps. Private, or a secret in
  the prompt (the chat detector), means local only, with no cloud fallback.

**Adapters.** Thin `httpx` adapters in the router (`media/providers.py`), one function per provider, tested with
recorded fixtures. Cloudflare has no `litellm_prefix`, so reconcile never registers it with LiteLLM.

**Prompt policy.**
- (a) Rely on the providers' filters. The local model has none.
- (b) **A word-list policy (`config/media-policy.yaml`) checked before any provider, for every route. Chosen.** It
  refuses sexual content involving minors. The text is normalised first: accents, leetspeak, spelled-out letters,
  and ages under 18 written as digits or words. It errs towards refusing, and it is a floor, not the whole defence.

**Storage.**
- (a) Files in Postgres.
- (b) **A `media_items` table plus content-addressed files. Chosen.** The files are `<data>/media/items/<sha256>.<ext>`
  and a `.thumb.webp`, the folder 0700 and the files 0600. Pillow checks every image before it is saved.
  - Listing pages with a keyset cursor on (created_at, id), which is indexed.
  - Deleting is idempotent. The file goes when its last item goes.

## Decision
- **One Generate writes:**
  - a `requests` row (`kind=media`, decision JSON with the chip, the "Why this?" lines, every skip and the
    candidates);
  - a `costs` row (`kind=media`; units are neurons for Cloudflare, images otherwise);
  - one `media_items` row per image.

  Metrics and Activity read these as they do chat. A refused prompt writes a request row and nothing else.
- **The Cloudflare guard.** Neurons are estimated from config (`config/media.yaml`). Cloudflare publishes 4.80 per
  512² tile plus 9.60 per step, but the first live image was charged 3× that, so the configured rates are 14.40
  and 28.80. The real usage is used
  when the response reports it. Neurons used today come from `costs`. A quota error from Cloudflare marks it used up
  until the reset.
- **The API** (`/media/...`) is what M5.5 Content Studio builds on: `plan`, `generate`, the gallery list, get, file,
  thumb and delete. The functions are in `media/service.py`.
- **The portal** serves image bytes through route handlers that pass only raster image types, with a CSP that allows
  nothing, a sandbox and `nosniff` (as for attachments, ADR 0016).

## Consequences
- A new provider is a config entry plus one adapter function, not a rules change.
- The policy will refuse some harmless prompts that use the listed words together. Tests pin both refusals and
  allowed look-alikes.
- Paid caps are enforced in the router, so a stale page can't exceed them.
