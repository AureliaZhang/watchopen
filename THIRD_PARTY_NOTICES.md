# Third-party sources and notices

## Included source

### aur3l14no/accessory-location

- Source: https://github.com/aur3l14no/accessory-location
- Base commit: `8a13296a3d81dae18ad4481e7a9eca913c2c644f`
- Included at: `vendor/accessory-location/`
- License: **GPL-3.0-only**, preserved there and at the project root.
- The original README, authentication documentation and source acknowledgements are retained.
- Local changes are recorded in `WATCHOPEN-CHANGES.md` and `MODIFICATIONS.md`.

WatchOpen does not claim authorship of the upstream USB transport, iAP2 link, NMEA encoder or
MFi helper. This is a modified distribution with additional interface and lifecycle controls.

## References, without bundled source or binaries

- youcci/playport: https://github.com/youcci/playport — commit
  `9a0882dd0ffe48e467b59d58b12d81391df55ade`, MFi-v3 and iAP2/NMEA reference.
- shihabal3amri/DiPlay: https://github.com/shihabal3amri/DiPlay — v0.2.7,
  authentication provenance and USB CarKit reference.
- D1ngtalk/iap2loc: https://github.com/D1ngtalk/iap2loc — commit
  `ca3293b8a2f5881f74e25baa866bd1b9d7673d92`, signing and Mac transport reference.

These complete repositories and their release binaries are not included. Further upstream
acknowledgements are preserved in `vendor/accessory-location/docs/sources.md`.

## Downloaded dependencies

uv, Python, pymobiledevice3, cryptography and their dependencies are downloaded separately.
They retain their own licenses. No interpreter, uv executable, APK, runtime environment or
package wheel is bundled in this source release.

## Identity material

No private key, certificate, pairing record or captured device session is included.
The GPL grant for source code does not relicense third-party identity material. The public
DiPlay preview describes its shared experimental identity separately:
https://github.com/shihabal3amri/DiPlay/blob/main/docs/THIRD_PARTY_NOTICES.md#experimental-authentication-data
See also the retained upstream authentication documentation.

## WatchOpen additions

Copyright (C) 2026 AureliaZhang and WatchOpen contributors. GPL-3.0-only.
Modified distribution date: **2026-12-13**. No warranty is provided. Copying, modification
and distribution are allowed under the included GPL terms, including preservation of notices
and provision of the corresponding source.
