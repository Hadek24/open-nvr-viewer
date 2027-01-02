#include "stream_worker/rtsp_worker.hpp"
#include "stream_worker/frame_writer.hpp"

#include <iostream>
#include <vector>

extern "C" {
#include <libavformat/avformat.h>
#include <libavcodec/avcodec.h>
#include <libavutil/avutil.h>
#include <libavutil/error.h>
#include <libswscale/swscale.h>
}

namespace {

int interrupt_callback(void*)
{
    return stop_requested.load(std::memory_order_acquire) ? 1 : 0;
}

} // namespace

namespace stream_worker {

int run_rtsp_worker(const std::string& rtsp_url, int frame_limit)
{
    av_log_set_level(AV_LOG_QUIET);

    const int network_init_result = avformat_network_init();
    if (network_init_result < 0) {
        char error_buffer[AV_ERROR_MAX_STRING_SIZE] = {};
        av_strerror(network_init_result, error_buffer, sizeof(error_buffer));
        std::cerr << "ERROR: Could not initialize FFmpeg networking.\n";
        std::cerr << "FFmpeg detail: " << error_buffer << "\n";
        return 18;
    }

    AVFormatContext* format_context = avformat_alloc_context();
    AVCodecContext* codec_context = nullptr;
    AVPacket* packet = nullptr;
    AVFrame* frame = nullptr;
    SwsContext* sws_context = nullptr;
    AVDictionary* options = nullptr;

    int exit_code = 0;
    int video_stream_index = -1;
    int decoded_frames = 0;
    int result = 0;
    int stream_width = 0;
    int stream_height = 0;
    bool first_frame = true;
    bool limit_reached = false;
    bool stream_ended = false;
    std::vector<std::uint8_t> rgb_buffer;

    if (!format_context) {
        std::cerr << "ERROR: Could not allocate the RTSP format context.\n";
        exit_code = 2;
        goto cleanup;
    }

    format_context->interrupt_callback.callback = interrupt_callback;
    format_context->interrupt_callback.opaque = nullptr;

    av_dict_set(&options, "rtsp_transport", "tcp", 0);
    av_dict_set(&options, "timeout", "10000000", 0);

    std::cerr << "Opening RTSP connection...\n";
    result = avformat_open_input(&format_context, rtsp_url.c_str(), nullptr, &options);
    av_dict_free(&options);

    if (result < 0) {
        if (!stop_requested.load(std::memory_order_acquire)) {
            char error_buffer[AV_ERROR_MAX_STRING_SIZE] = {};
            av_strerror(result, error_buffer, sizeof(error_buffer));
            std::cerr << "ERROR: Could not open the RTSP stream.\n";
            std::cerr << "FFmpeg error code: " << result << "\n";
            std::cerr << "FFmpeg detail: " << error_buffer << "\n";
            exit_code = 2;
        }
        goto cleanup;
    }

    result = avformat_find_stream_info(format_context, nullptr);
    if (result < 0) {
        if (!stop_requested.load(std::memory_order_acquire)) {
            std::cerr << "ERROR: Could not inspect the RTSP stream.\n";
            exit_code = 3;
        }
        goto cleanup;
    }

    for (unsigned int i = 0; i < format_context->nb_streams; ++i) {
        if (format_context->streams[i]->codecpar->codec_type == AVMEDIA_TYPE_VIDEO) {
            video_stream_index = static_cast<int>(i);
            break;
        }
    }

    if (video_stream_index < 0) {
        std::cerr << "ERROR: No video stream was found.\n";
        exit_code = 4;
        goto cleanup;
    }

    {
        AVCodecParameters* parameters =
            format_context->streams[video_stream_index]->codecpar;
        const AVCodec* decoder = avcodec_find_decoder(parameters->codec_id);
        if (!decoder) {
            std::cerr << "ERROR: No decoder was found for the video stream.\n";
            exit_code = 5;
            goto cleanup;
        }

        codec_context = avcodec_alloc_context3(decoder);
        if (!codec_context) {
            std::cerr << "ERROR: Could not allocate the decoder context.\n";
            exit_code = 6;
            goto cleanup;
        }

        result = avcodec_parameters_to_context(codec_context, parameters);
        if (result < 0) {
            std::cerr << "ERROR: Could not copy the decoder parameters.\n";
            exit_code = 7;
            goto cleanup;
        }

        result = avcodec_open2(codec_context, decoder, nullptr);
        if (result < 0) {
            std::cerr << "ERROR: Could not initialize the video decoder.\n";
            exit_code = 8;
            goto cleanup;
        }
    }

    packet = av_packet_alloc();
    frame = av_frame_alloc();
    if (!packet || !frame) {
        std::cerr << "ERROR: Could not allocate packet and frame buffers.\n";
        exit_code = 9;
        goto cleanup;
    }

    std::cerr << "Decoder initialized. Waiting for frames...\n";

    while (!stop_requested.load(std::memory_order_acquire) && !limit_reached) {
        result = av_read_frame(format_context, packet);
        if (result < 0) {
            if (stop_requested.load(std::memory_order_acquire)) {
                break;
            }
            if (result == AVERROR_EOF) {
                stream_ended = true;
                break;
            }
            std::cerr << "ERROR: Could not read more packets from the stream.\n";
            exit_code = 10;
            break;
        }

        if (packet->stream_index == video_stream_index) {
            while (true) {
                result = avcodec_send_packet(codec_context, packet);
                if (result == AVERROR(EAGAIN)) {
                    const int previous_frames = decoded_frames;
                    result = receive_frames(codec_context, frame, &sws_context,
                                            rgb_buffer, first_frame, stream_width,
                                            stream_height, decoded_frames,
                                            frame_limit, limit_reached);
                    if (result != 0) {
                        exit_code = result;
                        break;
                    }
                    if (limit_reached || stop_requested.load(std::memory_order_acquire)) {
                        break;
                    }
                    if (decoded_frames == previous_frames) {
                        std::cerr << "ERROR: Decoder made no progress after EAGAIN.\n";
                        exit_code = 11;
                        break;
                    }
                    continue;
                }
                if (result < 0) {
                    std::cerr << "ERROR: Failed to submit a packet to the decoder.\n";
                    exit_code = 11;
                }
                break;
            }

            if (exit_code == 0 && !limit_reached && !stop_requested.load(std::memory_order_acquire)) {
                result = receive_frames(codec_context, frame, &sws_context,
                                        rgb_buffer, first_frame, stream_width,
                                        stream_height, decoded_frames,
                                        frame_limit, limit_reached);
                if (result != 0) {
                    exit_code = result;
                }
            }
        }

        av_packet_unref(packet);
        if (exit_code != 0) {
            break;
        }
    }

    if (stream_ended && !stop_requested.load(std::memory_order_acquire) && !limit_reached && exit_code == 0) {
        result = flush_decoder(codec_context, frame, &sws_context, rgb_buffer,
                               first_frame, stream_width, stream_height,
                               decoded_frames, frame_limit, limit_reached);
        if (result != 0) {
            exit_code = result;
        }
    }

    std::cerr << "DECODED_FRAMES " << decoded_frames << "\n";
    if (stop_requested.load(std::memory_order_acquire)) {
        std::cerr << "STOP_REQUESTED\n";
    }

cleanup:
    av_dict_free(&options);
    if (packet) av_packet_free(&packet);
    if (frame) av_frame_free(&frame);
    if (sws_context) sws_freeContext(sws_context);
    if (codec_context) avcodec_free_context(&codec_context);
    if (format_context) avformat_close_input(&format_context);

    avformat_network_deinit();
    return exit_code;
}

} // namespace stream_worker
