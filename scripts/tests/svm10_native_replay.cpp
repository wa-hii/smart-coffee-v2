// Native STRICT 10- or 30-cycle replay of the production feature extractor
// and SVM implementation. No sensor, valve, USB, Nextion or Raspberry Pi.
#include "embedded_svm30_features.h"
#include "embedded_svm30_classifier.h"
#include <cmath>
#include <cstdio>
#include <iostream>
#include <iomanip>

int main() {
  using namespace EmbeddedSvm30;
  Features features;
  for (int n = 0; n < kSamples; ++n) {
    int cycle = 0, phase = -1, index = 0;
    if (!(std::cin >> cycle >> phase >> index)) return 10;
    uint16_t adc[10] = {};
    for (int i = 0; i < 10; ++i) {
      int value = -1;
      if (!(std::cin >> value) || value < 0 || value > 32767) return 11;
      adc[i] = static_cast<uint16_t>(value);
    }
    if (cycle < 1 || cycle > kCycles || (phase != 0 && phase != 1) ||
        !features.add(adc, static_cast<uint8_t>(cycle),
                      static_cast<Phase>(phase),
                      static_cast<uint8_t>(index))) return 12;
  }
  std::string extra;
  if (std::cin >> extra) return 13;
  if (!features.complete()) return 14;
  float raw[kNumFeatures] = {};
  if (!features.copyFeatures(raw)) return 15;
  uint8_t voteMargin = 0;
  float scores[3] = {};
  const RoastClass pred = Classifier::predict(raw, &voteMargin, scores);
  if (pred == INVALID) return 16;
  std::cout << "{\"roast\":\"" << Classifier::label(pred)
            << "\",\"cycles\":" << static_cast<int>(kCycles)
            << ",\"samples\":" << kSamples
            << ",\"vote_margin\":" << static_cast<int>(voteMargin)
            << ",\"scores\":[" << std::setprecision(9) << scores[0]
            << "," << scores[1] << "," << scores[2] << "],\"features\":[";
  for (int i = 0; i < kNumFeatures; ++i)
    std::cout << (i == 0 ? "" : ",") << std::setprecision(9) << raw[i];
  std::cout << "]}\n";
  return 0;
}
