from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from omnix_cli.cli.main import app
from omnix_cli.core.local_records import LocalRecords
from omnix_cli.core.state_manager import StateManager
from omnix_cli.integrations.omnix_auth import OmnixAuthError

runner = CliRunner()


@pytest.mark.parametrize("command", ["tasks", "decisions"])
@pytest.mark.parametrize(
    "data",
    [b"{", b'{"tasks":[null],"decisions":[null]}', b'{"tasks":[{}],"decisions":[{}]}'],
)
def test_list_reports_malformed_local_records_without_changing_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str, data: bytes
) -> None:
    state = StateManager(tmp_path)
    state.init_project(project_name="Local record tests")
    ledger = LocalRecords(state).path
    ledger.write_bytes(data)

    def unexpected_api(workspace: Path) -> None:
        pytest.fail("A malformed ledger should be reported before accessing the API")

    monkeypatch.setattr(f"omnix_cli.cli.commands.{command}._api", unexpected_api)

    result = runner.invoke(app, [command, "--workspace", str(tmp_path)])

    assert result.exit_code == 1
    assert "cli_records.json" in result.stderr
    assert isinstance(result.exception, SystemExit)
    assert ledger.read_bytes() == data


@pytest.mark.parametrize("command", ["tasks", "decisions"])
def test_list_accepts_missing_and_valid_local_records(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str
) -> None:
    state = StateManager(tmp_path)
    state.init_project(project_name="Local record tests")
    local = LocalRecords(state)

    def offline_api(workspace: Path) -> None:
        raise OmnixAuthError("Not logged in")

    monkeypatch.setattr(f"omnix_cli.cli.commands.{command}._api", offline_api)
    args = [command, "--workspace", str(tmp_path)]
    assert runner.invoke(app, args).exit_code == 0
    assert not local.path.exists()
    local.add(command, "Valid record")
    result = runner.invoke(app, args)
    assert result.exit_code == 0
    assert "Valid record" in result.stdout
