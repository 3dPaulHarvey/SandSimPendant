# Native Fritzing file research

Primary sources checked on 2026-12-04:

- https://github.com/fritzing/fritzing-app/wiki/2.2-Sketch-file-format
- https://github.com/fritzing/fritzing-app/wiki/2.1-Part-file-format
- https://github.com/fritzing/fritzing-app/blob/develop/src/mainwindow/mainwindow.cpp
- https://github.com/fritzing/fritzing-parts

An `.fzz` is a ZIP containing a sketch `.fz` and optional custom part `.fzp` and
SVG files. The official `writePartToZip` implementation uses flat member names:
`part.NAME.fzp` and `svg.breadboard.NAME.svg`, `svg.schematic.NAME.svg`, etc.
The FZP references `breadboard/NAME.svg`, without the `svg.` archive prefix.

The sketch root is `<module fritzingVersion="...">`, with `<views>` settings
and `<instances>`. Each part instance references a module ID and unique integer
modelIndex. Each view has a geometry and optional connector connections. Wires
are instances of `WireModuleID`, with two endpoint connectors, geometry x/y plus
x1/y1/x2/y2, wireFlags=64 for breadboard wires, and wireExtras color and mils.
Connections refer to the endpoint's modelIndex, connectorId, and view layer.
Write reciprocal connections for each pair.

Custom parts need a unique moduleId, metadata including a family property, views
with SVG layer IDs, and connector definitions whose svgId exists in the relevant
SVG. Breadboard internal conductive strips are `<bus>` elements with connector
members. A resistor or transistor must not declare its terminals as a bus.

Reference core IDs downloaded here:

- HalfBreadboardModuleID (`core/halfBreadboard.fzp`)
- 0152b316-ca6e-11ee-a6fa-8be78db221f8BreadboardModuleID (`core/Half_breadboard_v2.fzp`)
- ResistorModuleID (`core/resistor.fzp`)
- 33b94ebdb1ef4e7cf0f8425956cfca60 (`core/Pushbutton.fzp`)
- NPN-to92-ebc (`core/transistor_signal_NPN_TO92_EBC.fzp`)

The EBC NPN's connectors are connector0=emitter, connector1=base,
connector2=collector in breadboard view. User confirmed Q2/Q3 pin 1=E, 2=B, 3=C.
Do not substitute the CBE part or guess a physical ESP32 header placement.

`Button.fzz.xml` and `Amplification.fzz.xml` are unpacked official sketches for
format reference. `mainwindow.cpp` is the official implementation reference.
No Fritzing application is installed; ZIP/XML/connectivity validation is possible,
but should not be described as successful opening in the application.

Downloaded official parts graphics use CC BY-SA 3.0; see the saved license.
These are research assets. Original custom graphics can be drawn for the final
project without copying the reference part graphics.
