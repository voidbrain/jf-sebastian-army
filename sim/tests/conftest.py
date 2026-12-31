import pytest


def pytest_addoption(parser):
    parser.addoption("--seeds", type=int, default=20, help="varied runs of each scenario; CI takes all 20")


@pytest.fixture
def seeds(request) -> int:
    return request.config.getoption("--seeds")
