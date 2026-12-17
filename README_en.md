# ForestMap for QGIS

QGIS plugin that connects to a ForestMap account:

- **My projects** — open in QGIS the projects synchronized by the ForestMap
  mobile app (points, lines, areas, GPS tracks, forest inventory plots and trees),
  with the app's symbology. The project's maps (GeoPDF, GeoTIFF, satellite and
  elevation images) open in QGIS as read-only layers.
- **Send to phone** — send back only the changes (create, edit, delete) made
  in editable layers. GPS tracks and inventory layers are read-only. An image
  (GeoTIFF or GeoPDF) placed in the project's group in QGIS goes to the account
  and back to the phone. Online basemaps are never sent or downloaded.

The plugin is part of the ForestMap **Professional** plan (also during the
Professional free trial).

No password is typed in QGIS: the connection is authorized in the web browser
and the access key is kept in the **operating system's own vault** (Windows
Credential Manager, macOS Keychain or the Linux Secret Service), not in the QGIS
authentication database. The plugin only talks to the ForestMap service
(`forestmapgeo.com.br` and its file storage), and only after you connect.

Works with QGIS 3.0 or newer, including QGIS 4.

- Source code: https://github.com/dantenoronha/forestmap-qgis
- Report a problem: https://github.com/dantenoronha/forestmap-qgis/issues
  (tell the plugin and QGIS versions and what happened; never paste access
  keys, connection codes or passwords).

License: GPL-2.0-or-later. Copyright (C) 2026 Dante Noronha de Mello Franco.
