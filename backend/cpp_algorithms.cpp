#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <pybind11/numpy.h>
#include <vector>
#include <cmath>
#include <algorithm>
#include <string>
#include <numeric>
#include <stdexcept>

namespace py = pybind11;

namespace {

double safe_divide(double a, double b, double default_val = 0.0) {
    return b == 0.0 ? default_val : a / b;
}

double calculate_mean(const std::vector<double>& arr) {
    if (arr.empty()) return 0.0;
    double sum = std::accumulate(arr.begin(), arr.end(), 0.0);
    return sum / static_cast<double>(arr.size());
}

double calculate_std(const std::vector<double>& arr) {
    if (arr.size() < 2) return 0.0;
    double mean = calculate_mean(arr);
    double sq_sum = 0.0;
    for (double val : arr) {
        double diff = val - mean;
        sq_sum += diff * diff;
    }
    return std::sqrt(sq_sum / static_cast<double>(arr.size()));
}

double calculate_variance(const std::vector<double>& arr) {
    if (arr.size() < 2) return 0.0;
    double mean = calculate_mean(arr);
    double sq_sum = 0.0;
    for (double val : arr) {
        double diff = val - mean;
        sq_sum += diff * diff;
    }
    return sq_sum / static_cast<double>(arr.size() - 1);
}

double find_max(const std::vector<double>& arr) {
    if (arr.empty()) return 0.0;
    return *std::max_element(arr.begin(), arr.end());
}

double find_min(const std::vector<double>& arr) {
    if (arr.empty()) return 0.0;
    return *std::min_element(arr.begin(), arr.end());
}

}

namespace cpp_algo {

double _calculate_sma(const std::vector<double>& values, int period) {
    if (values.empty()) return 0.0;
    if (static_cast<int>(values.size()) < period) {
        return values.back();
    }
    double sum = 0.0;
    for (int i = values.size() - period; i < static_cast<int>(values.size()); ++i) {
        sum += values[i];
    }
    return sum / static_cast<double>(period);
}

double _calculate_ema(const std::vector<double>& values, int period) {
    if (values.empty()) return 0.0;
    if (static_cast<int>(values.size()) < period) {
        return values.back();
    }
    double alpha = 2.0 / (static_cast<double>(period) + 1.0);
    double ema = values[0];
    for (size_t i = 1; i < values.size(); ++i) {
        ema = alpha * values[i] + (1.0 - alpha) * ema;
    }
    return ema;
}

std::pair<std::vector<int>, std::vector<int>> _find_local_extrema(
    const std::vector<double>& values, 
    int lookback
) {
    std::vector<int> highs;
    std::vector<int> lows;
    
    int n = static_cast<int>(values.size());
    if (n <= 2 * lookback) return {highs, lows};
    
    for (int i = lookback; i < n - lookback; ++i) {
        bool is_high = true;
        bool is_low = true;
        
        for (int j = 1; j <= lookback; ++j) {
            if (values[i] < values[i - j] || values[i] < values[i + j]) {
                is_high = false;
            }
            if (values[i] > values[i - j] || values[i] > values[i + j]) {
                is_low = false;
            }
        }
        
        if (is_high) highs.push_back(i);
        if (is_low) lows.push_back(i);
    }
    
    return {highs, lows};
}

std::string support_resistance(
    const std::vector<double>& close,
    const std::vector<double>& high,
    const std::vector<double>& low
) {
    try {
        if (close.size() < 10 || high.size() < 10 || low.size() < 10) {
            return "hold";
        }
        
        auto extrema = _find_local_extrema(high, 3);
        auto& highs = extrema.first;
        auto& lows = extrema.second;
        
        if (lows.size() < 2 || highs.size() < 2) {
            return "hold";
        }
        
        double recent_support = low[lows.back()];
        double recent_resistance = high[highs.back()];
        double current_price = close.back();
        
        double dist_to_support = (current_price - recent_support) / current_price;
        double dist_to_resistance = (recent_resistance - current_price) / current_price;
        
        if (dist_to_support < 0.02) {
            return "buy";
        } else if (dist_to_resistance < 0.02) {
            return "sell";
        } else if (dist_to_support < dist_to_resistance) {
            return "buy";
        } else {
            return "sell";
        }
    } catch (...) {
        return "hold";
    }
}

std::string pivot_points(
    const std::vector<double>& high,
    const std::vector<double>& low,
    const std::vector<double>& close
) {
    try {
        if (high.size() < 2 || low.size() < 2 || close.size() < 2) {
            return "hold";
        }
        
        double h = high[high.size() - 2];
        double l = low[low.size() - 2];
        double c = close[close.size() - 2];
        
        double pivot = (h + l + c) / 3.0;
        double r1 = 2.0 * pivot - l;
        double s1 = 2.0 * pivot - h;
        double r2 = pivot + (h - l);
        double s2 = pivot - (h - l);
        
        double current_close = close.back();
        
        if (current_close > r2) {
            return "buy";
        } else if (current_close < s2) {
            return "sell";
        } else if (current_close > r1) {
            return "buy";
        } else if (current_close < s1) {
            return "sell";
        } else {
            return "hold";
        }
    } catch (...) {
        return "hold";
    }
}

std::string fibonacci_retracement(
    const std::vector<double>& close,
    const std::vector<double>& high,
    const std::vector<double>& low
) {
    try {
        if (high.size() < 2 || close.size() < 2) {
            return "hold";
        }
        
        size_t lookback = std::min(static_cast<size_t>(20), high.size());
        std::vector<double> high_slice(high.end() - static_cast<long long>(lookback), high.end());
        std::vector<double> low_slice(low.end() - static_cast<long long>(lookback), low.end());
        
        double swing_high = find_max(high_slice);
        double swing_low = find_min(low_slice);
        
        double diff = swing_high - swing_low;
        double current_price = close.back();
        
        double levels[] = {0.236, 0.382, 0.500, 0.618, 0.786};
        
        for (double level : levels) {
            double level_price = swing_low + diff * level;
            if (std::abs(current_price - level_price) / current_price < 0.01) {
                if (level <= 0.618) {
                    return "buy";
                } else {
                    return "sell";
                }
            }
        }
        
        if (current_price > swing_high * 0.99) {
            return "sell";
        } else if (current_price < swing_low * 1.01) {
            return "buy";
        } else {
            return "hold";
        }
    } catch (...) {
        return "hold";
    }
}

std::string bollinger_bands(
    const std::vector<double>& close,
    int period,
    double num_std
) {
    try {
        if (close.size() < static_cast<size_t>(period)) {
            return "hold";
        }
        
        std::vector<double> recent(close.end() - period, close.end());
        double ma = calculate_mean(recent);
        double std_dev = calculate_std(recent);
        
        double upper = ma + num_std * std_dev;
        double lower = ma - num_std * std_dev;
        
        double current = close.back();
        
        if (current < lower) {
            return "buy";
        } else if (current > upper) {
            return "sell";
        } else if (current > ma) {
            return "buy";
        } else {
            return "sell";
        }
    } catch (...) {
        return "hold";
    }
}

std::string rsi(
    const std::vector<double>& close,
    int period
) {
    try {
        if (close.size() < static_cast<size_t>(period + 1)) {
            return "hold";
        }
        
        double avg_gain = 0.0;
        double avg_loss = 0.0;
        
        for (size_t i = close.size() - period; i < close.size(); ++i) {
            double change = close[i] - close[i - 1];
            if (change > 0) {
                avg_gain += change;
            } else {
                avg_loss += std::abs(change);
            }
        }
        
        avg_gain /= static_cast<double>(period);
        avg_loss /= static_cast<double>(period);
        
        if (avg_loss == 0.0) {
            return "buy";
        }
        
        double rs = avg_gain / avg_loss;
        double rsi = 100.0 - (100.0 / (1.0 + rs));
        
        if (rsi < 30.0) {
            return "buy";
        } else if (rsi > 70.0) {
            return "sell";
        } else {
            return "hold";
        }
    } catch (...) {
        return "hold";
    }
}

std::string macd(
    const std::vector<double>& close,
    int fast_period,
    int slow_period,
    int signal_period
) {
    try {
        if (close.size() < static_cast<size_t>(slow_period + signal_period)) {
            return "hold";
        }
        
        double fast_ema = _calculate_ema(close, fast_period);
        
        std::vector<double> slow_data(close.end() - slow_period, close.end());
        double slow_ema = _calculate_ema(slow_data, slow_period);
        
        double macd_line = fast_ema - slow_ema;
        
        double signal = 0.0;
        
        if (macd_line > 0) {
            return "buy";
        } else if (macd_line < 0) {
            return "sell";
        } else {
            return "hold";
        }
    } catch (...) {
        return "hold";
    }
}

std::string stochastic(
    const std::vector<double>& close,
    const std::vector<double>& high,
    const std::vector<double>& low,
    int k_period,
    int d_period
) {
    try {
        if (close.size() < static_cast<size_t>(k_period) ||
            high.size() < static_cast<size_t>(k_period) ||
            low.size() < static_cast<size_t>(k_period)) {
            return "hold";
        }
        
        std::vector<double> recent_close(close.end() - k_period, close.end());
        std::vector<double> recent_high(high.end() - k_period, high.end());
        std::vector<double> recent_low(low.end() - k_period, low.end());
        
        double highest_high = find_max(recent_high);
        double lowest_low = find_min(recent_low);
        
        double current_close = close.back();
        
        if (highest_high == lowest_low) {
            return "hold";
        }
        
        double k = 100.0 * ((current_close - lowest_low) / (highest_high - lowest_low));
        
        if (k < 20.0) {
            return "buy";
        } else if (k > 80.0) {
            return "sell";
        } else {
            return "hold";
        }
    } catch (...) {
        return "hold";
    }
}

// ============ ADDITIONAL INDICATORS ============

double _calculate_atr(
    const std::vector<double>& high,
    const std::vector<double>& low,
    const std::vector<double>& close,
    int period
) {
    if (high.size() < 2 || low.size() < 2 || close.size() < 2) return 0.0;
    if (static_cast<int>(high.size()) < period) return 0.0;
    
    std::vector<double> tr(close.size() - 1);
    for (size_t i = 1; i < close.size(); ++i) {
        double high_low = high[i] - low[i];
        double high_prev = std::abs(high[i] - close[i-1]);
        double low_prev = std::abs(low[i] - close[i-1]);
        tr[i-1] = std::max({high_low, high_prev, low_prev});
    }
    
    // Return ATR as mean of last 'period' values
    size_t start = tr.size() > static_cast<size_t>(period) ? tr.size() - period : 0;
    double sum = 0.0;
    int count = 0;
    for (size_t i = start; i < tr.size(); ++i) {
        sum += tr[i];
        count++;
    }
    return count > 0 ? sum / count : 0.0;
}

double _calculate_vwap(
    const std::vector<double>& high,
    const std::vector<double>& low,
    const std::vector<double>& close,
    const std::vector<double>& volume
) {
    if (high.size() < 2 || low.size() < 2 || close.size() < 2 || volume.size() < 2) return 0.0;
    if (high.size() != low.size() || high.size() != close.size() || high.size() != volume.size()) return 0.0;
    
    double sum_pv = 0.0;
    double sum_vol = 0.0;
    
    for (size_t i = 0; i < high.size(); ++i) {
        double typical_price = (high[i] + low[i] + close[i]) / 3.0;
        sum_pv += typical_price * volume[i];
        sum_vol += volume[i];
    }
    
    return sum_vol > 0.0 ? sum_pv / sum_vol : 0.0;
}

// Volume profile (Point of Control)
std::pair<double, std::vector<double>> _calculate_volume_profile(
    const std::vector<double>& close,
    const std::vector<double>& high,
    const std::vector<double>& low,
    const std::vector<double>& volume,
    int num_bins
) {
    if (close.size() < 2 || high.size() < 2 || low.size() < 2 || volume.size() < 2) {
        return {0.0, std::vector<double>()};
    }
    if (high.size() != low.size() || high.size() != volume.size()) {
        return {0.0, std::vector<double>()};
    }
    
    double min_price = find_min(low);
    double max_price = find_max(high);
    double price_range = max_price - min_price;
    
    if (price_range == 0.0) return {min_price, std::vector<double>(num_bins, 0.0)};
    
    double bin_size = price_range / static_cast<double>(num_bins);
    std::vector<double> volume_profile(num_bins, 0.0);
    
    for (size_t i = 0; i < close.size(); ++i) {
        int bin_idx = static_cast<int>((close[i] - min_price) / bin_size);
        bin_idx = std::max(0, std::min(bin_idx, num_bins - 1));
        volume_profile[bin_idx] += volume[i];
    }
    
    // Find POC (Point of Control - bin with max volume)
    double poc_price = min_price;
    double max_vol = 0.0;
    for (int i = 0; i < num_bins; ++i) {
        if (volume_profile[i] > max_vol) {
            max_vol = volume_profile[i];
            poc_price = min_price + bin_size * (static_cast<double>(i) + 0.5);
        }
    }
    
    return {poc_price, volume_profile};
}

// ============ DICT-BASED FUNCTIONS ============

std::string calculate_signal_dict(
    const std::vector<double>& data_close,
    const std::vector<double>& data_high,
    const std::vector<double>& data_low,
    const std::vector<double>& data_open,
    const std::vector<double>& data_volume,
    const std::string& indicator
) {
    try {
        if (indicator == "support_resistance") {
            return support_resistance(data_close, data_high, data_low);
        } else if (indicator == "pivot_points") {
            return pivot_points(data_high, data_low, data_close);
        } else if (indicator == "fibonacci_retracement") {
            return fibonacci_retracement(data_close, data_high, data_low);
        } else if (indicator == "bollinger_bands") {
            return bollinger_bands(data_close, 20, 2.0);
        } else if (indicator == "rsi") {
            return rsi(data_close, 14);
        } else if (indicator == "macd") {
            return macd(data_close, 12, 26, 9);
        } else if (indicator == "stochastic") {
            return stochastic(data_close, data_high, data_low, 14, 3);
        } else if (indicator == "volume_profile") {
            if (data_volume.size() < 2) return "hold";
            auto volume_prof_result = _calculate_volume_profile(data_close, data_high, data_low, data_volume, 10);
            double poc = volume_prof_result.first;
            double current = data_close.back();
            if (current < poc * 0.98) return "buy";
            else if (current > poc * 1.02) return "sell";
            else return "hold";
        } else if (indicator == "vwap") {
            if (data_volume.size() < 2) return "hold";
            double vwap = _calculate_vwap(data_high, data_low, data_close, data_volume);
            double current = data_close.back();
            if (current > vwap * 1.005) return "buy";
            else if (current < vwap * 0.995) return "sell";
            else return "hold";
        }
        return "hold";
    } catch (...) {
        return "hold";
    }
}

}

PYBIND11_MODULE(cpp_algorithms, m) {
    m.doc() = "High-performance C++ trading algorithms";
    
    m.def("_calculate_sma", &cpp_algo::_calculate_sma,
          "Calculate Simple Moving Average",
          py::arg("values"), py::arg("period"));
    
    m.def("_calculate_ema", &cpp_algo::_calculate_ema,
          "Calculate Exponential Moving Average",
          py::arg("values"), py::arg("period"));
    
    m.def("_find_local_extrema", &cpp_algo::_find_local_extrema,
          "Find local highs and lows",
          py::arg("values"), py::arg("lookback"));
    
    m.def("support_resistance", &cpp_algo::support_resistance,
          "Identify support and resistance levels",
          py::arg("close"), py::arg("high"), py::arg("low"));
    
    m.def("pivot_points", &cpp_algo::pivot_points,
          "Standard Pivot Points",
          py::arg("high"), py::arg("low"), py::arg("close"));
    
    m.def("fibonacci_retracement", &cpp_algo::fibonacci_retracement,
          "Fibonacci Retracement Levels",
          py::arg("close"), py::arg("high"), py::arg("low"));
    
    m.def("bollinger_bands", &cpp_algo::bollinger_bands,
          "Bollinger Bands calculation",
          py::arg("close"), py::arg("period") = 20, py::arg("num_std") = 2.0);
    
    m.def("rsi", &cpp_algo::rsi,
          "RSI indicator",
          py::arg("close"), py::arg("period") = 14);
    
    m.def("macd", &cpp_algo::macd,
          "MACD calculation",
          py::arg("close"), py::arg("fast_period") = 12, 
          py::arg("slow_period") = 26, py::arg("signal_period") = 9);
    
    m.def("stochastic", &cpp_algo::stochastic,
          "Stochastic oscillator",
          py::arg("close"), py::arg("high"), py::arg("low"),
          py::arg("k_period") = 14, py::arg("d_period") = 3);
    
    m.def("calculate_sma_dict", [](const std::vector<double>& data, const std::string& key, int period) -> double {
        return cpp_algo::_calculate_sma(data, period);
    }, "Calculate SMA from dict data",
       py::arg("data"), py::arg("key"), py::arg("period"));
    
    m.def("_calculate_atr", &cpp_algo::_calculate_atr,
          "Calculate Average True Range",
          py::arg("high"), py::arg("low"), py::arg("close"), py::arg("period"));
    
    m.def("_calculate_vwap", &cpp_algo::_calculate_vwap,
          "Calculate Volume Weighted Average Price",
          py::arg("high"), py::arg("low"), py::arg("close"), py::arg("volume"));
    
    m.def("_calculate_volume_profile", &cpp_algo::_calculate_volume_profile,
          "Calculate Volume Profile",
          py::arg("close"), py::arg("high"), py::arg("low"), py::arg("volume"), py::arg("num_bins") = 10);
    
    m.def("calculate_signal_dict", &cpp_algo::calculate_signal_dict,
          "Calculate signal from dict data",
          py::arg("data_close"), py::arg("data_high"), py::arg("data_low"),
          py::arg("data_open"), py::arg("data_volume"), py::arg("indicator"));
}