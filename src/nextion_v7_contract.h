// Nextion NX4827T043_011 V7 pTestRun waveform contract.
// Pure C++11 to permit host-side replay without an Arduino or running valve.
#pragma once

#include <stdint.h>

namespace NextionV7 {
// pTestRun is page 6, and waveform "s0" has component ID 10 and 4 channels.
// Traces are raw ADC scaled for visualization, NOT SVM class probabilities.
static constexpr uint8_t kTestRunWaveformComponent = 10;
static constexpr uint8_t kWaveformChannels = 4;
// Four channels correspond exactly to the sensors used in SVM30 features.
// ch0 TGS822, ch1 TGS2602, ch2 TGS816, ch3 MQ8.
static constexpr uint8_t kWaveformSensorIndices[kWaveformChannels] = {0, 6, 9, 7};
static constexpr uint8_t kStatusSlots = 8;

// ADS1115 readings are bounded to 0..32767 for this visualization only.
// The model accumulator ALWAYS receives the original, unscaled ADC readings.
inline uint8_t waveformPoint(uint16_t adc) {
  return static_cast<uint8_t>((adc > 32767u ? 32767u : adc) >> 7);
}
}  // namespace NextionV7
