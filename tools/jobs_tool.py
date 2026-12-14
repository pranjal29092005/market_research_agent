"""LangChain tool wrapper around the Adzuna client."""

from langchain_core.tools import tool

from tools.adzuna_client import AdzunaClient


def build_search_jobs_tool(client: AdzunaClient):
    @tool
    def search_jobs(query: str, location: str, country: str = "gb", page: int = 1) -> list[dict]:
        """Search current public job postings by role, location, country code, and page."""
        return client.search(query=query, location=location, country=country, page=page)

    return search_jobs
