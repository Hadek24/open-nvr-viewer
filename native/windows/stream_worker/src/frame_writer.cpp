#include "stream_worker/frame_writer.hpp"

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>

#include <iostream>
#include <limits>
#include <new>
#include <stdexcept>

extern "C" {
#include <libavcodec/avcodec.h>
#include <libswscale/swscale.h>
}

namespace stream_worker {

int write_frame(
    AVFrame* frame,
    SwsContext** sws_context,
    std::vector<std::uint8_t>& rgb_buffer,
    bool& first_frame,
    int& stream_width,
    int& stream_height,
    int& decoded_frames)
{
    const int width = frame->width;
    const int height = frame->height;

    constexpr int MAX_WIDTH = 8192;
    constexpr int MAX_HEIGHT = 4320;
    constexpr std::size_t MAX_PIXELS = 8192ULL * 4320ULL;

    if (width <= 0 || height <= 0) {
        std::cerr << "ERROR: Invalid frame dimensions.\n";
        return 13;
    }
    if (width > MAX_WIDTH || height > MAX_HEIGHT) {
        std::cerr << "ERROR: Frame resolution exceeds the supported limit.\n";
        return 13;
    }

    const std::size_t pixel_count =
        static_cast<std::size_t>(width) * static_cast<std::size_t>(height);
    if (pixel_count > MAX_PIXELS) {
        std::cerr << "ERROR: Frame pixel count exceeds the supported limit.\n";
        return 13;
    }

    if (first_frame) {
        stream_width = width;
        stream_height = height;
        std::cerr << "FRAME_SIZE " << width << " " << height << "\n";
        first_frame = false;
    } else if (width != stream_width || height != stream_height) {
        std::cerr << "ERROR: Resolution changes during a session are not supported.\n";
        return 13;
    }

    *sws_context = sws_getCachedContext(
        *sws_context, width, height,
        static_cast<AVPixelFormat>(frame->format),
        width, height, AV_PIX_FMT_RGB24, SWS_BILINEAR,
        nullptr, nullptr, nullptr);
    if (!*sws_context) {
        std::cerr << "ERROR: Could not create the RGB converter.\n";
        return 14;
    }

    try {
        rgb_buffer.resize(pixel_count * 3);
    } catch (const std::bad_alloc&) {
        std::cerr << "ERROR: Not enough memory for the RGB frame buffer.\n";
        return 14;
    } catch (const std::length_error&) {
        std::cerr << "ERROR: RGB frame buffer size is not supported.\n";
        return 14;
    }

    std::uint8_t* destination[4] = {rgb_buffer.data(), nullptr, nullptr, nullptr};
    int destination_linesize[4] = {width * 3, 0, 0, 0};
    const int converted_rows = sws_scale(
        *sws_context, frame->data, frame->linesize,
        0, height, destination, destination_linesize);

    if (converted_rows != height) {
        std::cerr << "ERROR: RGB frame conversion was incomplete.\n";
        return 15;
    }

    HANDLE output_handle = GetStdHandle(STD_OUTPUT_HANDLE);
    if (output_handle == nullptr || output_handle == INVALID_HANDLE_VALUE) {
        std::cerr << "ERROR: Could not access stdout.\n";
        return 16;
    }

    std::size_t total_written = 0;
    while (total_written < rgb_buffer.size()) {
        if (stop_requested.load(std::memory_order_acquire)) {
            return 0;
        }

        const std::size_t remaining = rgb_buffer.size() - total_written;
        const DWORD chunk_size = static_cast<DWORD>(
            remaining > static_cast<std::size_t>(std::numeric_limits<DWORD>::max())
                ? std::numeric_limits<DWORD>::max()
                : remaining);
        DWORD bytes_written = 0;

        const BOOL write_ok = WriteFile(
            output_handle,
            rgb_buffer.data() + total_written,
            chunk_size,
            &bytes_written,
            nullptr);

        if (!write_ok) {
            const DWORD error = GetLastError();
            if (error == ERROR_OPERATION_ABORTED &&
                stop_requested.load(std::memory_order_acquire)) {
                return 0;
            }
            if (error == ERROR_BROKEN_PIPE || error == ERROR_NO_DATA) {
                std::cerr << "ERROR: The stdout consumer closed the pipe.\n";
                return 16;
            }
            std::cerr << "ERROR: Failed to deliver an RGB frame to stdout.\n";
            return 16;
        }

        if (bytes_written == 0) {
            std::cerr << "ERROR: stdout accepted zero bytes while writing a frame.\n";
            return 16;
        }
        total_written += static_cast<std::size_t>(bytes_written);
    }

    ++decoded_frames;
    return 0;
}

int receive_frames(
    AVCodecContext* codec_context,
    AVFrame* frame,
    SwsContext** sws_context,
    std::vector<std::uint8_t>& rgb_buffer,
    bool& first_frame,
    int& stream_width,
    int& stream_height,
    int& decoded_frames,
    int frame_limit,
    bool& limit_reached)
{
    while (true) {
        int result = avcodec_receive_frame(codec_context, frame);
        if (result == AVERROR(EAGAIN) || result == AVERROR_EOF) {
            return 0;
        }
        if (result < 0) {
            std::cerr << "ERROR: Failed to decode a video frame.\n";
            return 12;
        }

        result = write_frame(frame, sws_context, rgb_buffer,
                             first_frame, stream_width, stream_height,
                             decoded_frames);
        av_frame_unref(frame);
        if (result != 0) {
            return result;
        }
        if (frame_limit > 0 && decoded_frames >= frame_limit) {
            limit_reached = true;
            return 0;
        }
        if (stop_requested.load(std::memory_order_acquire)) {
            return 0;
        }
    }
}

int flush_decoder(
    AVCodecContext* codec_context,
    AVFrame* frame,
    SwsContext** sws_context,
    std::vector<std::uint8_t>& rgb_buffer,
    bool& first_frame,
    int& stream_width,
    int& stream_height,
    int& decoded_frames,
    int frame_limit,
    bool& limit_reached)
{
    while (true) {
        if (stop_requested.load(std::memory_order_acquire) || limit_reached) {
            return 0;
        }

        int result = avcodec_send_packet(codec_context, nullptr);
        if (result == AVERROR(EAGAIN)) {
            const int previous_frames = decoded_frames;
            result = receive_frames(codec_context, frame, sws_context,
                                    rgb_buffer, first_frame, stream_width,
                                    stream_height, decoded_frames,
                                    frame_limit, limit_reached);
            if (result != 0) {
                return result;
            }
            if (stop_requested.load(std::memory_order_acquire) || limit_reached) {
                return 0;
            }
            if (decoded_frames == previous_frames) {
                std::cerr << "ERROR: Decoder made no progress while flushing.\n";
                return 19;
            }
            continue;
        }
        if (result < 0 && result != AVERROR_EOF) {
            std::cerr << "ERROR: Could not start decoder flushing.\n";
            return 19;
        }
        break;
    }

    if (stop_requested.load(std::memory_order_acquire) || limit_reached) {
        return 0;
    }

    return receive_frames(codec_context, frame, sws_context, rgb_buffer,
                          first_frame, stream_width, stream_height,
                          decoded_frames, frame_limit, limit_reached);
}

} // namespace stream_worker
