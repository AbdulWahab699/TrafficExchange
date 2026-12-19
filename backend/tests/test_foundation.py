import asyncio
import sys
from importlib import import_module
from pathlib import Path

import pytest


def test_isolated_environment() -> None:
    assert sys.version_info >= (3, 11)
    assert sys.prefix != sys.base_prefix
    assert Path(sys.prefix).resolve() == Path(__file__).resolve().parents[2] / ".venv"


@pytest.mark.parametrize("name", ["app", "fastapi", "uvicorn", "pydantic", "httpx"])
def test_import(name: str) -> None:
    assert import_module(name).__name__ == name


@pytest.mark.asyncio
async def test_async_runner() -> None:
    loop = asyncio.get_running_loop()
    await asyncio.sleep(0)
    assert asyncio.get_running_loop() is loop
