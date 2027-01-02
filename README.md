# Open NVR Viewer

Open NVR Viewer is a lightweight desktop application for viewing RTSP camera streams from Network Video Recorders (NVRs). It provides a graphical interface for managing NVR profiles, selecting camera channels, and displaying multiple streams in a configurable grid.

![Open NVR Viewer - Main View](docs/images/onv-main-view.jpeg)

## What does it solve?

The project began as a personal laboratory initiative to replace a complex video surveillance client with a simpler application, focusing on the features actually needed for daily monitoring. Additionally, the original application lacked a version compatible with Linux.

## Features

### Camera monitoring

* Display RTSP camera streams in a configurable grid.
* Support for grid layouts from 1×1 to 4×4.
* Select and assign camera channels to individual grid positions.
* Double-click a camera to maximize or restore its view.
* Use substreams for grid viewing and mainstreams when maximizing a camera, where supported by the configured NVR.
* Automatically reconnect to camera streams when a connection is interrupted.
* Preserve the selected grid layout and camera assignments between sessions.
* Monitor application resource usage through the status bar.
* Support for drag and drop of camera streams on the grid layouts.

### NVR profiles and configuration

* Create, edit, activate, and delete NVR profiles.
* Configure the NVR address, port, username, password, and channel count.
* Assign an RTSP URL template to each NVR profile.
* Manage custom RTSP templates from Configuration > RTSP; built-in generic examples are not guaranteed to work with every NVR.
* Confirm passwords when creating or changing profile credentials.
* Create and delete the configuration file from the application.
* Check whether a configuration file exists and open its containing directory.
* Start the application without an existing configuration file.

### User management

* Create and manage local application users.
* Support role-based access with Superadmin, Administrator, and Viewer roles.
* Assign an NVR profile to each Administrator and Viewer account.
* Allow users to switch between their assigned NVR profiles while preserving their individual profile selections and application state.
* Protect user passwords using Argon2 password hashing.
* Support persistent sessions through the operating system's credential storage.
* Allow users to log in and switch between local accounts.

### Configuration backup and restoration

* Export the configuration and saved profile credentials to an encrypted backup file.
* Protect backups with a user-defined master password.
* Verify backup integrity and validate its contents before restoration.
* Restore saved profiles and credentials from a valid backup.
* Automatically restart the application after a successful restoration so the restored configuration is loaded.

### Connectivity tests

The profile test currently checks:

* Ping: basic host reachability.
* TCP port: whether a TCP connection can be established to the configured address and port.

## Requirements

* Linux or Windows 10 or later.
* Python 3.10 or later.
* Python packages: PyQt6, psutil, keyring, cryptography, and argon2-cffi (see `requirements.txt`).
* A compatible NVR/camera system providing RTSP streams.

### Building native stream workers from source

The following development tools and libraries are required when building the native workers manually:

* FFmpeg 5.0 or newer development libraries: libavformat, libavcodec, libavutil, and libswscale.
* A C++17-compatible compiler.
* CMake 3.16 or newer.
* pkg-config.

### Credential storage

A working credential store supported by Python's keyring library is required:

* **Windows:** Windows Credential Manager.
* **Linux:** A Secret Service provider such as GNOME Keyring or KWallet, available in the user session.

## Installation

### Linux installation

### Option 1: Download a release

Download the release package from the GitHub Releases page.

Extract the ZIP archive and launch the packaged application using the instructions provided with the release.

The published Linux package is built with PyInstaller. Package behavior should be verified against the specific release before use.

### Option 2: Run from source

Clone the repository:
```bash
git clone https://github.com/Hadek24/open-nvr-viewer.git
cd open-nvr-viewer
```

Install the required system packages:
```bash
sudo apt update
sudo apt install ffmpeg libavformat-dev libavcodec-dev libavutil-dev libswscale-dev cmake g++ pkg-config libxcb-cursor0 python3-pyqt6 python3-psutil python3-pyqt6.qtsvg python3-keyring python3-cryptography
```

Build the native Linux stream worker:
```bash
cd native/linux/stream_worker
cmake -S . -B build
cmake --build build
cd ../../..
```

The application expects the worker executable at:

`native/linux/stream_worker/build/stream_worker`

The worker must be built before launching the application from source. See `native/linux/stream_worker/README.md` for build details and validation procedures.

Alternatively, install the Python dependencies using pip:
```bash
pip install -r requirements.txt
```

Launch the application:
```bash
python3 main.py
```
Depending on your Linux distribution, you may need to install additional system libraries required by PyQt6.

### Windows installation

The Windows native stream worker can be built using MSYS2 with the UCRT64 environment.

#### 1. Install prerequisites

Install Python 3.10 or later and Git for Windows.

Download and install MSYS2 from its official website:

https://www.msys2.org/

After installation, open the **MSYS2 UCRT64** terminal and update the package database and installed packages:

```bash
pacman -Syu
```

If the terminal asks you to close and reopen it, do so and run the update command again if necessary.

#### 2. Install build dependencies

From the MSYS2 UCRT64 terminal, install the required development tools and FFmpeg libraries:

```bash
pacman -S --needed \
    mingw-w64-ucrt-x86_64-toolchain \
    mingw-w64-ucrt-x86_64-cmake \
    mingw-w64-ucrt-x86_64-ninja \
    mingw-w64-ucrt-x86_64-pkgconf \
    mingw-w64-ucrt-x86_64-ffmpeg
```

#### 3. Build the Windows stream worker

Clone the repository if you have not already done so, then navigate to the Windows worker directory using the MSYS2 UCRT64 terminal.

For example:

```bash
cd /c/path/to/open-nvr-viewer/native/windows/stream_worker
```

Configure the project with CMake:

```bash
cmake -S . -B build -G Ninja
```

Compile the worker:

```bash
cmake --build build
```

The resulting executable will be located at:

```text
native/windows/stream_worker/build/stream_worker.exe
```

#### 4. Install Python dependencies and run the application

Open PowerShell and navigate to the repository root directory.

Install the Python dependencies:

```powershell
python -m pip install -r requirements.txt
```

Before launching the application, make sure the MSYS2 UCRT64 runtime libraries are available in the process PATH. If necessary, add them for the current PowerShell session:

```powershell
$env:Path = "C:\msys64\ucrt64\bin;$env:Path"
```

This does not modify the system-wide PATH.

Launch the application:

```powershell
python main.py
```

## First-time setup

1. Launch Open NVR Viewer.
2. Open the Configuration tab.
3. If no configuration file exists, use the configuration controls to create one.
4. Open Configuration > RTSP and review the available URL templates, creating a custom template if needed.
5. Create an NVR profile, enter its connection details, and select an RTSP template.
6. Confirm the password and save the profile.
7. Activate the profile you want to use.
8. Run the available connectivity tests.
9. Return to the main view and select a grid layout.

The application can start without an existing configuration file. However, an NVR profile must be configured before the application can connect to an NVR.

## Configuration and credential storage
The main configuration file is named config.json. It contains separate top-level sections for NVR profiles and RTSP templates. Profiles store a template ID, while the template catalog stores each URL format.

RTSP URL templates can use these variables: `{username}`, `{password}`, `{ip}`, `{port}`, `{channel}`, `{stream}`, `{stream_index}`, `{stream_padded}`, and `{channel_code}`. The application substitutes these values when opening each camera stream.

* `{username}`, `{password}`, `{ip}`, and `{port}`: values from the selected NVR profile.
* `{channel}`: the selected channel number.
* `{stream}`: `1` for the main stream and `2` for the substream.
* `{stream_index}`: `0` for the main stream and `1` for the substream, for formats that use zero-based stream indexes.
* `{stream_padded}`: `01` for the main stream and `02` for the substream.
* `{channel_code}`: the channel number followed by `0` and the stream number, matching the URL format currently used by ONV.

User-defined templates are included in encrypted configuration backups. 

NVR passwords are stored using the operating system's credential storage through Python's keyring library rather than being saved as plaintext passwords in the JSON configuration file.

The application provides controls for creating, opening, and deleting its configuration file. Users do not need to create or edit the JSON file manually during normal operation.

Security note: protect access to your operating system account and credential store. Do not commit local configuration files or credentials to a public repository.

## Encrypted configuration backups

Open NVR Viewer supports exporting, verifying, and restoring encrypted configuration backups.

* Export: Save the configuration and associated profile credentials to an encrypted .nvrbackup file.
* Verify: Check the backup's integrity and validate its contents without changing the current configuration.
* Import: Restore the configuration and profile credentials from a valid backup.

Backups are protected with a user-defined master password. The application uses Scrypt for password-based key derivation and AES-256-GCM for authenticated encryption.

Restoring a backup replaces the current configuration and updates the saved profile credentials. After a successful restoration, the application restarts to load the restored configuration.

Keep the backup file and its master password secure. A backup cannot be restored without the correct master password.

## RTSP

The application is designed for NVRs that expose streams through the /Streaming/Channels/ RTSP path convention.

```text
rtsp://<username>:<password>@<nvr-address>:<port>/Streaming/Channels/<channel><stream>
```

For example, on devices using this convention:

* Channel 1, substream: /Streaming/Channels/102
* Channel 1, mainstream: /Streaming/Channels/101

The exact stream mapping depends on the NVR manufacturer and configuration.

Make sure RTSP access is enabled on the NVR and that the configured account has permission to view the required channels.

### RTSP transport security

Open NVR Viewer uses native platform-specific stream workers to handle RTSP connections.

The Linux and Windows workers receive RTSP URLs through standard input rather than command-line arguments, preventing credentials from appearing in the worker process command line.

The workers decode video frames in a separate process and send the resulting frame data to the Python application through standard output. Diagnostic messages are sent through standard error.

However, standard RTSP connections (rtsp://) do not encrypt credentials or video traffic in transit. Use a trusted network, network segmentation, or a VPN when streams cross untrusted networks.

Credentials remain in process memory while the stream is active and may be accessible to privileged users or debugging tools.

## Project Status

Open NVR Viewer is an actively developed personal project. The application is intended to provide a straightforward way to monitor NVR camera streams and manage connection profiles through a desktop interface.

## Platform support

Open NVR Viewer is developed primarily on Linux and includes native stream workers for Linux and Windows.

* **Linux:** The application and native stream worker have been tested in the development environment.
* **Windows:** Initial application integration and native stream worker functionality have been tested on Windows 10. Further compatibility and stability testing is ongoing.

The native stream workers are platform-specific and are built separately for each operating system.

## Known limitations

* Compatibility with direct IP cameras that do not use this path has not been fully tested.
* Connectivity tests currently cover ping and TCP port reachability only.
* Successful ping or TCP connectivity does not guarantee that RTSP authentication or video playback will work.
* The Playback tab is present but not implemented yet.

## License

Distributed under the MIT license.

Note: The use of the software is the operator's responsibility. The author assumes no liability for misuse or failures in production environments.
