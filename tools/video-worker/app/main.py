from pathlib import Path

from fastapi import FastAPI

from app.engine import Engine, engine_from_env


def create_app(
    engine: Engine,
    api_key: str,
    max_pending: int = 1,
    work_dir: Path | None = None,
) -> FastAPI:
    return FastAPI()


def app_from_env() -> FastAPI:
    return create_app(engine_from_env(), api_key="")
