# ClipForge Studio Pro 1.0 — Windows distribution source

**This archive is NOT a precompiled Windows EXE.** It includes the editor source, branded PNG/ICO, and Windows scripts to create a portable EXE folder or an NSIS installer. The scripts must run on Windows, with Python 3.11+, FFmpeg/ffprobe, and (for the installer) NSIS installed on the BUILD machine. Target machines do not need Python or a separate FFmpeg installation when the portable build succeeds.

## Build and install on multiple Windows PCs

1. Extract this archive on a Windows 10/11 64-bit build PC.
2. Install Python 3.11+, FFmpeg + ffprobe (in PATH), and NSIS for the installer.
3. Run `BUILD_INSTALLER_WINDOWS.bat` (or `BUILD_PORTABLE_WINDOWS.bat` to create a portable EXE folder).
4. Copy the resulting `ClipForgeStudioPro_Setup_1.0.exe` to target PCs and run it, or copy the **entire** `dist/ClipForgeStudioPro` folder for the portable version.
5. If Windows SmartScreen warns about an unknown publisher, the installer is unsigned. Do not bypass organizational security policy; production distribution should use code signing.

## Editing features

- Four draggable tracks, split, trim via properties, text, volume, fades, undo, project save/open.
- Source preview immediately; whole timeline preview uses a temporary FFmpeg render (NOT real-time compositing).
- 720p/1080p/4K, 16:9/9:16/1:1, FPS/quality controls.
- Color grading presets, simple zoom/pan motion presets, SRT export.
- CPU H.264 encoder or optional NVIDIA NVENC / Intel QSV / AMD AMF hardware encoders (only if available and supported by FFmpeg; no automatic fallback).
- Local optional `faster-whisper` subtitles (install AI requirements on build PC and adjust packaging if you want this inside the EXE); online OpenAI-compatible chat endpoint with user's API key.

## Important limitations

This is an experimental editor, **not feature-parity with CapCut**. No genuine realtime GPU compositor, arbitrary keyframe curves, 3D transitions, AI background removal, or full local AI models bundled. Crossfades are simple per-clip fade overlays. Source files must remain at their original paths for saved projects. AI subtitles may require an additional model download and are not guaranteed to work in the default EXE. Windows runtime, GPU drivers, NSIS installation, and codec compatibility have **not** been tested in this environment. Test with short projects before deployment.

## Source launch

Run `START_WINDOWS.bat` on a Windows PC with Python and FFmpeg installed. The included `BUILD_EXE_WINDOWS.bat` is a legacy single-file build and does **not** bundle FFmpeg; use the new portable/installer scripts for deployment.

## New in this source revision (1.0.1 experimental)

- Per-clip Fade / Slide left / Slide right transition selector in the properties panel. Transitions are implemented as alpha and overlay motion in the FFmpeg export graph; they are **not** yet interactive realtime transitions. The Slide modes are experimental and should be tested with sample clips before use.
- The timeline playhead follows playback when viewing a rendered timeline preview.
- Undo now records clip drag positions before dragging.
- Added `.github/workflows/windows-installer.yml` to request a Windows GitHub Actions build without installing the build toolchain locally. To use it, upload this folder to a GitHub repository, enable Actions, choose **Build Windows Installer**, click **Run workflow**, and download the resulting artifact after a successful run. A Windows runner and third-party package downloads are required; success is not guaranteed until the workflow runs.

**No Windows executable has been generated or tested in this environment.** The default packaged EXE does not include optional AI model weights. The icon and installer are unsigned.
