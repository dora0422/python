CafeFinder V11 - V10 update package

1. Close all running CafeFinder terminal windows.
2. Extract the ZIP, then double-click update_v10.bat in File Explorer.
3. Open the Local URL shown in the terminal. The default existing project is
   %USERPROFILE%\Downloads\CafeFinder_V7\CafeFinder (the folder upgraded in place).
4. Existing secrets.toml, Google API module, CSV, SQLite and public caches are preserved.

V11: bold hero headline, responsive CSS, optional location and distance filters,
local-browser public-source favorites with JSON backup/import, Google Maps photo links.
Google Demo Key does not support Place Photos; no store images are embedded or invented.
Location requires browser permission and may be blocked by iframe/browser policy;
manual coordinates are available. Location is used in the current server session only,
not sent to Google or written to disk. Distances are straight-line distances for already
retrieved results, not a complete nearby search. Favorites are browser/origin-specific,
only public-source IDs are stored, and may be lost if site storage is cleared.
No new API requests are added. Browser and Windows runtime tests are still needed.
