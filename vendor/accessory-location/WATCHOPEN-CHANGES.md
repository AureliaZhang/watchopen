# Local WatchOpen changes

Modified by AureliaZhang and WatchOpen contributors on 2026-12-13.

Base: aur3l14no/accessory-location commit
`8a13296a3d81dae18ad4481e7a9eca913c2c644f` (GPL-3.0-only).

- Pin cryptography to 46.0.3 and refresh uv.lock. The original lock selected
  cryptography 50.0.2, which has no macOS Intel wheel. Version 46.0.3 supplies
  wheels for both Mac architectures and supports the required prehashed P-256 API.
- Attempt cleanup of the iAP2 link, USB lockdown connection and local helper
  independently, so one cleanup exception does not skip the remaining resources.
- Refresh the locked AV dependency to versions 18.1.1 / 19.1.0, replacing the
  yanked versions in the original lock. AV is excluded on macOS by its dependency marker.

The USB transport and link protocol remain the upstream implementation. WatchOpen
launchers, session bounds, local logs and manual verification live outside this
directory. Identity assets are outside this checkout and are not GPL source.
