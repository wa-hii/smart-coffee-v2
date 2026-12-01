// Native model-only parity for 4-sensor 30-feature retrained SVM10.
// No Arduino, serial, actuator, HMI, or dataset access.
#include "embedded_svm30_classifier.h"
#include <iostream>
#include <iomanip>

int main() {
  using namespace EmbeddedSvm30;
  std::cout << std::setprecision(9);
  for (;;) {
    float f[kNumFeatures] = {};
    if (!(std::cin >> f[0])) {
      if (std::cin.eof()) return 0;
      return 2;
    }
    for (unsigned i = 1; i < kNumFeatures; ++i)
      if (!(std::cin >> f[i])) return 3;
    float pairs[3] = {};
    uint8_t margin = 0;
    RoastClass prediction = Classifier::predict(f, &margin, pairs);
    if (prediction == INVALID) return 4;
    std::cout << Classifier::label(prediction)
              << " " << int(margin)
              << " " << pairs[0]
              << " " << pairs[1]
              << " " << pairs[2] << "\n";
  }
}
