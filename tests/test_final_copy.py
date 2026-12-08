import pytest

from app import config
from app.database import init_db
from app.services.download_history import DownloadHistory
from app.services.downloader import DownloaderService

from test_download_history import DATE, FakeNSE


LATER_SAME_DAY = "2026-11-13T15:00:00.000+00:00"


@pytest.fixture
def setup(tmp_path):
    database_path = tmp_path / "t.db"
    init_db(database_path)
    nse = FakeNSE()
    downloader = DownloaderService(
        download_root=tmp_path / "downloads",
        catalogue_service=object(),
        client_factory=nse,
        history=DownloadHistory(database_path),
        final_root=tmp_path / "final",
    )
    return downloader, nse, tmp_path


def test_run_copies_files_to_final_without_date_folder(setup):
    downloader, nse, tmp = setup

    result = downloader.download_folders("CM", ["/Reports"], DATE)

    assert result["final_copied"] == 2
    final = tmp / "final" / "CM"
    assert (final / "Reports" / "a.csv").read_bytes() == b"content of a.csv"
    assert (final / "Reports" / "Sub" / "b.csv").read_bytes() == b"content of b.csv"
    # The dated copy is still there, and nothing for other dates is copied.
    assert (tmp / "downloads" / "CM" / "13112026" / "Reports" / "a.csv").is_file()
    assert not (final / "Reports" / "old.csv").exists()
    assert not list(final.rglob("*.part"))


def test_no_final_copy_when_turned_off(tmp_path):
    database_path = tmp_path / "t.db"
    init_db(database_path)
    downloader = DownloaderService(
        download_root=tmp_path / "downloads",
        catalogue_service=object(),
        client_factory=FakeNSE(),
        history=DownloadHistory(database_path),
    )

    result = downloader.download_folders("CM", ["/Reports"], DATE)

    assert result["downloaded"] == 2
    assert result["final_copied"] == 0
    assert not (tmp_path / "final").exists()


def test_changed_file_overwrites_final_and_other_files_are_kept(setup):
    downloader, nse, tmp = setup
    downloader.download_folders("CM", ["/Reports"], DATE)
    keep = tmp / "final" / "CM" / "Reports" / "mine.txt"
    keep.write_text("not from NSE")

    nse.set_last_updated("a.csv", LATER_SAME_DAY)
    nse.contents["a.csv"] = b"new content"
    downloader.download_folders("CM", ["/Reports"], DATE)

    final = tmp / "final" / "CM" / "Reports"
    # Final has the newest file under NSE's name...
    assert (final / "a.csv").read_bytes() == b"new content"
    assert not list(final.glob("a_*.csv"))
    # ...while the dated folder keeps both versions.
    dated = tmp / "downloads" / "CM" / "13112026" / "Reports"
    assert len(list(dated.glob("a*.csv"))) == 2
    assert keep.read_text() == "not from NSE"


def test_retried_file_reaches_final(setup):
    downloader, nse, tmp = setup
    nse.failing_files = {"a.csv"}
    first = downloader.download_folders("CM", ["/Reports"], DATE)
    final_a = tmp / "final" / "CM" / "Reports" / "a.csv"
    assert first["failed_files"] == 1
    assert not final_a.exists()

    nse.failing_files = set()
    retry = downloader.retry_run(first["run_id"])

    assert retry["final_copied"] == 1
    assert final_a.read_bytes() == b"content of a.csv"


def test_files_from_history_fill_gaps_but_never_overwrite(setup):
    downloader, nse, tmp = setup
    downloader.download_folders("CM", ["/Reports"], DATE)
    final = tmp / "final" / "CM" / "Reports"
    (final / "Sub" / "b.csv").unlink()
    (final / "a.csv").write_bytes(b"edited in final")

    again = downloader.download_folders("CM", ["/Reports"], DATE)

    assert again["already_downloaded"] == 2
    assert nse.download_calls.count("/Reports/a.csv") == 1  # not downloaded again
    assert (final / "Sub" / "b.csv").read_bytes() == b"content of b.csv"
    assert (final / "a.csv").read_bytes() == b"edited in final"


def test_copy_failure_does_not_fail_the_run(setup, monkeypatch):
    downloader, nse, tmp = setup

    def broken(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr("app.services.downloader.shutil.copyfile", broken)

    result = downloader.download_folders("CM", ["/Reports"], DATE)

    assert result["status"] == "completed"
    assert result["final_failed"] == 2
    assert not list((tmp / "final").rglob("*.part"))


def test_single_file_download_is_copied_too(setup):
    downloader, nse, tmp = setup
    result = downloader.download_file("CM", "/Reports", "a.csv")

    assert result["status"] == "downloaded"
    assert (tmp / "final" / "CM" / "Reports" / "a.csv").is_file()


@pytest.mark.parametrize("value, expected", [
    (None, config.PROJECT_ROOT / "data" / "final"),
    ("", None),
    ("off", None),
    ("copies/final", config.PROJECT_ROOT / "copies" / "final"),
    ("D:\\NSE\\final", config.Path("D:\\NSE\\final")),
])
def test_final_dir_setting(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("FINAL_DIR", raising=False)
    else:
        monkeypatch.setenv("FINAL_DIR", value)
    assert config._final_dir() == expected
