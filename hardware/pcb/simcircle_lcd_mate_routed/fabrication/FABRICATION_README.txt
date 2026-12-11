SIMCIRCLE LCD MATE - EXPERIMENTAL PROTOTYPE FABRICATION DATA

Two copper layers, nominal 1.6 mm finished board; 37 x 45.5 mm measured keyhole outline.
Intended outer copper: nominal 35 micrometres (1 oz) per layer; ENIG finish.
Require at least 20 micrometres finished plated-hole barrel copper for the DC
estimate basis. Confirm the supplier's finished stackup and plating specification.
67 SMT parts and USB on the rear; 4 small SMT parts on the LCD-facing side.
F_Paste and B_Paste are the two stencil layers, not copper layers.
Both masks and legends are included. Edge_Cuts is the closed routed board profile.
Do not add the USB connector overhang to the board cut. Do not mirror any supplied file.
Gerbers and drills share the native auxiliary origin [81.5, 81.5] mm.
Exported coordinates use X right and Y up. Dimensions and units are millimetres.

DRILL OPERATIONS: {"NPTH_round": 2, "PTH_round": 211, "PTH_slot": 4}
Use BOTH PTH and NPTH Excellon files. PTH slots are in G85 format.
The drill validation compares count, plating, diameter, location and slot endpoints
against the exact exported PCB, including all ordinary vias and thermal drills.
J8 is a rear UART probe/solder feature, not a fitted part. Its native pad geometry
is recorded in native_drills.json under UART_service. The final 0.80 mm SMD
probe lands have no drill holes or paste apertures. Remote-button pairs J5-J7
and the seven-pin 2.54 mm LCD interface J3 retain their plated through holes.

SELECTIVE FILLED / PLANARIZED / COPPER-CAPPED THERMAL HOLES REQUIRED:
U1: 9 holes; U3: 4 holes; U4: 15 holes; total 28.
See thermal_hole_schedule.csv for exact locations and drill diameters.
Confirm a suitable selective via-in-pad fill, planarization and copper-cap process
with the fabricator before an order. Gerber and Excellon files alone do not encode
which holes need this treatment. Tenting alone does not satisfy this requirement.
The process, finish, copper stackup, stencil aperture design, reflow and hidden-joint
inspection require supplier confirmation; the prototype files are not a quote.

Native DRC, connectivity and schematic-parity checks passed for this export.
Those checks do not establish electrical function, copper current capacity,
battery protection, USB signal integrity, enclosed temperature, or actual LCD fit.
Startup, low-battery, charge-while-operating and protection-trip tests remain pending.
Charging remains approximately 100 mA with the existing 100 mA total USB-input policy.
No manufacturing order, assembly order or upload was performed by this tool.
