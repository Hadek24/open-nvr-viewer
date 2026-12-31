#pragma once

#include <cstddef>
#include <string>

namespace stream_worker {

// Reads one line from standard input, rejecting lines longer than max_length.
bool read_limited_line(std::string& output, std::size_t max_length);

} // namespace stream_worker
