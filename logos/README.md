# Thorium logos

<img src="https://github.com/Alex313031/thorium/blob/main/logos/STAGING/thorium_bubbles.svg" alt="Thorium bubbles">

This directory contains Thorium brand artwork, platform exports, documentation
images, historical designs, and terminal ASCII art. Files under `logos/` are
design sources and reusable exports; Chromium build inputs are maintained in
the appropriate overlay paths under `src/` and synchronized by Thorium setup
or generation tools.

## Directory layout

- [`NEW`](NEW/) contains the current primary brand artwork and platform export
  resources. Not every file in this directory is copied directly into a build.
- [`NEW/android`](NEW/android/) contains editable Android artwork projects and
  historical UI exports. Current application and first-run images are under
  `src/`.
- [`NEW/chromeos`](NEW/chromeos/) contains file-manager artwork and exports.
- [`NEW/linux`](NEW/linux/) contains Linux XPM application icons.
- [`NEW/mac`](NEW/mac/) contains macOS exports and document artwork. The
  [macOS application icon generator](NEW/mac/gen/README.md) owns the current
  layered `AppIcon.icon`, `Assets.car`, and compatibility `app.icns` workflow.
- [`NEW/win`](NEW/win/) contains Windows artwork projects and additional
  exports. Current application, installer, and document icons are under `src/`.
- [`NEW/webstore`](NEW/webstore/) contains current and historical Web Store
  artwork, including the ChromeOS editing project under `cros/`.
- [`NEW/webui`](NEW/webui/) contains reusable and historical WebUI artwork.
  Current browser images are under `src/`.
- [`NEW/thorium_shell`](NEW/thorium_shell/) and
  [`NEW/thorium_debug_shell`](NEW/thorium_debug_shell/) contain product-specific
  shell artwork.
- [`STAGING`](STAGING/) is a mixed collection of documentation, presentation,
  experimental, and staging assets. Several repository documents reference
  files there, so the directory is not disposable scratch space.
  The historical [Windows flag animation](STAGING/winflag_animated_old.webp)
  uses WebP.
- [`OLD`](OLD/) preserves historical Thorium and Technetium designs that are no
  longer current build sources.
- [`PRE_DPI_FIX_BACKUP`](PRE_DPI_FIX_BACKUP/) preserves exports from before the
  DPI asset correction and is not a current build source.
- The root `*_ascii_art.txt` files provide terminal artwork used by repository
  scripts.

The project briefly used the name
[Technetium](https://github.com/Alex313031/Technetium); surviving experiments
are retained only as historical assets under `OLD/`.

Preserve editable projects, distinct designs, color variants, and historical
artwork even when they have no current build or documentation references.
Consolidate byte-identical copies only after checking their consumers.

## Build integration

Updating a design under `logos/NEW` does not by itself update Chromium. Current
build artwork and the shared copies of documentation images are maintained at:

- [Application and platform icons](../src/chrome/app/theme/chromium/), plus
  [100%](../src/chrome/app/theme/default_100_percent/chromium/) and
  [200%](../src/chrome/app/theme/default_200_percent/chromium/) artwork.
- [Android application and incognito artwork](../src/chrome/android/java/) and
  [Android first-run artwork](../src/components/browser_ui/styles/android/java/res_chromium/).
- [WebUI images](../src/ui/webui/resources/images/) and
  [searchbox icons](../src/ui/webui/resources/cr_components/searchbox/icons/).
- [Scaled error-page and crash artwork](../src/components/resources/) and the
  [crash-page SVG](../src/components/crash/core/browser/resources/sadtab_thorium.svg).
- [Windows Shell icon](../src/content/shell/app/thorium_shell.ico) and
  [Windows installer icon](../src/chrome/installer/setup/setup.ico).

Update these files when changing the corresponding design. Documentation can
reference the same images without keeping another copy under `logos/`.
[`STAGING/apple.png`](STAGING/apple.png) is shared by the main README and the
macOS icon generation guide.

Platform setup, patch, or generation workflows determine which files are copied
or generated. Identical overlay artwork is stored once; additional platform and
DPI paths are listed in [`resource_aliases.json`](../infra/resource_aliases.json)
and copied during setup. Edit the source named by the manifest and rerun setup.
In particular, do not manually replace macOS `Assets.car` or
`app.icns`; follow [`NEW/mac/gen/README.md`](NEW/mac/gen/README.md) so both are
generated from the same checked-in sources.

The macOS document badges use the canonical PNGs under `src/`.
The [generator](NEW/mac/gen/build_app_icon.py) validates both source and staged
images against fixed SHA-256 digests of the reviewed artwork. Follow the
[generation guide](NEW/mac/gen/README.md) when updating those images and digests.
Debug Shell packaging reads its PNG and Windows ICO files directly from
[`NEW/thorium_debug_shell/`](NEW/thorium_debug_shell/).

## Reusing ICO artwork

The ICO files below retain the exact pixels of the PNG exports consolidated
into them. Frame numbers are zero-based; the mappings were checked for size,
RGBA pixels, and color metadata. Other PNGs remain where they are build inputs
or have different pixels or color metadata.

| Artwork | Retained ICO | Size in pixels → frame |
| --- | --- | --- |
| Shell | [thorium_shell.ico](../src/content/shell/app/thorium_shell.ico) | 16 → 0, 32 → 1, 48 → 2, 64 → 3, 256 → 4 |
| Historical Web Store bag | [chrome_pwa_launcher.ico](../src/chrome/browser/web_applications/chrome_pwa_launcher/chrome_pwa_launcher.ico) | 16 → 0, 32 → 1, 48 → 2, 64 → 3, 256 → 4 |
| VS2012 installer | [Setup_Install.ico](NEW/win/VS2012/Setup_Install.ico) | 48 → 7 |
| Thorium installer | [setup.ico](../src/chrome/installer/setup/setup.ico) | 16 → 0, 32 → 1, 48 → 2, 64 → 3, 256 → 4 |
| Historical Shell | [thorium-devtools.ico](NEW/win/thorium-devtools.ico) | 16 → 0, 32 → 1, 48 → 2, 64 → 3, 256 → 4 |
| Indexed application icon | [chromium.ico](../src/chrome/app/theme/chromium/win/chromium.ico) | 16 → 0, 32 → 1, 48 → 2, 64 → 3 |
| Historical application icon | [OLD/chromium.ico](OLD/chromium.ico) | 16 → 3, 32 → 4, 48 → 5, 256 → 6 |
| Application icon before the DPI changes | [PRE_DPI_FIX_BACKUP/chromium.ico](PRE_DPI_FIX_BACKUP/chromium.ico) | 16 → 3, 32 → 4, 48 → 5, 256 → 6 |
| Grayscale application icon | [thorium_greyscale.ico](STAGING/greyscale/thorium_greyscale.ico) | 16 → 0, 32 → 1, 48 → 2, 64 → 3, 256 → 4 |

For example, run ImageMagick from the repository root to extract the 256px
Shell image:

```shell
magick 'ico:src/content/shell/app/thorium_shell.ico[4]' /tmp/thorium-shell-256.png
```

Extract a frame at its native size. If an ICO changes, review its frame order
and update the corresponding mapping above.

## Licensing

- The Thorium circular atom/roundel and Thorium wordmark artwork are licensed
  under GPL-3.0-only. The exact covered source files, platform exports, and
  corresponding overlay derivatives are defined in
  [`THORIUM_LOGO_LICENSE.md`](THORIUM_LOGO_LICENSE.md). The complete license
  text is in [`GPL-3.0.txt`](GPL-3.0.txt).
- Chromium-derived branding remains under Chromium's BSD-style
  [`CHROMIUM_LICENSE`](../infra/CHROMIUM_LICENSE).
- Assets explicitly identified as Apache-derived are covered by
  [`APACHE_LICENSE.txt`](APACHE_LICENSE.txt). The presence of that file does
  not make every asset in this directory Apache-licensed.
- Third-party logos and photographs retain their respective owners' rights and
  are not relicensed merely by being stored in this directory.
- Thorium source code outside the explicitly covered logo artwork remains under
  the repository's [BSD 3-Clause license](../LICENSE.md), unless a file states
  otherwise.

<img src="https://github.com/Alex313031/thorium/blob/main/logos/STAGING/error_dog.png" alt="Thorium error dog" width="256">
