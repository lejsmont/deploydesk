"""Check the gateway's deployment files against the code and the site's configured domain."""

import json
from pathlib import Path

import pytest
import yaml

from deploydesk_gateway.settings import Settings

ROOT = Path(__file__).resolve().parents[2]
LIVE_MODE = ROOT / "dev/live-mode"
SETTINGS = yaml.safe_load((LIVE_MODE / "gateway-env.yaml").read_text(encoding="utf-8"))
DEPLOY_SETTINGS = {
    "GATEWAY_WORKER_SECRET": "example-worker-secret-with-32-characters",
    "GATEWAY_ADDRESS_HASH_SECRET": "example-address-secret-with-32-characters",
    "GATEWAY_LIVE_SERVICE_URL": "https://live-service.example",
    "GATEWAY_LIVE_SERVICE_API_KEY": "example-api-key",
}


def test_gateway_deploy_settings_are_complete():
    """The file and the four values supplied at deploy give the gateway every setting it needs."""
    assert all(isinstance(value, str) for value in SETTINGS.values())
    assert not SETTINGS.keys() & DEPLOY_SETTINGS.keys()
    Settings.from_env(SETTINGS | DEPLOY_SETTINGS)


@pytest.mark.parametrize("name", SETTINGS)
def test_gateway_deploy_settings_each_required(name):
    """Every key in the file is read by Settings.from_env."""
    env = SETTINGS | DEPLOY_SETTINGS
    del env[name]
    with pytest.raises(ValueError, match=f"Missing or invalid gateway setting {name}$"):
        Settings.from_env(env)


def test_gateway_deploy_settings_match_service_and_site():
    """Both services use the same question limit, and the gateway accepts the site's origin."""
    service = yaml.safe_load((LIVE_MODE / "service-env.yaml").read_text(encoding="utf-8"))
    wrangler = json.loads((ROOT / "dev/demo-design/hosting/wrangler.json").read_text(encoding="utf-8"))
    (domain,) = [route["pattern"] for route in wrangler["routes"] if route.get("custom_domain") is True]
    assert SETTINGS["QUESTION_MAX_CHARS"] == service["QUESTION_MAX_CHARS"]
    assert SETTINGS["GATEWAY_ALLOWED_ORIGIN"] == "https://" + domain
    assert SETTINGS["GATEWAY_STORE"] == "firestore"
    assert SETTINGS["GATEWAY_IDENTITY_TOKEN"] == "on"


def test_gateway_cloudbuild_builds_and_pushes_the_gateway_image():
    """Cloud Build takes one image name and builds it from the gateway's own Dockerfile."""
    build = yaml.safe_load((LIVE_MODE / "gateway-cloudbuild.yaml").read_text(encoding="utf-8"))
    assert build == {
        "steps": [{"name": "gcr.io/cloud-builders/docker", "args": [
            "build", "--file", "gateway.Dockerfile", "--tag", "$_IMAGE", ".",
        ]}],
        "images": ["$_IMAGE"],
    }
