/* Approved dot-built geometric scenes, shared with the pendant.
 * Target geometry preserves the incoming shape; both designs use a 20% zoom. */
(function (host, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else host.SimCircleGeometry = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const TAU = Math.PI * 2;
  const study = (id, title, subtitle, description, count) => ({
    id, title, subtitle, description, count, group: 'geometry', previewOnly: false
  });

  const EFFECTS = [
    study('geometry-gyroscope', 'Gyroscope', 'Three rings finding new alignments',
      'Three nested dotted rings rotate on different axes, opening from fine ellipses into wide circles.', 96),
    study('geometry-torus-knot', 'Torus knot', 'One continuous woven loop',
      'A smooth three-lobed knot turns through itself. A gentle change in dot size helps the crossings read in depth.', 108)
  ];

  function rotate(p, yaw, pitch, roll = 0) {
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    const x = p[0] * cy + p[2] * sy, z = -p[0] * sy + p[2] * cy;
    const y = p[1] * cp - z * sp, depth = p[1] * sp + z * cp;
    const cr = Math.cos(roll), sr = Math.sin(roll);
    return [x * cr - y * sr, x * sr + y * cr, depth];
  }
  function target(id, slot, t, particle) {
    const i = Math.max(0, Math.floor(slot));
    let p, radius = 5.4;
    if (id === 'geometry-gyroscope') {
      const ring = Math.floor((i % 96) / 32), u = (i % 32) * TAU / 32 + t * .10;
      const r = (87 - ring * 17) * 1.2;
      const circle = [r * Math.cos(u), r * Math.sin(u), 0];
      p = rotate(circle, ring * .7 + t * (.09 + ring * .045),
        .35 + ring * .7 + t * (ring === 1 ? -.12 : .08), ring * .28);
      radius = 5.1;
    } else if (id === 'geometry-torus-knot') {
      const u = (i % 108) * TAU / 108;
      const r = (53 + 22 * Math.cos(3 * u)) * 1.2;
      p = rotate([r * Math.cos(2 * u), r * Math.sin(2 * u), 26.4 * Math.sin(3 * u)],
        .35 + t * .14, .70 + .16 * Math.sin(t * .09), t * .045);
      radius = 5.0 + .8 * p[2] / 96;
    } else return null;
    return { x: p[0], y: p[1], radius, angle: 0, opacity: 1, shape: particle.shape };
  }
  return { EFFECTS, target };
});
