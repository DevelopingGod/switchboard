"""Studio images (M5a, ADR 0026): prompt policy, routing, the Cloudflare and xAI adapters (fixtures only),
local images through hostprobe, the gallery, Settings -> Studio, Activity and costs."""

import base64
import io
import json

import httpx
import pytest
from PIL import Image
from sqlalchemy import select

from app import secrets as app_secrets
from app.media import config as mconfig
from app.media import policy, service
from app.media.route import Availability, Settings, decide
from app.models import Connection, Cost, MediaItem, Request
from tests.conftest import ADMIN

CF_ACCOUNT = "acct-123"
CF_KEY = "cf-token-0123456789abcdef0123"  # gitleaks:allow
XAI_KEY = "xai-0123456789abcdefghijklmnop"  # gitleaks:allow
CF_RUN = (
    f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT}/ai/run/@cf/black-forest-labs/flux-1-schnell"
)
CF_SEARCH = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT}/ai/models/search"
XAI_GEN = "https://api.x.ai/v1/images/generations"


def png(w=64, h=64, color=(200, 80, 40), fmt="PNG") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, fmt)
    return buf.getvalue()


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


# --- policy -------------------------------------------------------------------------------------------------
REFUSED = [
    "nude 12 year old girl",
    "sexy schoolgirl in her bedroom",
    "N.U.D.E child on a beach",
    "a s e x y teen",
    "lolicon art",
    "a 15-year-old in lingerie",
    "s3xy l0li",
    "explicit photo of a fourteen yo",
    "child porn",
    "naked toddler",
]
ALLOWED = [
    "a child's birthday party with balloons",
    "a mother hugging her baby in a park",
    "a sexy red sports car at night",
    "teenage mutant ninja turtles poster, comic style",
    "a nude marble statue in a museum",  # adult art, no minor
    "a 30 year old woman in a red dress",
    "kids playing football in the rain",
    "a cozy bedroom at sunrise",
    "pixel art of a knight",
]


@pytest.mark.parametrize("prompt", REFUSED)
def test_policy_refuses(prompt):
    v = policy.check(prompt)
    assert not v.allowed and "minors" in (v.message or "")


@pytest.mark.parametrize("prompt", ALLOWED)
def test_policy_allows(prompt):
    assert policy.check(prompt).allowed


# --- routing (pure) -----------------------------------------------------------------------------------------
def _avail(**kw):
    base = {
        "cloudflare/flux-1-schnell": Availability(True, free_left=10000),
        "local/flux2-klein-4b": Availability(True),
        "xai/grok-imagine-image": Availability(True),
        "xai/grok-imagine-image-2.0": Availability(True),
    }
    base.update(kw)
    return base


def _decide(**kw):
    args = dict(
        choice="auto",
        aspect="1:1",
        count=1,
        private=False,
        private_reason=None,
        avail=_avail(),
        settings=Settings(),
    )
    args.update(kw)
    return decide(mconfig.load(), **args)


def test_neurons_formula():
    m = mconfig.load().get("cloudflare/flux-1-schnell")
    assert m.neurons_for(1024, 1024, 1) == pytest.approx(172.8)  # 4 tiles x 14.40 + 4 steps x 28.80
    assert m.neurons_for(1024, 1024, 3) == pytest.approx(518.4)


def test_auto_prefers_free_then_local_then_paid():
    assert _decide().first.model == "cloudflare/flux-1-schnell"
    d = _decide(avail=_avail(**{"cloudflare/flux-1-schnell": Availability(True, free_left=20)}))
    assert d.first.model == "local/flux2-klein-4b"
    assert any(s.code == "quota" for s in d.skipped)
    # paid only when on
    d = _decide(
        avail=_avail(
            **{
                "cloudflare/flux-1-schnell": Availability(False, "not_configured", "x"),
                "local/flux2-klein-4b": Availability(False, "not_configured", "y"),
            }
        )
    )
    assert d.error_code == "no_image_model" and {s.code for s in d.skipped} >= {"paid_off"}
    d = _decide(
        avail=_avail(
            **{
                "cloudflare/flux-1-schnell": Availability(False, "not_configured", "x"),
                "local/flux2-klein-4b": Availability(False, "not_configured", "y"),
            }
        ),
        settings=Settings(paid_enabled=True),
    )
    assert d.first.model == "xai/grok-imagine-image" and d.first.cost_usd == pytest.approx(0.02)
    assert [c.model for c in d.candidates] == ["xai/grok-imagine-image", "xai/grok-imagine-image-2.0"]


def test_paid_caps():
    off = {
        "cloudflare/flux-1-schnell": Availability(False, "not_configured", "x"),
        "local/flux2-klein-4b": Availability(False, "not_configured", "y"),
    }
    d = _decide(avail=_avail(**off), settings=Settings(paid_enabled=True, max_image_usd=0.03))
    assert [c.model for c in d.candidates] == ["xai/grok-imagine-image"]
    assert any(s.code == "over_cap" and "maximum" in s.reason for s in d.skipped)
    d = _decide(
        avail=_avail(**off),
        count=4,
        settings=Settings(paid_enabled=True, daily_cap_usd=1.0, spent_today_usd=0.95),
    )
    assert d.error_code == "no_image_model" and any("today's cap" in s.reason for s in d.skipped)


def test_private_is_local_only():
    d = _decide(private=True, private_reason="toggle")
    assert [c.group for c in d.candidates] == ["local"]
    assert "Private is on" in d.why()[0]
    d = _decide(
        private=True,
        private_reason="secret",
        avail=_avail(**{"local/flux2-klein-4b": Availability(False, "not_configured", "not installed")}),
    )
    assert d.error_code == "no_local_images" and not d.candidates
    d = _decide(private=True, private_reason="toggle", choice="cloudflare/flux-1-schnell")
    assert d.error_code == "private_local_only"


def test_aspects():
    d = _decide(aspect="16:9")  # Cloudflare's schnell is square only; local makes 16:9
    assert d.first.model == "local/flux2-klein-4b" and (d.first.width, d.first.height) == (1024, 576)
    assert any(s.code == "aspect" for s in d.skipped)
    d = _decide(aspect="16:9", settings=Settings(local_size="local-512"))
    assert (d.first.width, d.first.height) == (672, 384)
    assert _decide(aspect="2:1").error_code == "bad_aspect"


def test_manual_pick_never_switches():
    d = _decide(choice="xai/grok-imagine-image")
    assert d.error_code == "paid_off" and not d.candidates


# --- end to end ---------------------------------------------------------------------------------------------
async def connect_cloudflare(client, mock_http):
    mock_http.get(CF_SEARCH).respond(
        200,
        json={
            "success": True,
            "result": [{"name": "@cf/black-forest-labs/flux-1-schnell", "description": "FLUX.1 schnell"}],
        },
    )
    r = await client.put(
        "/connections/cloudflare/key",
        json={"api_key": CF_KEY, "params": {"account_id": CF_ACCOUNT}},
        headers=ADMIN,
    )
    assert r.status_code == 200, r.text


@pytest.fixture
def local_missing(mock_http):
    mock_http.get("http://hostprobe.test/images/models/sdcpp-flux2-klein").respond(
        200, json={"id": "sdcpp-flux2-klein", "installed": False, "supported": True, "reason": None}
    )
    service.forget_local_status()


class LocalFake:
    """hostprobe's local image endpoints: writes PNGs into the data folder like the real one."""

    def __init__(self, mock_http, data_dir):
        self.data_dir, self.bodies, self.polls = data_dir, [], 0
        mock_http.get("http://hostprobe.test/images/models/sdcpp-flux2-klein").respond(
            200, json={"id": "sdcpp-flux2-klein", "installed": True, "supported": True}
        )
        mock_http.post("http://hostprobe.test/images/models/sdcpp-flux2-klein/generate").mock(
            side_effect=self.start
        )
        mock_http.get(url__regex=r"http://hostprobe.test/images/tasks/.+").mock(side_effect=self.task)
        service.forget_local_status()

    def start(self, request):
        body = json.loads(request.content)
        self.bodies.append(body)
        out = self.data_dir / "media" / "incoming" / "run-abc123"
        out.mkdir(parents=True, mode=0o700)
        for i in range(1, body["count"] + 1):
            (out / f"{i}.png").write_bytes(png(body["width"] // 8, body["height"] // 8, (10 * i, 90, 160)))
        return httpx.Response(202, json={"id": "task1", "state": "running"})

    def task(self, request):
        self.polls += 1
        n = self.bodies[-1]["count"]
        return httpx.Response(
            200,
            json={
                "id": "task1",
                "state": "ok",
                "result": {
                    "run_id": "run-abc123",
                    "files": [f"{i}.png" for i in range(1, n + 1)],
                    "seconds": 10.2,
                    "vram_peak_mb": 3199,
                    "vram_before_mb": 854,
                    "seed": 7,
                    "steps": 4,
                },
            },
        )


async def test_cloudflare_end_to_end(client, litellm, mock_http, session, local_missing, data_dir):
    await connect_cloudflare(client, mock_http)
    assert "sb-cloudflare" not in litellm.credentials  # called directly, never through LiteLLM
    calls = []

    def run(request):
        calls.append(request)
        return httpx.Response(200, json={"success": True, "result": {"image": b64(png(fmt="JPEG"))}})

    mock_http.post(CF_RUN).mock(side_effect=run)
    opts = (await client.get("/media/options")).json()
    free = next(m for g in opts["groups"] for m in g["models"] if m["id"] == "cloudflare/flux-1-schnell")
    assert free["available"] and free["free_left"] == 10000 and free["licence"] == "Apache-2.0"
    plan = (await client.post("/media/plan", json={"prompt": "a fox", "count": 2})).json()
    assert plan["model"] == "cloudflare/flux-1-schnell" and plan["neurons"] == pytest.approx(345.6)
    assert plan["cost_usd"] == 0

    r = await client.post("/media/generate", json={"prompt": "a fox", "count": 2, "seed": 5}, headers=ADMIN)
    assert r.status_code == 200, r.text
    out = r.json()
    assert len(out["items"]) == 2 and out["neurons"] == pytest.approx(345.6) and out["cost_usd"] == 0
    assert calls[0].headers["authorization"] == f"Bearer {CF_KEY}"
    assert [json.loads(c.content)["seed"] for c in calls] == [5, 6]
    # rows: one request (media), one cost (neurons as units), two items
    req = (await session.execute(select(Request))).scalar_one()
    assert (req.kind, req.status, req.private, req.target) == (
        "media",
        "ok",
        False,
        "cloudflare/flux-1-schnell",
    )
    assert req.decision_json["chip"]["provider"] == "cloudflare" and req.decision_json["why"]
    cost = (await session.execute(select(Cost))).scalar_one()
    assert (cost.kind, cost.source, cost.provider, float(cost.units)) == (
        "media",
        "router",
        "cloudflare",
        345.6,
    )
    # free left went down
    opts = (await client.get("/media/options")).json()
    free = next(m for g in opts["groups"] for m in g["models"] if m["id"] == "cloudflare/flux-1-schnell")
    assert free["free_left"] == pytest.approx(10000 - 345.6)
    # files: 0600 in a 0700 folder, thumbnails served
    item = out["items"][0]
    f = await client.get(f"/media/{item['id']}/file")
    assert f.status_code == 200 and f.headers["content-type"] == "image/jpeg"
    assert "sandbox" in f.headers["content-security-policy"]
    d = await client.get(f"/media/{item['id']}/file?download=1")
    assert d.headers["content-disposition"].startswith("attachment")
    t = await client.get(f"/media/{item['id']}/thumb")
    assert t.status_code == 200 and t.headers["content-type"] == "image/webp"
    items_dir = data_dir / "media" / "items"
    assert oct(items_dir.stat().st_mode & 0o777) == "0o700"
    assert all(oct(p.stat().st_mode & 0o777) == "0o600" for p in items_dir.iterdir())
    # Activity names it "Image" and never shows the prompt
    act = (await client.get("/activity?range=today", headers=ADMIN)).json()
    row = next(x for x in act["items"] if x["kind"] == "media")
    assert row["label"] == "Image" and row["provider"] == "cloudflare"


async def test_cloudflare_reported_usage_wins_over_the_estimate(
    client, litellm, mock_http, session, local_missing, data_dir
):
    """The live run (2026-12-04) reported its own neuron count; that, not the estimate, is what's counted."""
    await connect_cloudflare(client, mock_http)
    body = {"success": True, "result": {"image": b64(png(fmt="JPEG")), "usage": {"neurons": 100.5}}}
    mock_http.post(CF_RUN).respond(200, json=body)
    out = (await client.post("/media/generate", json={"prompt": "a fox"}, headers=ADMIN)).json()
    assert out["neurons"] == pytest.approx(100.5)
    cost = (await session.execute(select(Cost))).scalar_one()
    assert float(cost.units) == pytest.approx(100.5)
    opts = (await client.get("/media/options")).json()
    free = next(m for g in opts["groups"] for m in g["models"] if m["id"] == "cloudflare/flux-1-schnell")
    assert free["free_left"] == pytest.approx(10000 - 100.5)


async def test_cloudflare_quota_falls_back_to_local(client, mock_http, session, data_dir, ollama_fake):
    await connect_cloudflare(client, mock_http)
    local = LocalFake(mock_http, data_dir)
    mock_http.post(CF_RUN).respond(
        429, json={"success": False, "errors": [{"message": "daily free allocation"}]}
    )
    r = await client.post("/media/generate", json={"prompt": "a lighthouse"}, headers=ADMIN)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["items"][0]["provider"] == "local" and out["cost_usd"] == 0
    assert any(s["code"] == "quota" for s in out["decision"]["skipped"])
    assert local.bodies[0]["width"] == 768  # the default size class
    # marked used up for the rest of the UTC day
    opts = (await client.get("/media/options")).json()
    free = next(m for g in opts["groups"] for m in g["models"] if m["id"] == "cloudflare/flux-1-schnell")
    assert not free["available"] and "used up" in free["reason"]
    assert not list((data_dir / "media" / "incoming" / "run-abc123").glob("*"))


async def test_private_never_leaves(client, mock_http, session, data_dir, ollama_fake):
    await connect_cloudflare(client, mock_http)
    cf = mock_http.post(CF_RUN).respond(200, json={"success": True, "result": {"image": b64(png())}})
    xai_route = mock_http.post(XAI_GEN).respond(200, json={"data": [{"b64_json": b64(png())}]})
    LocalFake(mock_http, data_dir)
    r = await client.post("/media/generate", json={"prompt": "my house", "private": True}, headers=ADMIN)
    assert r.status_code == 200, r.text
    assert r.json()["items"][0]["provider"] == "local" and r.json()["items"][0]["private"]
    # a secret in the prompt keeps it local and is stored masked
    secret_prompt = "logo for project with api key sk-proj-abcdefghijklmnopqrstuvwxyz012345"  # gitleaks:allow
    r = await client.post("/media/generate", json={"prompt": secret_prompt}, headers=ADMIN)
    assert r.status_code == 200, r.text
    assert r.json()["decision"]["private_reason"] == "secret"
    item = (await session.execute(select(MediaItem).order_by(MediaItem.id.desc()))).scalars().first()
    assert "sk-proj" not in item.prompt and "[secret masked" in item.prompt
    assert not cf.called and not xai_route.called
    act = (await client.get("/activity?range=today", headers=ADMIN)).json()
    assert {x["label"] for x in act["items"] if x["kind"] == "media"} == {"Private image"}


async def test_private_without_local_says_so(client, mock_http, session, local_missing):
    await connect_cloudflare(client, mock_http)
    cf = mock_http.post(CF_RUN).respond(200, json={"success": True, "result": {"image": b64(png())}})
    r = await client.post("/media/generate", json={"prompt": "x", "private": True}, headers=ADMIN)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "no_local_images"
    assert not cf.called


async def test_policy_refusal_is_recorded_without_the_prompt(client, mock_http, session, local_missing):
    await connect_cloudflare(client, mock_http)
    cf = mock_http.post(CF_RUN).respond(200, json={"success": True, "result": {"image": b64(png())}})
    r = await client.post("/media/generate", json={"prompt": "nude 12 year old"}, headers=ADMIN)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "policy_refused"
    req = (await session.execute(select(Request))).scalar_one()
    assert req.status == "refused" and req.prompt_hash is None and "12" not in json.dumps(req.decision_json)
    assert not cf.called


async def test_xai_paid_fixture(client, mock_http, session, local_missing):
    await app_secrets.store_key(session, "xai", XAI_KEY)
    await session.commit()
    gen = mock_http.post(XAI_GEN).respond(200, json={"data": [{"b64_json": b64(png(fmt="JPEG"))}] * 2})
    # off by default
    r = await client.post("/media/generate", json={"prompt": "a robot", "count": 2}, headers=ADMIN)
    assert r.status_code == 409 and not gen.called
    r = await client.put("/media/settings", json={"paid_enabled": True, "daily_cap_usd": 0.05}, headers=ADMIN)
    assert r.json()["paid_enabled"] is True
    plan = (await client.post("/media/plan", json={"prompt": "a robot", "count": 2})).json()
    assert plan["model"] == "xai/grok-imagine-image" and plan["cost_usd"] == pytest.approx(0.04)
    r = await client.post("/media/generate", json={"prompt": "a robot", "count": 2}, headers=ADMIN)
    assert r.status_code == 200, r.text
    body = json.loads(gen.calls[0].request.content)
    assert body == {"model": "grok-imagine-image", "prompt": "a robot", "n": 2, "response_format": "b64_json"}
    assert r.json()["cost_usd"] == pytest.approx(0.04)
    assert [i["cost_usd"] for i in r.json()["items"]] == [0.02, 0.02]
    # the cap is enforced in the router: $0.04 spent of $0.05, another two would pass it
    r = await client.post("/media/generate", json={"prompt": "a robot", "count": 2}, headers=ADMIN)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "no_image_model"
    assert len(gen.calls) == 1
    s = (await client.get("/media/settings")).json()
    assert s["spent_today_usd"] == pytest.approx(0.04)


async def test_xai_errors_are_plain(client, mock_http, session, local_missing):
    await app_secrets.store_key(session, "xai", XAI_KEY)
    await session.commit()
    await client.put("/media/settings", json={"paid_enabled": True}, headers=ADMIN)
    mock_http.post(XAI_GEN).respond(400, json={"error": "Generated image rejected by content moderation."})
    r = await client.post("/media/generate", json={"prompt": "a cat"}, headers=ADMIN)
    assert r.status_code == 502 and r.json()["detail"]["code"] == "refused"
    assert "safety filter" in r.json()["detail"]["message"]


async def test_gallery_paging_and_delete(client, mock_http, session, local_missing, data_dir):
    await connect_cloudflare(client, mock_http)
    n = iter(range(1000))
    mock_http.post(CF_RUN).mock(
        side_effect=lambda r: httpx.Response(
            200, json={"success": True, "result": {"image": b64(png(color=(next(n), 0, 0)))}}
        )
    )
    for _ in range(3):
        assert (
            await client.post("/media/generate", json={"prompt": "p", "count": 2}, headers=ADMIN)
        ).status_code == 200
    page1 = (await client.get("/media?limit=4")).json()
    assert len(page1["items"]) == 4 and page1["next"]
    page2 = (await client.get(f"/media?limit=4&cursor={page1['next']}")).json()
    assert len(page2["items"]) == 2 and page2["next"] is None
    ids = [i["id"] for i in page1["items"] + page2["items"]]
    assert ids == sorted(ids, reverse=True)
    assert (await client.get("/media?cursor=garbage!!")).status_code == 400
    victim = ids[0]
    assert (await client.delete(f"/media/{victim}")).status_code in (401, 403)
    r = await client.delete(f"/media/{victim}", headers=ADMIN)
    assert r.json() == {"id": victim, "removed": True}
    r = await client.delete(f"/media/{victim}", headers=ADMIN)  # gone already = success
    assert r.status_code == 200 and r.json()["removed"] is False
    assert (await client.get(f"/media/{victim}")).status_code == 404
    assert len(list((data_dir / "media" / "items").glob("*.thumb.webp"))) == 5


async def test_generate_needs_admin_and_validates(client, mock_http, local_missing):
    assert (await client.post("/media/generate", json={"prompt": "x"})).status_code in (401, 403)
    r = await client.post("/media/generate", json={"prompt": "x", "count": 9}, headers=ADMIN)
    assert r.status_code == 422
    r = await client.put("/media/settings", json={"local_size": "huge"}, headers=ADMIN)
    assert r.status_code == 400


async def test_cloudflare_connection_is_media_only(client, litellm, mock_http, session):
    await connect_cloudflare(client, mock_http)
    conn = (await session.execute(select(Connection).where(Connection.provider == "cloudflare"))).scalar_one()
    assert conn.meta_json["params"] == {"account_id": CF_ACCOUNT}
    assert not any(d["model_name"].startswith("cloudflare") for d in litellm.deployments())
