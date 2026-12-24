/* Plain-words help for every print setting the Slicer offers: what it does, and when to change it. One sentence or two, no jargon left
 * unexplained. The names and choices come from the engine's option table (backend/process_settings.py); these words are Deja Vu1's own.
 * Where a line says something about Snapmaker's U1 presets, it was checked in their version 2.4.1 profile files. */
'use strict';
window.SLHELP = (() => {
  const HELP = {
    layer_height:
      'How thick each layer is. Thinner layers show finer detail and print slower; thicker layers print faster and show steps. Each U1 nozzle has its own limits.',
    initial_layer_print_height:
      'The thickness of the very first layer. A slightly thicker first layer is more forgiving of a plate that is not perfectly level.',
    line_width:
      'How wide each printed line is. It starts near the nozzle size. Wider lines are stronger and quicker; narrower lines show finer detail.',
    initial_layer_line_width: 'Line width on the first layer. Wider lines grip the plate better.',
    outer_wall_line_width:
      'Line width of the visible outside wall. Narrower gives crisper surfaces.',
    inner_wall_line_width:
      'Line width of the walls inside the outer wall. Wider walls print faster and are stronger.',
    top_surface_line_width: 'Line width of the top surface. Narrower lines give a smoother top.',
    sparse_infill_line_width: 'Line width of the fill inside the part. Wider lines fill faster.',
    internal_solid_infill_line_width: 'Line width of the solid layers hidden inside the part.',
    support_line_width:
      'Line width of support material. Narrower supports are easier to break away.',
    seam_position:
      'Where each layer starts and ends its outer wall, which leaves a small mark. Back hides it behind the model, Aligned lines the marks up in one place, Random scatters them, Nearest is quickest.',
    seam_gap:
      'Stops the outer wall a hair short of where it started so the seam does not bulge. Change it only if the seam shows a blob or a gap.',
    seam_slope_type:
      'Ramps the start and end of the wall into each other over a distance so the seam is hard to see. Worth trying on smooth round parts.',
    staggered_inner_seams:
      'Moves the seams of inner walls away from each other so they do not line up into one weak line.',
    resolution:
      'The smallest detail kept when the slicer simplifies a model’s outline. Smaller keeps more detail and makes bigger files.',
    xy_hole_compensation:
      'Makes holes bigger (positive) or smaller (negative) by this much, for parts that must fit a screw or a pin. Print a test piece and adjust in small steps.',
    xy_contour_compensation:
      'Makes the outside of a part bigger (positive) or smaller (negative), to correct a part that prints too large or too small.',
    elefant_foot_compensation:
      'Pulls the first layers in a little so the bottom edge does not bulge outwards (an “elephant’s foot”). Raise it if the bottom of a part flares.',
    precise_outer_wall:
      'Spaces the outer wall more exactly so dimensions come out closer to the model. Can print the walls slightly slower.',
    ironing_type:
      'Passes the hot nozzle over a top surface again, with very little filament, to smooth it. Slower; use it on flat tops that show.',
    ironing_flow:
      'How much filament the ironing pass pushes out. A low flow smooths; too much leaves marks.',
    ironing_spacing: 'The distance between ironing lines. Smaller is smoother and slower.',
    ironing_speed: 'How fast the ironing pass moves. Slower is smoother.',
    wall_generator:
      'How walls are made. Arachne varies the line width so thin parts fill cleanly; Classic keeps every line the same width.',
    wall_sequence:
      'The order walls print in. Outer first gives crisper outside edges; inner first hides small flaws behind the outer wall.',
    only_one_wall_top:
      'Prints just one wall on top surfaces, leaving more room for a smooth top pattern.',
    detect_thin_wall: 'Prints walls thinner than a normal line anyway, instead of leaving a gap.',
    detect_overhang_wall:
      'Notices walls that hang out over nothing and slows them so they print cleanly.',
    reduce_crossing_wall:
      'Plans travel moves that avoid crossing walls, which cuts down on marks and stringing.',
    max_travel_detour_distance:
      'How far the nozzle may go out of its way to avoid crossing a wall. Longer detours mean fewer marks and more travel.',
    bridge_flow:
      'Scales the filament for bridges (lines printed across thin air). Lower pulls the line tighter; raise it if bridges sag.',
    thick_bridges: 'Prints bridges with a thicker line so they span gaps more reliably.',
    wall_loops:
      'How many walls surround the part. More walls make it stronger and heavier. Two to four is common.',
    top_shell_layers:
      'How many solid layers close the top. More layers hide the infill pattern and make a stronger top.',
    top_shell_thickness:
      'The minimum thickness of the top, in millimetres. Whichever is thicker, the layers or this, wins.',
    top_surface_pattern: 'The line pattern of the top surface. Monotonic looks smoothest.',
    bottom_shell_layers: 'How many solid layers form the bottom.',
    bottom_shell_thickness: 'The minimum thickness of the bottom, in millimetres.',
    bottom_surface_pattern:
      'The line pattern of the bottom surface, the side that sits on the plate.',
    internal_solid_infill_pattern: 'The pattern of the solid layers hidden inside the part.',
    sparse_infill_density:
      'How much of the inside is filled. Higher is stronger and slower. Ten to twenty percent suits most parts.',
    sparse_infill_pattern:
      'The shape of the fill inside. Gyroid and cubic are strong in every direction, lightning saves filament in display parts, grid is simple and quick.',
    infill_direction:
      'The angle of the fill lines, in degrees. Turn it to line the lines up with the load.',
    infill_wall_overlap:
      'How far the fill pushes into the walls so they bond. Too much can show through the surface.',
    minimum_sparse_infill_area:
      'Small patches of fill below this area are printed solid instead, which avoids tiny fiddly islands.',
    infill_combination:
      'Prints fill every few layers, in a thicker pass, to save time. The fill is hidden inside the part.',
    initial_layer_speed: 'How fast the first layer prints. Slower grips the plate better.',
    initial_layer_infill_speed: 'How fast the first layer’s fill prints.',
    outer_wall_speed: 'How fast the visible outer wall prints. Slower gives a better surface.',
    inner_wall_speed: 'How fast inner walls print. They are hidden, so they can be faster.',
    small_perimeter_speed:
      'Speed for very small walls such as holes, in mm/s or as a percent of the outer wall speed. Small features print better slowly.',
    sparse_infill_speed: 'How fast the fill prints. Fast is usually fine because it is hidden.',
    internal_solid_infill_speed: 'How fast the solid layers inside the part print.',
    top_surface_speed: 'How fast the top surface prints. Slower makes a smoother top.',
    gap_infill_speed: 'How fast narrow gaps between walls are filled. Slower keeps them neat.',
    support_speed: 'How fast supports print.',
    support_interface_speed:
      'How fast the layers where a support touches the model print. Slower gives a cleaner underside.',
    bridge_speed: 'How fast bridges print. Slower helps them stay tight.',
    enable_overhang_speed:
      'Slows walls that hang out over nothing so they cool and hold their shape.',
    overhang_1_4_speed: 'Speed for walls that overhang by 10 to 25 percent of the line width.',
    overhang_2_4_speed: 'Speed for walls that overhang by 25 to 50 percent of the line width.',
    overhang_3_4_speed: 'Speed for walls that overhang by 50 to 75 percent of the line width.',
    overhang_4_4_speed: 'Speed for walls that overhang by 75 to 100 percent of the line width.',
    travel_speed:
      'How fast the head moves when it is not printing. Faster saves time; very fast can shake the printer.',
    default_acceleration:
      'How quickly the head speeds up and slows down while printing. Lower is gentler and quieter; higher is faster.',
    outer_wall_acceleration:
      'Acceleration while printing the outer wall. Lower keeps the surface cleaner.',
    inner_wall_acceleration: 'Acceleration while printing inner walls.',
    top_surface_acceleration:
      'Acceleration while printing the top surface. Lower gives a better finish.',
    sparse_infill_acceleration:
      'Acceleration while printing fill, in mm/s² or a percent of the normal acceleration.',
    initial_layer_acceleration:
      'Acceleration on the first layer. Lower is gentler on a layer that is still sticking.',
    travel_acceleration: 'Acceleration of travel moves.',
    default_jerk:
      'How abruptly the head may change direction. Lower gives smoother corners and less ringing; higher is faster.',
    infill_jerk: 'The same, while printing fill.',
    enable_support:
      'Prints temporary material under overhangs so they do not droop. Turn it on when the model has surfaces that hang out more than about 45 degrees.',
    support_type:
      'Normal supports are straight pillars; tree supports branch and touch less of the model. Auto places them for you; manual only where you paint them.',
    support_style:
      'The shape of the support. Snug hugs the model, Grid is simple, the Tree styles branch.',
    support_threshold_angle:
      'Overhangs steeper than this angle get support. A smaller angle adds more support.',
    support_on_build_plate_only:
      'Supports grow only from the plate, never from the model’s own surfaces. Less to clean up, but some overhangs go unsupported.',
    support_top_z_distance:
      'The gap between the top of a support and the model, in millimetres. A bigger gap breaks away more easily and leaves a rougher underside.',
    support_bottom_z_distance: 'The gap under supports that stand on the model, in millimetres.',
    support_object_xy_distance: 'The sideways gap between supports and the model.',
    support_base_pattern: 'The pattern inside the support body.',
    support_base_pattern_spacing:
      'How far apart the support lines are. Wider uses less filament and holds less.',
    support_interface_top_layers:
      'How many dense layers sit between the support and the model’s underside. More makes a smoother underside.',
    support_interface_bottom_layers: 'Dense layers where supports rest on the model from below.',
    support_interface_pattern: 'The pattern of the dense layers next to the model.',
    independent_support_layer_height:
      'Lets support layers be a different thickness from the model’s. Thicker support layers print faster.',
    raft_layers:
      'Layers printed under the model like a mat. Helps a stubborn part stick; costs time and filament.',
    enable_prime_tower:
      'A tower printed beside the model where the nozzle is cleaned and the new colour is primed after every head change. Needed for clean colours on the U1; switch it off only for single-head prints.',
    prime_tower_width:
      'How wide the tower is. A wider tower stands more steadily and uses more filament.',
    prime_tower_brim_width: 'A flat rim around the tower’s foot that helps it stick and stand.',
    prime_tower_brim_chamfer: 'Shrinks the tower’s brim a little each layer.',
    prime_tower_brim_chamfer_max_width: 'The widest the shrinking edge may be.',
    wipe_tower_x:
      'Where the tower’s left edge stands on the plate, in millimetres from the left. Move it to keep it clear of your models.',
    wipe_tower_y:
      'Where the tower’s front edge stands on the plate, in millimetres from the front.',
    wipe_tower_filament:
      'Which head prints the tower’s walls: 1 is T0, 4 is T3, and 0 lets the engine choose. Pick a material that bonds with all the others on the plate so the tower holds together.',
    wipe_tower_max_purge_speed: 'The fastest the tower prints, not counting the ramming moves.',
    wipe_tower_no_sparse_layers:
      'Skips the tower on layers where no head changes. The engine marks this beta.',
    wipe_tower_wall_type:
      'The shape of the tower wall. Rectangle is plain, Cone widens toward the base so a tall tower stands, Rib adds four ribs to the wall. Snapmaker’s U1 presets in version 2.4.1 use the rib wall.',
    wipe_tower_cone_angle: 'How wide the cone’s base is. A larger angle makes a wider base.',
    wipe_tower_rib_width: 'How thick the tower’s ribs are.',
    wipe_tower_extra_rib_length:
      'Longer ribs make a stiffer tower. They cannot be shorter than the purge volume needs.',
    wipe_tower_fillet_wall: 'Rounds the corners of the tower.',
    prime_tower_enable_framework: 'Adds ribs inside the tower to make it stiffer.',
    wipe_tower_extra_spacing:
      'The spacing of the purge lines on the tower, as a percent. Wider spacing is quicker.',
    wipe_tower_extra_flow:
      'Extra filament for the purge lines, as a percent, which makes them thicker.',
    interlocking_beam:
      'Prints small interlocking beams where two materials meet inside one part, so a pair that bonds weakly holds. Snapmaker advises it for such pairs.',
    ooze_prevention:
      'Lowers the temperature of the heads that are waiting so they do not leak while another head prints.',
    skirt_loops:
      'How many outlines are printed around the plate before the model, to prime the nozzle. Zero turns the skirt off.',
    skirt_distance: 'The gap between the skirt and the model.',
    skirt_height: 'How many layers tall the skirt is.',
    brim_type:
      'A flat rim around the first layer that holds the part to the plate. Outer only is common, Auto lets the engine decide where one is needed, Ears adds small discs at corners.',
    brim_width:
      'How wide the brim is. Wider holds tall or thin parts better and takes longer to remove.',
    brim_object_gap: 'A small gap between the brim and the part so it peels away cleanly.',
    print_sequence:
      'By layer prints all objects together, layer by layer. By object finishes one model before starting the next; the head must clear finished objects, so keep them well apart.',
    spiral_mode:
      'Prints a hollow shape as one continuous spiral with no seam. Only for single-wall vases and similar shapes.',
    slow_down_layers: 'Slows the first few layers a little so they stick.',
    fuzzy_skin: 'Adds a random roughness to the outer wall for a textured, grippy surface.',
    fuzzy_skin_thickness: 'How rough the fuzzy skin is.',
    fuzzy_skin_point_distance: 'How close together the rough points are.',
    exclude_object:
      'Lets a failed object be skipped in the middle of a print, from the Printer screen.',
    gcode_label_objects: 'Marks each object in the G-code comments.'
  };
  const CHOICE = {
    'normal(auto)': 'Normal (auto)',
    'tree(auto)': 'Tree (auto)',
    'normal(manual)': 'Normal (manual)',
    'tree(manual)': 'Tree (manual)',
    'by layer': 'By layer',
    'by object': 'By object',
    no_brim: 'None',
    outer_only: 'Outer only',
    inner_only: 'Inner only',
    outer_and_inner: 'Outer and inner',
    auto_brim: 'Auto',
    brim_ears: 'Ears',
    '3dhoneycomb': '3D honeycomb',
    adaptivecubic: 'Adaptive cubic',
    supportcubic: 'Support cubic',
    'tri-hexagon': 'Tri-hexagon',
    alignedrectilinear: 'Aligned rectilinear',
    hilbertcurve: 'Hilbert curve',
    archimedeanchords: 'Archimedean chords',
    octagramspiral: 'Octagram spiral',
    monotonicline: 'Monotonic line',
    'rectilinear-grid': 'Rectilinear grid',
    rectilinear_interlaced: 'Rectilinear interlaced',
    allwalls: 'All walls',
    'inner wall/outer wall': 'Inner wall, then outer wall',
    'outer wall/inner wall': 'Outer wall, then inner wall',
    'inner-outer-inner wall': 'Inner, outer, inner',
    'no ironing': 'None'
  };
  const choiceLabel = c =>
    CHOICE[c] || c.charAt(0).toUpperCase() + c.slice(1).replace(/[_-]/g, ' ');

  return { HELP, choiceLabel };
})();
