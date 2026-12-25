import json

import pytest

from claimcheck.cli import main


def test_report_and_exit_code(repo, capsys):
    assert main([str(repo)]) == 1
    out = capsys.readouterr().out
    assert "1 supported, 1 contradicted, 1 not found" in out
    assert "pyproject.toml:3" in out


def test_json(repo, capsys):
    main([str(repo), "--json"])
    assert len(json.loads(capsys.readouterr().out)) == 3


def test_no_readme(tmp_path):
    with pytest.raises(SystemExit, match="No README"):
        main([str(tmp_path)])
