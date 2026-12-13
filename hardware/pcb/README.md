# SimCircle PCB projects

The [JLC-02 pre-routing review](simcircle_jlc_rev2_preflight/README.md) covers candidate changes to JLC-01. The [momentary power and USB charging proposal](simcircle_jlc_rev2_preflight/POWER_BUTTON_PROPOSAL.md) also records the display's 3.3 V bench result. Both are design studies. The routed files below still describe JLC-01.

**Current routed controller:** [SimCircle JLC-01](simcircle_jlc_rev1/README.md), with its [editable KiCad package](simcircle_jlc_rev1/simcircle_jlc_rev1_editable_project.zip), [rear preview](simcircle_jlc_rev1/preview/rear.png) and [Gerber/drill ZIP](simcircle_jlc_rev1/fabrication/simcircle_jlc_rev1_gerbers.zip).

The cheaper JLC BOM is implemented: 72 SMT parts on the rear, two copper layers, original 37 × 45.5mm keyhole outline, directly mating LCD holes and three remote-button pairs. Native DRC, connectivity, schematic parity and ERC report zero findings. The regulator/protection circuitry and USB area are rerouted; 1,123 original trace segments remain unchanged. Ordinary unfilled thermal holes replace the earlier filled/capped construction. USB is now all-SMT with about 0.325mm overhang. Factory CAM/placement review and physical prototype qualification remain; no order has been placed.

**Selected manufacturing direction:** [JLCPCB Standard, original keyhole shape and directly mating LCD pins](MANUFACTURING_DECISION.md). The pure circular alternative has been dropped from the active path.

The [pre-routing audit](prepurchase_audit/README.md) rechecks the existing board and identifies the signal routes and mechanical features to preserve, plus the power, thermal and front-component changes needed for the low-cost assembly target.

The preceding routed prototype is preserved as [simcircle_lcd_mate_routed](simcircle_lcd_mate_routed/README.md), with its [complete project ZIP](simcircle_lcd_mate_routed_prototype.zip), [board preview](simcircle_lcd_mate_routed/preview/sample_board.png), [copper view](simcircle_lcd_mate_routed/preview/copper_routing.png) and [Gerber/drill ZIP](simcircle_lcd_mate_routed/fabrication/simcircle_lcd_mate_prototype_fabrication.zip).

It retains the measured 37 x 45.5 mm outline, top USB overhang, seven-hole 2.54 mm LCD interface and three through-hole remote-button pairs. The two copper layers are fully routed. There are 67 rear SMT parts, four small front resistors and rear USB. Native DRC, connectivity, schematic parity and ERC each have zero findings; both firmware applications compile with the matching routed LCD_MATE profile. The project includes a schematic, BOM, placement files, assembly STEP and source-bound layout/power reviews. It has not been built or tested; LCD fit, battery/charging behavior, ground-return performance and thermal behavior remain prototype checks. Read the fabrication notes for the 28 selectively filled and copper-capped thermal holes.

The earlier measured-LCD **unrouted placement sample** is [simcircle_lcd_mate](simcircle_lcd_mate/README.md), with its [original KiCad and mechanical ZIP](simcircle_lcd_mate_placement_sample.zip). Its old pin assignment is superseded by the routed project's firmware map; keep each board with its matching schematic and pin map.

It follows the user's measured 37 x 45.5 mm display outline with a 23 mm lower tab. All 69 SMT parts and USB occupy the rear of a two-copper-layer motherboard. USB exits at the top, and three remote-button solder pairs sit at the lower left in the screen's front view. The seven-pin LCD landing uses 2.54 mm pitch; its absolute row position and the proposed 2.5 mm board gap remain provisional. The package includes a sandwich STEP assembly, a 1:1 mating template and checked firmware-profile instructions.

**This is an unrouted sample:** 201 connections remain. Native geometric DRC, schematic parity and ERC have zero findings; physical fit, complete routing and prototype testing are still required. The firmware has an opt-in LCD-mate profile for the rear IMU orientation.

The previous circular sample is [simcircle_36mm_remote](simcircle_36mm_remote/README.md), with its [KiCad project ZIP](simcircle_36mm_remote_placement_sample.zip).

It uses a 36 mm circular PCB, two copper layers and components on both faces. Three remote buttons connect through labeled solder-hole pairs. There are no onboard pushbuttons or LEDs. The USB-C connector housing extends 2.36 mm beyond the circular edge; its mounting copper and drills remain inside the board.

**This is an unrouted placement sample.** It has no fabrication Gerbers. Routing, physical fit checks and prototype validation remain.

Earlier designs are preserved in `simcircle_36mm`, `simcircle_rev_b` and `simcircle_rev_a`.

The earlier [display-stack concept](simcircle_display_stack_concept/README.md) records architecture and assembly-cost research before the measured model was supplied. The measured-LCD sample above supersedes its provisional dimensions and side-facing USB proposal.
