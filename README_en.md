# ForestMap for QGIS

QGIS plugin that connects to a ForestMap account:

- **My projects** — open in QGIS the projects synchronized by the ForestMap
  mobile app (points, lines, areas, GPS tracks, inventory plots and trees),
  with the app's symbology.
- **Send to phone** — send back only the changes (create, edit, delete) made
  in editable layers. GPS tracks and inventory layers are read-only.

Requires a ForestMap account with an active subscription. Connects to
`forestmapgeo.com.br`. No password is typed in QGIS; access keys are stored in
the QGIS authentication database.

Works with QGIS 3.0 or newer, including QGIS 4.

- Source code: https://github.com/dantenoronha/forestmap-qgis
- Report a problem: https://github.com/dantenoronha/forestmap-qgis/issues
  (tell the plugin and QGIS versions and what happened; never paste access
  keys, connection codes or passwords).

License: GPL-2.0-or-later. Copyright (C) 2026 Dante Noronha de Mello Franco.
