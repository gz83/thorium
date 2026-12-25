# Thorium SSE4.2

This directory contains Thorium SSE4.2 GN configurations:

- [`args_SSE4.2.gn`](args_SSE4.2.gn): Linux x64;
- [`win32_SSE4.2_args.gn`](win32_SSE4.2_args.gn): Windows x86;
- [`win64_SSE4.2_args.gn`](win64_SSE4.2_args.gn): Windows x64.

The files select `thorium_x86_profile = "sse4_2"`, which requires SSE3, SSSE3,
SSE4.1, and SSE4.2. It does not implicitly require POPCNT, AVX, or AES. These
supplied configurations also disable optional WebRTC AVX2 code.

SSE4.2 is selected through GN: `setup.py` does not install or select an args
file. Set `thorium_x86_profile = "sse4_2"` in the build configuration. The build
then generates the version-page text, Windows `thor_ver` marker and installer
names from that profile; separate metadata templates are not needed.

Use [`check_simd.py`](../../check_simd.py) and consult the
[release profile guide](../../docs/ABOUT_RELEASES.md) before running the
result.
