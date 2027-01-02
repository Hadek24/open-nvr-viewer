cmake_minimum_required(VERSION 3.16)
project(onv_stream_worker LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

find_package(PkgConfig REQUIRED)
pkg_check_modules(FFMPEG REQUIRED IMPORTED_TARGET
    libavformat
    libavcodec
    libavutil
    libswscale
)

add_executable(stream_worker
    src/main.cpp
    src/input.cpp
    src/frame_writer.cpp
    src/rtsp_worker.cpp
)

target_include_directories(stream_worker PRIVATE include)
target_link_libraries(stream_worker PRIVATE PkgConfig::FFMPEG)
target_compile_definitions(stream_worker PRIVATE WIN32_LEAN_AND_MEAN NOMINMAX)
target_compile_options(stream_worker PRIVATE -Wall -Wextra -Wpedantic)
