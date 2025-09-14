import os
from dataclasses import dataclass
from dotenv import load_dotenv


@dataclass
class Settings:
    openai_api_key: str
    tavily_api_key: str | None
    serpapi_api_key: str | None
    serper_api_key: str | None
    exa_api_key: str | None
    database_path: str
    results_per_query: int
    max_pages: int
    time_range: str
    log_file: str


def get_settings() -> Settings:
    load_dotenv()
    openai_api_key = os.getenv("OPENAI_API_KEY", "")
    tavily_api_key = os.getenv("TAVILY_API_KEY")
    serpapi_api_key = os.getenv("SERPAPI_API_KEY")
    serper_api_key = os.getenv("SERPER_API_KEY")
    exa_api_key = os.getenv("EXA_API_KEY")

    db_path = os.getenv("DATABASE_PATH", "./data/leads.db")
    if not os.path.isabs(db_path):
        db_path = os.path.abspath(os.path.join(os.getcwd(), db_path))

    results_per_query = int(os.getenv("RESULTS_PER_QUERY", "6"))
    max_pages = int(os.getenv("MAX_PAGES", "12"))
    time_range = (os.getenv("TIME_RANGE", "month") or "month").lower()
    log_file = os.getenv("LOG_FILE", "./logs/fae.log")
    if not os.path.isabs(log_file):
        log_file = os.path.abspath(os.path.join(os.getcwd(), log_file))

    return Settings(
        openai_api_key=openai_api_key,
        tavily_api_key=tavily_api_key,
        serpapi_api_key=serpapi_api_key,
        serper_api_key=serper_api_key,
        exa_api_key=exa_api_key,
        database_path=db_path,
        results_per_query=results_per_query,
        max_pages=max_pages,
        time_range=time_range,
        log_file=log_file,
    )
