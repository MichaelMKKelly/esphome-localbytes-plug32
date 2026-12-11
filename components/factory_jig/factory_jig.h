#pragma once

#include "esphome/components/wifi/wifi_component.h"
#include "esphome/core/component.h"

namespace esphome::factory_jig {

class FactoryJig final : public Component, public wifi::WiFiScanResultsListener {
 public:
  void setup() override { wifi::global_wifi_component->add_scan_results_listener(this); }
  float get_setup_priority() const override { return setup_priority::AFTER_WIFI; }

  void reset() { this->found_ = false; }

  void request_scan() {
    this->received_results_ = false;
    wifi::global_wifi_component->start_scanning();
  }

  bool found() const { return this->found_; }
  bool received_results() const { return this->received_results_; }

  void on_wifi_scan_results(const wifi::wifi_scan_vector_t<wifi::WiFiScanResult> &results) override {
    this->received_results_ = true;
    for (const auto &result : results) {
      if (result.get_ssid() == "LOCALBYTES_230") {
        this->found_ = true;
        break;
      }
    }
  }

 protected:
  bool found_{false};
  bool received_results_{false};
};

}  // namespace esphome::factory_jig
