import random

import pytest


@pytest.fixture(autouse=True)
def fixed_random_seed():
    """Ответы бота выбираются случайно. Фиксируем генератор, чтобы тесты были стабильны."""

    random.seed(12345)
    yield
