import nonebot
import pytest
from nonebug import NONEBOT_INIT_KWARGS


def pytest_configure(config):
    config.stash[NONEBOT_INIT_KWARGS] = {
        "driver": "~none",
        "command_start": {"/", "!"},
        "superusers": {"123456789"},
        "log_level": "DEBUG",
    }
    config.addinivalue_line("markers", "live: calls the real Desearch API")


@pytest.fixture(scope="session", autouse=True)
async def after_nonebot_init(after_nonebot_init):
    assert nonebot.load_plugin("nonebot_plugin_desearch") is not None
