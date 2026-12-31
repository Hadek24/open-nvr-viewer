#include "stream_worker/input.hpp"
#include "stream_worker/rtsp_worker.hpp"

#include <charconv>
#include <csignal>
#include <fcntl.h>
#include <iostream>
#include <string>
#include <system_error>
#include <unistd.h>

volatile std::sig_atomic_t stop_requested = 0;

namespace {

void handle_stop_signal(int)
{
    stop_requested = 1;
}

bool configure_nonblocking_stdout()
{
    const int flags = fcntl(STDOUT_FILENO, F_GETFL, 0);
    return flags >= 0 &&
           fcntl(STDOUT_FILENO, F_SETFL, flags | O_NONBLOCK) >= 0;
}

} // namespace

int main()
{
    std::signal(SIGTERM, handle_stop_signal);
    std::signal(SIGINT, handle_stop_signal);
    std::signal(SIGPIPE, SIG_IGN);

    if (!configure_nonblocking_stdout()) {
        std::cerr << "ERROR: Could not configure stdout as non-blocking.\n";
        return 17;
    }

    std::string rtsp_url;
    std::string frame_limit_text;

    if (!stream_worker::read_limited_line(rtsp_url, 4096) || rtsp_url.empty()) {
        std::cerr << "ERROR: RTSP URL is missing or exceeds the allowed length.\n";
        return 1;
    }

    if (!stream_worker::read_limited_line(frame_limit_text, 16) ||
        frame_limit_text.empty()) {
        std::cerr << "ERROR: Frame limit is missing, empty, or too long.\n";
        return 1;
    }

    int frame_limit = 0;
    const char* begin = frame_limit_text.data();
    const char* end = begin + frame_limit_text.size();
    const auto parse_result = std::from_chars(begin, end, frame_limit);

    if (parse_result.ec != std::errc{} || parse_result.ptr != end) {
        std::cerr << "ERROR: Invalid frame limit. Expected a decimal integer.\n";
        return 1;
    }
    if (frame_limit < 0 || frame_limit > 300) {
        std::cerr << "ERROR: Frame limit must be between 0 and 300.\n";
        return 1;
    }

    return stream_worker::run_rtsp_worker(rtsp_url, frame_limit);
}
