import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def compile_and_run(source, include_dir):
    with tempfile.TemporaryDirectory() as tmp:
        source_file = Path(tmp) / "test.cpp"
        binary = Path(tmp) / "test"
        source_file.write_text(source)
        subprocess.run(
            ["g++", "-std=c++20", "-Wall", "-Wextra", "-I", str(include_dir),
             str(source_file), "-o", str(binary)],
            check=True,
        )
        subprocess.run([str(binary)], check=True)


class FactoryCalibrationTest(unittest.TestCase):
    def test_jig_scanner_observes_full_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            include_dir = Path(tmp)
            wifi_dir = include_dir / "esphome/components/wifi"
            core_dir = include_dir / "esphome/core"
            wifi_dir.mkdir(parents=True)
            core_dir.mkdir(parents=True)
            (core_dir / "component.h").write_text("""
#pragma once
namespace esphome {
namespace setup_priority { constexpr float AFTER_WIFI = 200.0f; }
class Component {
 public:
  virtual ~Component() = default;
  virtual void setup() {}
  virtual float get_setup_priority() const { return 0; }
};
}
""")
            (wifi_dir / "wifi_component.h").write_text("""
#pragma once
#include <string>
#include <vector>
namespace esphome::wifi {
template<typename T> using wifi_scan_vector_t = std::vector<T>;
struct WiFiScanResult {
  std::string ssid;
  std::string get_ssid() const { return ssid; }
};
class WiFiScanResultsListener {
 public:
  virtual ~WiFiScanResultsListener() = default;
  virtual void on_wifi_scan_results(const wifi_scan_vector_t<WiFiScanResult> &) = 0;
};
struct WiFiComponent {
  WiFiScanResultsListener *listener = nullptr;
  int scans = 0;
  void add_scan_results_listener(WiFiScanResultsListener *value) { listener = value; }
  void start_scanning() { scans++; }
};
inline WiFiComponent *global_wifi_component;
}
""")
            header = ROOT / "components/factory_jig/factory_jig.h"
            compile_and_run(f"""
#include <cassert>
#include "{header}"
int main() {{
  esphome::wifi::WiFiComponent wifi;
  esphome::wifi::global_wifi_component = &wifi;
  esphome::factory_jig::FactoryJig scanner;
  scanner.setup();
  assert(wifi.listener == &scanner);
  scanner.request_scan();
  assert(wifi.scans == 1 && !scanner.received_results());
  esphome::wifi::wifi_scan_vector_t<esphome::wifi::WiFiScanResult> results(25, {{"other"}});
  wifi.listener->on_wifi_scan_results(results);
  assert(scanner.received_results() && !scanner.found());
  scanner.request_scan();
  assert(!scanner.received_results());
  results.push_back({{"LOCALBYTES_230"}});
  wifi.listener->on_wifi_scan_results(results);
  assert(scanner.received_results() && scanner.found());
  scanner.reset();
  assert(!scanner.found());
}}
""", include_dir)

    def test_calculation_rejects_bad_samples_and_values(self):
        yaml = (ROOT / "localbytes-plug32.yaml").read_text()
        validation = yaml.split("  - id: calibrate\n", 1)[1]
        validation = validation.split("- lambda: |-", 1)[1].split("      - if:", 1)[0]
        validation = textwrap.dedent(validation)
        calculation = yaml.split("# RESULT:", 1)[1].split("- lambda: |-", 1)[1]
        calculation = textwrap.dedent(calculation.split("      # Write new values", 1)[0])
        compile_and_run(f"""
#include <algorithm>
#include <cassert>
#include <cmath>
#include <limits>
#include <numeric>
#include <vector>
#define id(x) x
#define ESP_LOGE(...) ((void) 0)
#define ESP_LOGI(...) ((void) 0)
struct Traits {{
  float min, max;
  float get_min_value() const {{ return min; }}
  float get_max_value() const {{ return max; }}
}};
struct Number {{ float state; Traits traits; }};
std::vector<float> cal_v_samples, cal_p_samples;
Number voltage_divider_number{{2.0f, {{1.5f, 2.5f}}}};
Number current_resistor_number{{1.0f, {{0.5f, 2.0f}}}};
float cal_new_divider, cal_new_resistor;
int cal_result;
void validate(float v_ref, float p_ref, float design_divider, float design_resistor,
              float pass_spread, float warn_spread, float scale_tolerance) {{
{validation}
}}
void calculate(float v_ref, float p_ref, float design_divider, float design_resistor,
               float pass_spread, float warn_spread, float scale_tolerance) {{
{calculation}
}}
int main() {{
  validate(230, 94.464f, 2, 1, .02f, .05f, .1f);
  assert(cal_result == 0);
  validate(230, 94.464f, 0, 1, .02f, .05f, .1f);
  assert(cal_result == 2);
  validate(230, 94.464f, 2, 1, .05f, .02f, .1f);
  assert(cal_result == 2);
  validate(std::numeric_limits<float>::quiet_NaN(), 94.464f, 2, 1, .02f, .05f, .1f);
  assert(cal_result == 2);
  cal_v_samples.assign(10, 230.0f);
  cal_p_samples.assign(10, 94.464f);
  calculate(230, 94.464f, 2, 1, .02f, .05f, .1f);
  assert(cal_result == 0 && std::abs(cal_new_divider - 2) < .001f);
  assert(std::abs(cal_new_resistor - 1) < .001f);
  cal_p_samples[0] = 98;
  calculate(230, 94.464f, 2, 1, .02f, .05f, .1f);
  assert(cal_result == 1);
  cal_p_samples[0] = 100;
  calculate(230, 94.464f, 2, 1, .02f, .05f, .1f);
  assert(cal_result == 2);
  cal_p_samples.assign(9, 94.464f);
  calculate(230, 94.464f, 2, 1, .02f, .05f, .1f);
  assert(cal_result == 2);
  cal_p_samples.assign(10, 94.464f);
  voltage_divider_number.state = std::numeric_limits<float>::quiet_NaN();
  calculate(230, 94.464f, 2, 1, .02f, .05f, .1f);
  assert(cal_result == 2);
  voltage_divider_number.state = 2;
  calculate(500, 94.464f, 2, 1, .02f, .05f, 10);
  assert(cal_result == 2);
}}
""", ROOT)


if __name__ == "__main__":
    unittest.main()
