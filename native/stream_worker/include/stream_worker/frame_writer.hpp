#pragma once

#include <csignal>
#include <cstdint>
#include <vector>

extern volatile std::sig_atomic_t stop_requested;

struct AVFrame;
struct AVCodecContext;
struct SwsContext;

namespace stream_worker {

int write_frame(
    AVFrame* frame,
    SwsContext** sws_context,
    std::vector<std::uint8_t>& rgb_buffer,
    bool& first_frame,
    int& stream_width,
    int& stream_height,
    int& decoded_frames
);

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
    bool& limit_reached
);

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
    bool& limit_reached
);

} // namespace stream_worker
