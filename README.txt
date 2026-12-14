VENDETTAEDITOR 3.2.0 — WINDOWS DESKTOP MEDIA WORKSTATION
========================================================

This is the source package for a Windows x64 desktop build. GitHub Actions
builds a portable application folder containing VendettaEditor.exe and its
runtime files. This ZIP is not itself a prebuilt Windows executable. It contains the source project and build workflow.

INTERFACE & CUSTOMER EXPERIENCE
--------------------------------
- Redesigned workspace with a persistent left navigation rail and a compact
  product header. Editing areas are one click away without crowded tab strips.
- Clear section names and short descriptions for everyday tasks.
- Consistent Segoe UI typography, larger readable controls, cleaner spacing and
  a restrained graphite/blue visual system.
- Buttons include subtle stepped hover color transitions and clear focus states.
- Theme changes remain available in Settings; selected preferences are saved.
- The interface is designed to prioritize common tasks instead of exposing
  every advanced option at once.
- Settings now includes a System Health check for runtime dependencies,
  FFmpeg/FFprobe, application-data write access and available disk space.
- Export a privacy-conscious support ZIP containing runtime diagnostics. It
  does not include media, thumbnails, library rows, file names or file contents.

CORE WORKSPACES
---------------

MEDIA LIBRARY & DASHBOARD
- Recursive media scanning with a persistent SQLite index.
- Cached file metadata, search, filters, categories, previews and Explorer reveal.
- Dashboard counts photos, videos, Ready, Compress, Review and Unanalyzed files.
- Smart Analyzer uses media metadata and rules; it is not an AI visual-quality
  guarantee. Review recommendations before processing large batches.

PHOTO STUDIO
- Brightness, contrast, saturation, sharpness and blur.
- Crop presets, rotation, gamma, temperature, vignette and median denoise.
- Tone curve looks: S-Curve, High Contrast, Matte Fade and Lifted Shadows.
- Import and apply .cube 3D LUT files.
- PNG/WebP image layers with opacity and alpha-channel transparency as a mask.
- Clone/retouch tool using source/destination pixel coordinates and a soft brush.
- RAW camera file development for DNG, CR2, CR3, NEF, ARW, RAF, RW2, ORF and PEF
  when rawpy supports the camera format. RAW files are developed to RGB for edits
  and exported as a new image; RAW originals are never modified.
- Export edited JPEG, PNG or WebP copies. Editing remains non-destructive.

VIDEO STUDIO & TIMELINE
- Add clips to V1 (base video), V2 (overlay video), A1 and A2 (audio tracks).
- Reorder and remove timeline clips.
- V1 clips play in sequence. Optional up-to-0.5-second Fade, Wipe Left or Dissolve
  transitions are rendered between V1 clips. Select None for a hard cut.
- V2 is composited over V1. A1/A2 audio sequences are mixed together.
- Global timeline brightness, contrast and saturation controls are applied at render.
- Save and reopen .vproj timeline project files.
- Export a verified MP4 through FFmpeg.
- Separate single-video trim export supports start/end time, rotation, center crop,
  playback speed and keep/mute audio.

TIMELINE LIMITATIONS (PLEASE READ)
- This is a practical multi-track assembly/compositing timeline, not a full
  nonlinear editor like Premiere Pro or DaVinci Resolve.
- Timeline clips currently run sequentially within each track; there is no
  free-position drag/drop editing, keyframe animation, speed ramping, title
  animation, transition editor, waveform display or frame-accurate timeline UI.
- V2 is a simple overlay track. A1/A2 are separate audio tracks; to include audio
  from a video clip in the timeline mix, add that same source file to A1 or A2.
- The V1 crossfade transitions use FFmpeg xfade and reduce the total video sequence duration by the selected transition duration
  (up to 0.5 seconds per transition).

SMART COMPRESSION & SAFETY
- Pillow photo compression and FFmpeg H.264/H.265 video compression.
- Quality/CRF, resolution and minimum-savings settings.
- FFprobe checks output streams and duration before accepting a result.
- By default, compressed files are saved beside their source using _compressed.
- Separate output folders mirror the source subfolder structure.
- Originals are protected by default. Replace-original mode is optional and makes
  a backup before replacement; keep it disabled unless you have tested backups.

MEDIA TOOLS
- Exact duplicate detection and optional perceptual photo matching.
- Smart batch rename with preview and confirmation.
- Contact sheets, metadata CSV, storage summary, folder comparison and restore.
- Persistent queue and job history.

THEMES
- Dark, Light, Red, Yellow, Blue, Green, Aqua, Pink, Purple, Orange and Monochrome.
- Theme choice is saved between launches.

NOT INCLUDED
- Automation Studio and watched-folder automation have been removed.
- No mobile app, online account system or business-management platform.
- No full Photoshop-equivalent RAW workflow, advanced layer masks, healing brush
  with pressure sensitivity, vector tools or full retouching suite.
- No full Premiere/Resolve-equivalent timeline, keyframes, motion graphics,
  multicamera editing or advanced audio mixing console.

BUILD ON GITHUB
----------------
1. Extract the ZIP.
2. Upload the contents of the VendettaEditor folder to a GitHub repository.
3. Keep .github/workflows/build-windows.yml in the repository.
4. Push to main or run the workflow manually from Actions.
5. Download either the VendettaEditor-Portable-Windows-x64 artifact or the
   VendettaEditor-Installer-Windows-x64 artifact from the completed run.
6. Extract the portable ZIP and run VendettaEditor.exe, keeping the whole
   folder together; or run the setup EXE for a per-user installation.
7. Both packages include the README, release notes and third-party notice.

OPTIONAL WINDOWS INSTALLER
--------------------------
The project includes VendettaEditor-Setup.iss for Inno Setup 6. Build the
portable application first, then compile the script from the project root with:

  "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" VendettaEditor-Setup.iss

The installer is per-user (no administrator prompt), creates a Start menu
shortcut and offers an optional desktop shortcut. It does not delete the
VendettaEditor user-data folder during uninstall. The installer script is
provided for packaging; it has not been validated on a clean Windows machine.

The workflow uses Windows 2022 and 64-bit Python 3.11. It downloads FFmpeg and
FFprobe from GitHub Releases with retries, installs requirements, runs syntax
and unit tests, packages the app with PyInstaller, verifies the runtime tools,
creates a portable ZIP, installs Inno Setup and compiles a per-user installer.
It uploads separate portable and installer artifacts. The workflow uses
Node.js 24-compatible GitHub Actions versions. The Windows executable is built
by GitHub Actions; it is not compiled or natively tested on non-Windows systems.

REQUIREMENTS
------------
Python 3.11 x64 for source development; Pillow, OpenCV, rawpy; FFmpeg and FFprobe.
The GitHub workflow downloads FFmpeg/FFprobe automatically.

SUPPORT & DIAGNOSTICS
--------------------
Open Settings → System health & support → Run system check to inspect the
local runtime. Use Export support report to create a ZIP for troubleshooting.
Review the report before sharing it. It contains application/runtime details,
not your media library contents or media files.

RELEASE STATUS
--------------
Version 3.2.0 adds diagnostic and packaging preparation. It is not a statement
that the product has passed commercial release QA. See RELEASE_CHECKLIST.txt
for the remaining Windows, media, legal and operational checks. Exact third-
party license texts and FFmpeg redistribution obligations must be reviewed
before public distribution.

SAFETY ADVICE
-------------
Test exports on copies first. Keep replace-original disabled until you have
confirmed the output quality and backup restore process. A compression estimate
is only a recommendation: visually inspect samples before processing important
media libraries.
