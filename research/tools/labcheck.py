"""Check the committed lab structure and TOML syntax. Does not call a model."""
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parents[2]
ROLES = {"literature", "scientist", "architect", "engineer", "benchmark", "adversarial", "verifier", "writer"}

def main():
    config = tomllib.loads((ROOT / ".codex/config.toml").read_text())
    assert config["agents"]["enabled"] is True
    assert config["agents"]["max_concurrent_threads_per_session"] == 6
    found = set()
    for p in (ROOT / ".codex/agents").glob("*.toml"):
        a = tomllib.loads(p.read_text())
        assert all(a.get(k) for k in ("name", "description", "developer_instructions")), p
        assert a["name"] == p.stem
        found.add(a["name"])
    assert found == ROLES, found
    for p in ("AGENTS.md", "research/WORKFLOW.md", "research/README.md",
              "research/prompts/01-discovery.md", "research/templates/run.md"):
        assert (ROOT / p).is_file(), p
    print(f"PASS: {len(found)} custom agent definitions, project config, and core lab files.")

if __name__ == "__main__":
    main()
