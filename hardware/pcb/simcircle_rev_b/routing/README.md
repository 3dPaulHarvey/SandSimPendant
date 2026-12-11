# Reviewed routing source

This directory contains the exact input board, DSN and final SES used for the
reviewed two-layer copper. The routing has zero native KiCad violations and zero
unconnected items. The independent audit also found no new via overlapping an
SMT solder land and no foreign copper in the protected bottom-layer regions.

Reproduce the copper from the repository root with KiCad 10.0.6 Python:

```powershell
& 'C:/Program Files/KiCad/10.0/bin/python.exe' tools/import_simcircle_rev_b_routing.py --output tmp/revb_route_reproduction/simcircle_rev_b.kicad_pcb
```

The importer verifies input hashes, imports the SES, removes two explicitly
recorded redundant STRAP3 vias, fills zones, compares all copper geometry with
the reviewed geometry hash, checks footprint/pad/path preservation, and runs
native DRC. It writes the board, project, DRC report and import audit at the
requested output location. The source artifacts remain unchanged.

The release applies metadata and silkscreen finalization after this routing
import, then repeats native schematic-parity DRC and manufacturing audits.
Use the production project for the finalized labels and component metadata.

The routing used the official Freerouting 2.6.0 native Windows CLI, requiring no
Java installation. Its release URL, archive SHA256 and exact final routing
options are recorded in `routing_manifest.json`. A new routing run may choose
different geometry; the stored SES reproduces the reviewed geometry exactly.

The final routing pass prioritized LCD_CS and LCD_DC, used 0.45/0.20 mm signal
vias, and forbade new vias inside or touching SMT pads. Power, USB and crystal
routes were held fixed. The four U3 thermal holes, nine U1 thermal holes and
fifteen U4 thermal holes are explicitly specified VIPPO features requiring
filled, copper-capped and planarized fabrication.

The conservative DSN via keepouts include existing ground vias, so Freerouting
reports fixed-item model warnings and one ground-plane model incomplete.
KiCad's filled copper connectivity and native DRC are the acceptance checks;
no violations or unconnected items were suppressed.
