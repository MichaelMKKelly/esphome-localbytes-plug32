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
        yaml = (ROOT / "localbytes-plug32.yaml").read_text()
        scan = yaml.split("    scan_results:\n", 1)[1]
        scan = scan.split("- lambda: |-", 1)[1].split("\nsensor:\n", 1)[0]
        scan = textwrap.dedent(scan)
        compile_and_run(f"""
#include <cassert>
#include <string>
#include <vector>
#define id(x) x
namespace esphome::wifi {{
struct WiFiScanResult {{
  std::string ssid;
  std::string get_ssid() const {{ return ssid; }}
}};
struct WiFiComponent {{
  std::vector<WiFiScanResult> results;
  const std::vector<WiFiScanResult> &get_scan_result() const {{ return results; }}
}};
inline WiFiComponent *global_wifi_component;
}}
bool jig_scanning = false, jig_scan_received = false, jig_found = false;
void on_scan() {{
{scan}
}}
int main() {{
  esphome::wifi::WiFiComponent wifi;
  esphome::wifi::global_wifi_component = &wifi;
  wifi.results.assign(25, {{"other"}});
  wifi.results.push_back({{"LOCALBYTES_230"}});
  on_scan();
  assert(!jig_scan_received && !jig_found);
  jig_scanning = true;
  wifi.results.pop_back();
  on_scan();
  assert(jig_scan_received && !jig_found);
  jig_scan_received = false;
  wifi.results.push_back({{"LOCALBYTES_230"}});
  on_scan();
  assert(jig_scan_received && jig_found);
}}
""", ROOT)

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
