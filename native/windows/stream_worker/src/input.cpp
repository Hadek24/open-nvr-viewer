#include "stream_worker/input.hpp"

#include <iostream>

namespace stream_worker {

bool read_limited_line(std::string& output, std::size_t max_length)
{
    output.clear();

    char character;
    bool too_long = false;

    while (std::cin.get(character)) {
        if (character == '\n') {
            break;
        }

        if (output.size() < max_length) {
            output.push_back(character);
        } else {
            too_long = true;
        }
    }

    if (too_long) {
        return false;
    }

    if (std::cin.fail() && !std::cin.eof()) {
        return false;
    }

    if (output.empty() && std::cin.eof()) {
        return false;
    }

    if (!output.empty() && output.back() == '\r') {
        output.pop_back();
    }

    return true;
}

} // namespace stream_worker
