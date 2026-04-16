
import sys
import pytest
sys.path.insert(0, 'codefile/codefile')
from backend.algorithms import support_resistance, pivot_points, accelerator_oscillator, awesome_oscillator

@pytest.fixture
def test_data():
    return {
        "open": [100, 101, 102, 101, 103, 104, 103, 105, 106, 105, 107, 108, 107, 109, 110, 109, 111, 112, 111, 113],
        "high": [102, 103, 104, 103, 105, 106, 105, 107, 108, 107, 109, 110, 109, 111, 112, 111, 113, 114, 113, 115],
        "low": [99, 100, 101, 100, 102, 103, 102, 104, 105, 104, 106, 107, 106, 108, 109, 108, 110, 111, 110, 112],
        "close": [101, 102, 101, 103, 104, 103, 105, 106, 105, 107, 108, 107, 109, 110, 109, 111, 112, 111, 113, 114],
        "volume": [1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700, 1800, 1900, 2000, 2100, 2200, 2300, 2400, 2500, 2600, 2700, 2800, 2900]
    }

def test_support_resistance(test_data):
    signal = support_resistance(test_data)
    assert signal in ["buy", "sell", "hold"]

def test_pivot_points(test_data):
    signal = pivot_points(test_data)
    assert signal in ["buy", "sell", "hold"]

def test_accelerator_oscillator(test_data):
    signal = accelerator_oscillator(test_data)
    assert signal in ["buy", "sell", "hold"]

def test_awesome_oscillator(test_data):
    signal = awesome_oscillator(test_data)
    assert signal in ["buy", "sell", "hold"]

def test_empty_data():
    empty = {"open": [], "high": [], "low": [], "close": [], "volume": []}
    assert support_resistance(empty) == "hold"
    assert pivot_points(empty) == "hold"
    assert accelerator_oscillator(empty) == "hold"
    assert awesome_oscillator(empty) == "hold"
