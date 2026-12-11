#ifndef SIMCIRCLE_TEST_ICM_PREFERENCES_H
#define SIMCIRCLE_TEST_ICM_PREFERENCES_H

#include <map>
#include <string>
#include <vector>
#include <string.h>

class Preferences {
 public:
  bool begin(const char *name, bool = false) { namespace_ = name; return true; }
  void end() {}
  size_t getBytesLength(const char *key) { return blobs()[path(key)].size(); }
  size_t getBytes(const char *key, void *destination, size_t size) {
    const auto &bytes = blobs()[path(key)];
    if (bytes.size() != size) return 0;
    memcpy(destination, bytes.data(), size); return size;
  }
  size_t putBytes(const char *key, const void *source, size_t size) {
    const uint8_t *bytes = static_cast<const uint8_t *>(source);
    blobs()[path(key)] = std::vector<uint8_t>(bytes, bytes + size); return size;
  }
  bool isKey(const char *key) { return blobs().count(path(key)) != 0; }
  bool remove(const char *key) { return blobs().erase(path(key)) == 1; }
  static void clearAll() { blobs().clear(); }
 private:
  std::string namespace_;
  std::string path(const char *key) { return namespace_ + "/" + key; }
  static std::map<std::string, std::vector<uint8_t>> &blobs() {
    static std::map<std::string, std::vector<uint8_t>> storage;
    return storage;
  }
};

#endif
