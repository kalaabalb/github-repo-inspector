from repo_inspector.integrations.github import GitHubClient
from repo_inspector.services.ai.gemini import GeminiProvider
from repo_inspector.services.ai.provider import AIProvider
from repo_inspector.services.repositories import RepositoryService


def get_repository_service() -> RepositoryService:
    return RepositoryService(GitHubClient())


def get_ai_provider() -> AIProvider:
    return GeminiProvider()
