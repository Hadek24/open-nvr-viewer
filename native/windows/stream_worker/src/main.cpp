#include "stream_worker/input.hpp"
#include "stream_worker/rtsp_worker.hpp"
#include "stream_worker/frame_writer.hpp"

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>

#include <charconv>
#include <iostream>
#include <string>
#include <system_error>

std::atomic<bool> stop_requested{false};

namespace {

struct StopControlContext {
    HANDLE stop_event;
    HANDLE worker_done_event;
    HANDLE worker_thread;
};

DWORD WINAPI stop_control_thread(void* parameter)
{
    auto* context = static_cast<StopControlContext*>(parameter);
    HANDLE events[] = {context->stop_event, context->worker_done_event};

    const DWORD wait_result = WaitForMultipleObjects(2, events, FALSE, INFINITE);
    if (wait_result != WAIT_OBJECT_0) {
        return 0;
    }

    stop_requested.store(true, std::memory_order_release);

    // Retry cancellation until the worker thread reports that it has finished.
    // This also covers the race where cancellation is requested just before
    // the worker enters its blocking WriteFile call.
    while (WaitForSingleObject(context->worker_done_event, 10) == WAIT_TIMEOUT) {
        CancelSynchronousIo(context->worker_thread);
    }

    return 0;
}

bool parse_frame_limit(const std::string& text, int& frame_limit)
{
    if (text.empty()) {
        return false;
    }

    const char* begin = text.data();
    const char* end = begin + text.size();
    const auto result = std::from_chars(begin, end, frame_limit);
    return result.ec == std::errc{} && result.ptr == end &&
           frame_limit >= 0 && frame_limit <= 300;
}

} // namespace

int main(int argc, char* argv[])
{
    if (argc != 2 || argv[1][0] == '\0') {
        std::cerr << "ERROR: A Windows stop-event name is required.\n";
        return 1;
    }

    HANDLE stop_event = OpenEventA(SYNCHRONIZE, FALSE, argv[1]);
    if (!stop_event) {
        std::cerr << "ERROR: Could not open the Windows stop event.\n";
        return 1;
    }

    std::string rtsp_url;
    std::string frame_limit_text;

    if (!stream_worker::read_limited_line(rtsp_url, 4096) || rtsp_url.empty()) {
        std::cerr << "ERROR: RTSP URL is missing or exceeds the allowed length.\n";
        CloseHandle(stop_event);
        return 1;
    }

    if (!stream_worker::read_limited_line(frame_limit_text, 16) ||
        frame_limit_text.empty()) {
        std::cerr << "ERROR: Frame limit is missing, empty, or too long.\n";
        CloseHandle(stop_event);
        return 1;
    }

    int frame_limit = 0;
    if (!parse_frame_limit(frame_limit_text, frame_limit)) {
        std::cerr << "ERROR: Invalid frame limit. Expected an integer between 0 and 300.\n";
        CloseHandle(stop_event);
        return 1;
    }

    HANDLE worker_done_event = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    if (!worker_done_event) {
        std::cerr << "ERROR: Could not create the worker completion event.\n";
        CloseHandle(stop_event);
        return 17;
    }

    HANDLE worker_thread = nullptr;
    if (!DuplicateHandle(GetCurrentProcess(), GetCurrentThread(),
                         GetCurrentProcess(), &worker_thread,
                         THREAD_TERMINATE | SYNCHRONIZE, FALSE, 0)) {
        std::cerr << "ERROR: Could not obtain a handle for the worker thread.\n";
        CloseHandle(worker_done_event);
        CloseHandle(stop_event);
        return 17;
    }

    StopControlContext control_context{
        stop_event, worker_done_event, worker_thread
    };
    HANDLE control_thread = CreateThread(
        nullptr, 0, stop_control_thread, &control_context, 0, nullptr);
    if (!control_thread) {
        std::cerr << "ERROR: Could not start the stop-control thread.\n";
        CloseHandle(worker_thread);
        CloseHandle(worker_done_event);
        CloseHandle(stop_event);
        return 17;
    }

    const int exit_code = stream_worker::run_rtsp_worker(rtsp_url, frame_limit);

    SetEvent(worker_done_event);
    WaitForSingleObject(control_thread, INFINITE);

    CloseHandle(control_thread);
    CloseHandle(worker_thread);
    CloseHandle(worker_done_event);
    CloseHandle(stop_event);

    return exit_code;
}
