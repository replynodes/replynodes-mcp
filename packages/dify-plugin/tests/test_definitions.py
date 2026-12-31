from pathlib import Path

import yaml
from dify_plugin.entities.tool import ToolConfiguration, ToolProviderConfiguration

ROOT = Path(__file__).resolve().parent.parent


def test_manifest_fields():
    m = yaml.safe_load((ROOT / "manifest.yaml").read_text())
    assert m["author"] == "replynodes" and m["name"] == "replynodes" and m["version"] == "0.1.0"
    assert m["privacy"] == "PRIVACY.md" and (ROOT / "PRIVACY.md").exists()
    assert (ROOT / "_assets" / m["icon"]).exists()
    assert m["meta"]["runner"]["version"] == "3.12"
    assert {"en_US", "zh_Hans"} <= set(m["label"]) and {"en_US", "zh_Hans"} <= set(m["description"])


def test_provider_and_tools_parse(monkeypatch):
    monkeypatch.chdir(ROOT)  # the SDK resolves tool yaml paths relative to the plugin root
    p = yaml.safe_load((ROOT / "provider" / "replynodes.yaml").read_text())
    cfg = ToolProviderConfiguration.model_validate(p)
    cred = p["credentials_for_provider"]["replynodes_api_key"]
    assert cred["type"] == "secret-input" and cred["required"] is True
    assert len(p["tools"]) == 5
    for rel in p["tools"]:
        t = yaml.safe_load((ROOT / rel).read_text())
        ToolConfiguration.model_validate(t)
        assert (ROOT / t["extra"]["python"]["source"]).exists()
