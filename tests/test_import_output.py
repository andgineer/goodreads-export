"""Test what the import prints when its output goes to a log file."""

import os
import subprocess
import sys

HEADER = "Title,Author,Book Id,My Rating,My Review,Bookshelves,ISBN,ISBN13\n"


def test_log_has_only_summary_and_author_synonym_is_applied(tmp_path):
    folder = tmp_path / "books"
    (folder / "authors").mkdir(parents=True)
    link = "https://www.goodreads.com/search?utf8=%E2%9C%93&q=x&search_type=books&search%5Bfield%5D=author"
    (folder / "authors" / "Виктор Пелевин.md").write_text(
        f"[Виктор Пелевин]({link})\n[Victor Pelevin]({link})\n\n#book/author\n", encoding="utf-8"
    )
    export = tmp_path / "export.csv"
    export.write_text(HEADER + "Some Title,Victor Pelevin,1,5,Good,read,,\n", encoding="utf-8")
    for verbose in ([], ["-v"]):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "goodreads_export.main",
                "import",
                str(folder),
                "-i",
                str(export),
                *verbose,
            ],
            capture_output=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"},
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "changed to" not in result.stdout + result.stderr
        assert "Renamed 0 authors." in result.stdout
        if not verbose:
            assert result.stderr == ""
            assert "Some Title" not in result.stdout
    assert (folder / "reviews" / "Виктор Пелевин - Some Title.md").is_file()
