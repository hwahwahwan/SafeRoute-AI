import pickle
import pytest
from scripts.preprocess_dongdaemun import GRAPH_CACHE


@pytest.fixture(scope='session')
def graph():
    with GRAPH_CACHE.open('rb') as f:
        return pickle.load(f)
