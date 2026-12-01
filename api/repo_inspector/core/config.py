from dataclasses import dataclass
import os


def _csv_origins(value: str) -> tuple[str, ...]:
    return tuple(
        origin.strip().rstrip("/")
        for origin in value.split(",")
        if origin.strip()
    )


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "github-repo-inspector-api")
    github_api_base_url: str = "https://api.github.com"
    # Optional. Unauthenticated GitHub API use is limited to 60 requests/hour per IP; a token
    # (no scopes needed for public repositories) raises that to 5,000.
    github_token: str | None = os.getenv("GITHUB_TOKEN") or None
    github_timeout_seconds: float = 10.0
    github_max_tree_paths: int = 2000
    github_max_config_files: int = 12
    github_max_config_file_bytes: int = 32_768
    github_max_total_config_bytes: int = 131_072
    # Conservative defaults keep source inspection useful without turning the
    # inspector into a repository downloader.
    github_max_source_files: int = 24
    github_max_source_file_bytes: int = 16_384
    github_max_total_source_bytes: int = 131_072
    github_max_source_directories: int = 12
    github_max_archive_bytes: int = 32 * 1024 * 1024
    # Local folder / ZIP analysis (works offline).
    local_max_archive_bytes: int = 25 * 1024 * 1024
    local_max_archive_entries: int = 20_000
    local_max_walk_files: int = 20_000
    github_max_archive_members: int = 10_000
    github_max_archive_uncompressed_bytes: int = 256 * 1024 * 1024
    cors_allowed_origins: tuple[str, ...] = _csv_origins(
        os.getenv(
            "CORS_ALLOWED_ORIGINS",
            "http://localhost:3000,http://localhost:5000,http://localhost:8080,http://127.0.0.1:3000,http://127.0.0.1:5000,http://127.0.0.1:8080",
        )
    )
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY") or None
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
    gemini_max_output_tokens: int = 1200


settings = Settings()
