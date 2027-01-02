#pragma once

#include <string>

namespace stream_worker {

// Runs one RTSP session. Credentials must be supplied through the URL on stdin,
// never as a process command-line argument.
int run_rtsp_worker(const std::string& rtsp_url, int frame_limit);

} // namespace stream_worker
