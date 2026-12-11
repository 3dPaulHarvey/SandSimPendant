/* Approved fish screensavers. Existing particles keep their palette,
 * shape and identity; only their target positions, sizes and opacity move. */
(function (host, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else host.SimCircleFish = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const TAU = Math.PI * 2;
  const mix = (a, b, u) => a + (b - a) * u;
  function path(vertices, count, closed = false, radius = 4.5, part = 'body') {
    const points = closed ? vertices.concat([vertices[0]]) : vertices;
    const lengths = [], total = points.slice(1).reduce((sum, p, i) => {
      const length = Math.hypot(p[0] - points[i][0], p[1] - points[i][1]);
      lengths.push(length); return sum + length;
    }, 0);
    return Array.from({ length: count }, (_, i) => {
      let distance = total * i / (closed ? count : count - 1), edge = 0;
      while (edge < lengths.length - 1 && distance > lengths[edge]) distance -= lengths[edge++];
      const u = lengths[edge] ? distance / lengths[edge] : 0;
      return { x: mix(points[edge][0], points[edge + 1][0], u),
        y: mix(points[edge][1], points[edge + 1][1], u), radius, part };
    });
  }
  // Sparse, chunky silhouettes retain every corner, including the snout,
  // forked tail and curled tail tip. Extra points split the longest spans.
  function cornerPath(vertices, count, closed, radius, part = 'body') {
    const points = closed ? vertices.concat([vertices[0]]) : vertices;
    const lengths = points.slice(1).map((p, i) => Math.hypot(p[0] - points[i][0], p[1] - points[i][1]));
    const steps = lengths.map(() => 1), segments = count - (closed ? 0 : 1);
    for (let used = steps.length; used < segments; used++) {
      let longest = 0;
      for (let i = 1; i < lengths.length; i++) if (lengths[i] / steps[i] > lengths[longest] / steps[longest]) longest = i;
      steps[longest]++;
    }
    const result = lengths.flatMap((_, edge) => Array.from({ length: steps[edge] }, (_, j) => ({
      x: mix(points[edge][0], points[edge + 1][0], j / steps[edge]),
      y: mix(points[edge][1], points[edge + 1][1], j / steps[edge]), radius, part
    })));
    if (!closed) result.push({ x: points[points.length - 1][0], y: points[points.length - 1][1], radius, part });
    return result;
  }
  const fishOutline = [[31,0],[20,-12],[0,-15],[-22,-5],[-38,-16],[-32,0],
    [-38,16],[-22,5],[0,15],[20,12]];
  // Keep the original outline and every corner, with fewer samples between
  // corners. Three full-size fish then fit the pendant's 120-dot capacity.
  const koiEdgeSteps = [3,3,4,3,3,3,3,4,3,3];
  const koiOutline = fishOutline.flatMap((a, edge) => {
    const b = fishOutline[(edge + 1) % fishOutline.length], steps = koiEdgeSteps[edge];
    return Array.from({ length: steps }, (_, j) => ({
      x: mix(a[0], b[0], j / steps), y: mix(a[1], b[1], j / steps), radius: 3.9, part: 'body'
    }));
  });
  const koi = koiOutline.concat(
    path([[-19,0],[0,0],[20,0]], 4, false, 3.5, 'spine'),
    [{ x: 20, y: -5, radius: 3.2, part: 'eye' }, { x: 20, y: 5, radius: 3.2, part: 'eye' }],
    [{ x: -2, y: -21, radius: 3.4, part: 'fin' }, { x: -2, y: 21, radius: 3.4, part: 'fin' }]);

  const mantaOutline = [[0,-40],[-12,-33],[-20,-22],[-48,-32],[-85,-25],[-69,0],
    [-36,22],[-16,33],[-7,42],[0,38],[7,42],[16,33],[36,22],[69,0],
    [85,-25],[48,-32],[20,-22],[12,-33]];
  const manta = path(mantaOutline, 56, true, 4.5).concat(
    path([[-10,-24],[-32,-5],[-68,-20]], 12, false, 4.1, 'wing'),
    path([[10,-24],[32,-5],[68,-20]], 12, false, 4.1, 'wing'),
    path([[0,38],[0,99]], 16, false, 3.8, 'tail'),
    [{ x: -7, y: -25, radius: 5.5, part: 'eye' }, { x: 7, y: -25, radius: 5.5, part: 'eye' }]);

  const seahorse = cornerPath([[7,-52],[38,-52],[38,-64],[23,-64],[15,-77],[0,-82],[-14,-76],
    [-19,-64],[-15,-48],[-25,-22],[-21,0],[-8,16],[5,19],[15,10],[18,-8],[10,-28],[5,-43]],
    32, true, 6.5).concat(
    cornerPath([[5,17],[8,43],[0,60],[-20,68],[-39,58],[-43,39],[-33,25],[-16,26],[-10,38],[-16,47],[-25,43]],
      18, false, 6.5, 'tail'),
    cornerPath([[-24,-19],[-42,-33],[-42,-3],[-22,5]], 6, false, 5.8, 'fin'),
    cornerPath([[-13,-58],[-15,-26],[-9,3],[5,17]], 6, false, 5.6, 'spine'),
    [{ x: 8, y: -64, radius: 7.0, part: 'eye' }]);

  const lantern = cornerPath([[60,4],[51,-22],[28,-38],[0,-36],[-28,-22],[-42,-7],[-71,-28],
    [-62,0],[-71,28],[-42,7],[-27,26],[0,38],[30,36],[51,25]], 30, true, 6.6).concat(
    Array.from({ length: 6 }, (_, i) => ({ x: 32 + 9 * Math.cos(i * TAU / 6),
      y: -10 + 9 * Math.sin(i * TAU / 6), radius: 3.9, part: 'eye' })),
    [{ x: 32, y: -10, radius: 4.5, part: 'eye' }],
    cornerPath([[-17,-31],[-5,-54],[16,-37]], 5, false, 5.8, 'fin'),
    cornerPath([[5,37],[0,57],[27,35]], 5, false, 5.8, 'fin'),
    cornerPath([[19,-24],[13,-10],[15,6],[24,21]], 4, false, 5.1, 'gill'),
    cornerPath([[38,-33],[42,-60],[32,-82],[10,-91],[-5,-82]], 8, false, 5.1, 'lure'),
    Array.from({ length: 5 }, (_, i) => ({ x: -5 + 7 * Math.cos(i * TAU / 5),
      y: -82 + 7 * Math.sin(i * TAU / 5), radius: 5.2, part: 'light' })),
    [{ x: -5, y: -82, radius: 6.0, part: 'light' }]);

  const study = (id, title, subtitle, description, count) => ({
    id, title, subtitle, description, count, group: 'fish', previewOnly: false
  });
  const EFFECTS = [
    study('fish-koi-triplet', 'Koi triplet', 'Three fish circling a quiet pond',
      'Three complete koi follow a slow circular current, evenly spaced around the pond. Each keeps its original size while its forked tail and little side fins paddle independently.', koi.length * 3),
    study('fish-manta-glide', 'Manta glide', 'Wide wings ripple through the water',
      'A broad manta ray flies in slow motion. Waves roll through its pointed wings while its long narrow tail trails behind.', manta.length),
    study('fish-seahorse-waltz', 'Seahorse waltz', 'A curled tail and a swaying little dancer',
      'A chunky, long-snouted seahorse made of fewer, bigger dots dances through the water. Its curled tail coils and releases while its back fin paddles.', seahorse.length),
    study('fish-lanternfish', 'Lanternfish', 'A tiny lantern in deep water',
      'A chunky deep-sea fish made of fewer, bigger dots swims beneath its swinging lure. Its forked tail sweeps, its fins paddle, and the little lamp slowly brightens.', lantern.length)
  ];

  function target(id, slot, t, particle) {
    const i = Math.max(0, Math.floor(slot));
    let x, y, radius, angle = 0, opacity = 1, cx = 0, cy = 0;
    if (id === 'fish-koi-triplet') {
      const which = Math.floor((i % (koi.length * 3)) / koi.length), p = koi[i % koi.length];
      const orbit = t * .14 + which * TAU / 3;
      x = p.x; y = p.y;
      const tail = Math.max(0, (15 - x) / 53);
      y += 5 * tail * tail * Math.sin(t * 1.25 - x * .095 + which * 1.6);
      if (p.part === 'fin') y *= .86 + .14 * Math.sin(t * 1.25 + which);
      angle = orbit + Math.PI * .5;
      cx = 52 * Math.cos(orbit); cy = 52 * Math.sin(orbit);
      radius = p.radius;
    } else if (id === 'fish-manta-glide') {
      const p = manta[i % manta.length];
      x = p.x * (.90 + .10 * Math.cos(t * .85));
      y = p.y + Math.abs(p.x) * .18 * Math.sin(t * .85 - Math.abs(p.x) * .021);
      if (p.part === 'tail') {
        const u = (p.y - 38) / 61;
        x += 10 * u * u * Math.sin(u * 3 - t);
      }
      angle = .11 * Math.sin(t * .22); cx = 4 * Math.sin(t * .20); cy = 4 * Math.sin(t * .31);
      radius = p.radius;
    } else if (id === 'fish-seahorse-waltz') {
      const p = seahorse[i % seahorse.length];
      x = p.x + 6 * Math.sin(t * .52 + p.y * .03); y = p.y;
      if (p.part === 'tail') {
        const curl = .86 + .14 * Math.sin(t * .85);
        x = -18 + (x + 18) * curl; y = 42 + (y - 42) * curl;
      }
      if (p.part === 'fin') x += 5 * Math.sin(t * 1.9 + p.y * .08);
      angle = -.10 + .24 * Math.sin(t * .31);
      cx = 2 + 10 * Math.sin(t * .27); cy = 14 * Math.sin(t * .43);
      radius = p.radius;
    } else if (id === 'fish-lanternfish') {
      const p = lantern[i % lantern.length];
      x = p.x; y = p.y;
      if (x < -39) y += 10 * Math.min(1, (-x - 39) / 32) * Math.sin(t * 1.7 + x * .06);
      if (p.part === 'fin') y += 5 * Math.sin(t * 1.5 + p.x * .07);
      if (p.part === 'lure' || p.part === 'light') x += 9 * Math.sin(t * .68) * Math.min(1, Math.max(0, (-p.y - 33) / 49));
      radius = p.radius;
      if (p.part === 'light') {
        const glow = .5 + .5 * Math.sin(t * .70);
        radius *= .90 + .15 * glow; opacity = .55 + .45 * glow;
      }
      angle = .18 * Math.sin(t * .36); cx = 12 * Math.sin(t * .29); cy = 9 * Math.sin(t * .37);
    } else return null;
    const c = Math.cos(angle), s = Math.sin(angle);
    return { x: cx + x * c - y * s, y: cy + x * s + y * c, radius,
      angle, opacity, shape: particle.shape };
  }
  return { EFFECTS, target };
});
