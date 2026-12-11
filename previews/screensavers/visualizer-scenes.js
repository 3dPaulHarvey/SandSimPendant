/* Approved dot visualizers shared with the pendant screensaver catalog. */
(function (host, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else host.SimCircleVisualizers = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const TAU = Math.PI * 2;
  const study = (id, title, subtitle, description, count) => ({
    id, title, subtitle, description, count, group: 'visualizers', previewOnly: false
  });
  const EFFECTS = [
    study('visualizer-jellyfish', 'Jellyfish rainbow', 'A creature made of imaginary sound',
      'A soft bell pulses above six wandering tendrils. Waves travel down its body as the whole creature drifts and sways.', 108),
    study('visualizer-magnetic-storm', 'Magnetic storm', 'Fields that braid and unravel',
      'Seven charged filaments bend between two wandering poles, twist past one another, and roll together through the dark.', 112),
    study('visualizer-liquid-mirror', 'Liquid mirror', 'A living, breathing inkblot',
      'Paired currents form a symmetrical liquid creature. Its outline stretches and folds while ripples pass through its interior.', 120),
    study('visualizer-supernova', 'Supernova bloom', 'A starburst with a strange heartbeat',
      'Ten curling jets carry luminous pulses from the center to the rim, opening and folding into a restless cosmic flower.', 120)
  ];

  function target(id, slot, t, particle) {
    const i = Math.max(0, Math.floor(slot));
    let x, y, radius = 4.8, opacity = 1, roll = 0;
    if (id === 'visualizer-jellyfish') {
      const pulse = .92 + .08 * Math.sin(t * .85);
      if (i % 108 < 36) {
        const shell = Math.floor((i % 108) / 12), u = (i % 12) * Math.PI / 11;
        const r = (70 - shell * 13) * pulse;
        x = Math.cos(u) * r;
        y = -19 - Math.sin(u) * r * .67 + shell * 4;
        radius = 5.1 - shell * .35;
      } else {
        const n = (i % 108) - 36, tendril = Math.floor(n / 12), u = ((n % 12) + .5) / 12;
        x = (tendril - 2.5) * 18 * pulse + Math.sin(u * 8 - t * .9 + tendril * .65) * 15 * u;
        y = -12 + 94 * u + Math.cos(t * .85) * 3 * u;
        radius = 5.3 - 1.3 * u;
      }
      y += 5 * Math.sin(t * .31);
      roll = .17 * Math.sin(t * .19);
    } else if (id === 'visualizer-magnetic-storm') {
      const line = Math.floor((i % 112) / 16), u = ((i % 16) + .5) / 16;
      const envelope = Math.sin(Math.PI * u);
      x = (2 * u - 1) * 86;
      y = envelope * ((line - 3) * 21 + 15 * Math.sin(t * .43 + u * TAU + line * .9));
      y += 9 * Math.sin(t * .26) * (2 * u - 1);
      radius = 4.1 + .8 * Math.pow(.5 + .5 * Math.sin(u * TAU - t * 1.1 + line), 2);
      roll = t * .14 + .20 * Math.sin(t * .22);
    } else if (id === 'visualizer-liquid-mirror') {
      const pair = Math.floor((i % 120) / 2), side = i % 2 ? 1 : -1;
      const layer = Math.floor(pair / 12), u = ((pair % 12) + .5) / 12;
      const envelope = Math.sin(Math.PI * u);
      x = side * (5 + envelope * (18 + layer * 16 + 10 * Math.sin(4 * Math.PI * u + t * .65 + layer * .55)));
      y = -90 + 180 * u + 4 * Math.sin(t * .42 + u * TAU);
      radius = 4.0 + .8 * (.5 + .5 * Math.sin(t * .65 - u * 5 + layer));
      roll = .10 * Math.sin(t * .17);
    } else if (id === 'visualizer-supernova') {
      const arm = Math.floor((i % 120) / 12), u = ((i % 12) + .5) / 12;
      const pulse = .5 + .5 * Math.sin(t * 1.2 - u * TAU + arm * .4);
      const r = 11 + 91 * u + 5 * Math.sin(t * .9 - u * TAU);
      const a = arm * TAU / 10 + t * .08 + .7 * Math.sin(t * .27 + u * 2.3) * u;
      x = Math.cos(a) * r;
      y = Math.sin(a) * r;
      radius = 3.1 + 2 * pulse * pulse;
      opacity = .48 + .52 * pulse;
    } else return null;
    const c = Math.cos(roll), s = Math.sin(roll);
    return { x: x * c - y * s, y: x * s + y * c, radius,
      angle: roll, opacity, shape: particle.shape };
  }
  return { EFFECTS, target };
});
