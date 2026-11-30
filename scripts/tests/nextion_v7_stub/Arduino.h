#pragma once

// Minimal, host-only fake of the HardwareSerial calls used by
// NextionTransport. Never compiled into the AVR production firmware.
#include <stddef.h>
#include <stdint.h>
#include <deque>
#include <string>
#include <type_traits>
#include <vector>

#define F(value) (value)

class HardwareSerial {
 public:
  void begin(uint32_t baud) { baud_ = baud; }
  int availableForWrite() const { return freeSlots_; }
  void setAvailableForWrite(int slots) { freeSlots_ = slots; }
  int available() const { return static_cast<int>(rx_.size()); }
  int read() {
    if (rx_.empty()) return -1;
    uint8_t value = rx_.front();
    rx_.pop_front();
    return value;
  }
  void feed(const std::string &value) {
    for (unsigned char c : value) rx_.push_back(c);
  }
  void feed(uint8_t byte) { rx_.push_back(byte); }
  size_t write(uint8_t value) {
    tx_.push_back(value);
    return 1;
  }
  size_t print(const char *value) {
    size_t n = 0;
    while (*value) {
      write(static_cast<uint8_t>(*value++));
      ++n;
    }
    return n;
  }
  size_t print(char value) { return write(static_cast<uint8_t>(value)); }
  template <typename Number>
  typename std::enable_if<std::is_integral<Number>::value, size_t>::type
  print(Number value) {
    return print(std::to_string(static_cast<unsigned long>(value)).c_str());
  }
  void clear() { tx_.clear(); }
  std::string sent() const {
    return std::string(tx_.begin(), tx_.end());
  }
  uint32_t baud() const { return baud_; }

 private:
  int freeSlots_ = 64;
  uint32_t baud_ = 0;
  std::deque<uint8_t> rx_;
  std::vector<uint8_t> tx_;
};
