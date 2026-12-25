import pytest


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    (root / "results").mkdir(parents=True)
    (root / "README.md").write_text(
        "# fastcsv\n\nParses a 1 GB file in 2.1 s.\nRequires Python 3.9+.\nUsed by 40 companies.\n"
    )
    (root / "results/bench.txt").write_text("machine: laptop\nparse 1 GB file: 2.1 s\n")
    (root / "pyproject.toml").write_text('[project]\nname = "fastcsv"\nrequires-python = ">=3.11"\n')
    (root / "bench.py").write_text("print('parse time 1.9 s')\n")
    (root / ".env").write_text("API_KEY=abc\n")
    (tmp_path / "outside.txt").write_text("secret\n")
    (root / "link.txt").symlink_to(tmp_path / "outside.txt")
    return root
