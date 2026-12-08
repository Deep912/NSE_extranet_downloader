import os
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

LIVE_BASE_URL = "https://www.connect2nse.com/extranet-api/"
UAT_BASE_URL = "https://www.devconnect2nse.com/extranet-api/"


def _final_dir() -> Path | None:
    """Second copy of downloads, without the date folder.

    Unset = data/final. FINAL_DIR=off (or empty) turns the copy off.
    """
    value = os.getenv("FINAL_DIR")
    if value is None:
        return PROJECT_ROOT / "data" / "final"
    value = value.strip()
    if value.lower() in ("", "off", "none", "no", "false"):
        return None
    path = Path(value)
    # A relative path means inside the project, wherever the app is started from.
    return path if path.is_absolute() else PROJECT_ROOT / path


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "NSE Extranet Downloader")
    database_path: Path = Path(os.getenv("DATABASE_PATH", str(PROJECT_ROOT / "data" / "nse_downloader.db")))
    download_dir: Path = Path(os.getenv("DOWNLOAD_DIR", str(PROJECT_ROOT / "storage")))
    log_level: str = os.getenv("LOG_LEVEL", "INFO").upper()
    # Daily log files (app.log, app.log.2026-11-18, ...), kept for 30 days.
    log_dir: Path = Path(os.getenv("LOG_DIR", str(PROJECT_ROOT / "logs")))
    # After each run, files are also copied to <final_dir>/<SEG>/<NSE folders>/
    # (no date folder; newer files overwrite older ones). None = no copy.
    final_dir: Path | None = _final_dir()
    nse_environment: str = os.getenv("NSE_ENVIRONMENT", "LIVE").upper()
    nse_api_version: str = os.getenv("NSE_API_VERSION", "2.0")
    nse_member_code: str = os.getenv("NSE_MEMBER_CODE", "").strip()
    nse_login_id: str = os.getenv("NSE_LOGIN_ID", "").strip()
    nse_password: str = os.getenv("NSE_PASSWORD", "")
    nse_secret_key: str = os.getenv("NSE_SECRET_KEY", "")
    nse_timeout_seconds: float = float(os.getenv("NSE_TIMEOUT_SECONDS", "30"))
    # Password for the single admin who may change schedules and folder
    # lists. Empty = no admin login; schedules are open to everyone.
    admin_password: str = os.getenv("ADMIN_PASSWORD", "")

    @property
    def nse_api_base_url(self) -> str:
        if self.nse_environment == "LIVE":
            return LIVE_BASE_URL
        if self.nse_environment == "UAT":
            return UAT_BASE_URL
        raise ValueError("NSE_ENVIRONMENT must be LIVE or UAT")

    @property
    def nse_credentials_configured(self) -> bool:
        return all((self.nse_member_code, self.nse_login_id, self.nse_password, self.nse_secret_key))


# NSE download roots configured by segment.
# Add more folder names whenever required.

DOWNLOAD_ROOTS = {
    "CM": [
        "Accounts",
        "NSP",
        "Onlinebackup",
        "Reports",
    ],
    "FO": [],
    "CD": [],
    "CO": [],
    "SLB": [],
}

settings = Settings()
