/* Dot-only optical studies shared with the firmware scene designs.
 * Every target keeps its particle's shape; the engine retains identity/color.
 * References and perceptual limits are documented in the preview notes.
 */
(function (host, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else host.SimCircleIllusions = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const GOLDEN = Math.PI * (3 - Math.sqrt(5));
  const mix = (a, b, x) => a + (b - a) * x;
  const study = (id, title, subtitle, description, count, extra = {}) => ({
    id, title, subtitle, description, count, group: 'illusions', previewOnly: false, ...extra
  });
  // A small architectural crop, not a field of miniature tiles: three large
  // Y junctions share diagonal rails, with vertical returns continuing beyond
  // the central open cube. The close spacing makes broad bands from the dots.
  const isoX = Math.sqrt(3) * 35;
  const weaveNodes = [[0, 0], [-isoX, -35], [isoX, -35], [0, 70], [0, -70],
    [-isoX, 35], [isoX, 35], [-88, -88 / Math.sqrt(3)], [88, -88 / Math.sqrt(3)],
    [-isoX, 78], [isoX, 78], [0, -99]];
  const weaveEdges = [[0, 1], [0, 2], [0, 3], [1, 4], [1, 7], [1, 5],
    [2, 4], [2, 8], [2, 6], [5, 3], [6, 3], [5, 9], [6, 10], [4, 11]];
  const weaveDots = weaveNodes.map(p => ({ x: p[0], y: p[1], radius: 7.8, angle: 0 }));
  for (const [from, to] of weaveEdges) {
    const a = weaveNodes[from], b = weaveNodes[to], dx = b[0] - a[0], dy = b[1] - a[1];
    const steps = Math.ceil(Math.hypot(dx, dy) / 12), angle = Math.atan2(dy, dx);
    for (let j = 1; j < steps; j++) weaveDots.push({
      x: mix(a[0], b[0], j / steps), y: mix(a[1], b[1], j / steps), radius: 7.8, angle
    });
    // A narrow parallel strip gives each upright a broad side surface while
    // preserving the actual palette color and current shape of every dot.
    if (Math.abs(dx) < .001) for (let j = 0; j < steps; j++) weaveDots.push({
      x: a[0] + 7.8, y: mix(a[1], b[1], (j + .5) / steps), radius: 7, angle
    });
  }
  const EFFECTS = [
    study('illusion-wheel', 'Sliding wheel', 'Straight paths, rolling circle',
      'Follow one dot: it only slides along a straight line. Look at all the dots together and a wheel seems to roll.', 48, { reveal: 'wheel' }),
    study('illusion-sphere', 'Two-way sphere', 'Which way is it turning?',
      'A transparent globe turns without a near or far side being marked. Let your eyes decide which direction it spins.', 72),
    study('illusion-cube', 'Reversible cube', 'Which face is in front?',
      'Equal dots trace every edge of a transparent cube as it slowly makes complete turns. Try seeing the opposite square as its front face.', 68),
    study('illusion-weave', 'Isometric weave', 'A flowing lattice of joined rails',
      'Traveling waves bend the interlocking rails while the whole weave gently rocks and breathes. The broad isometric junctions stay joined as the pattern flows.', weaveDots.length),
    study('illusion-pyramid', 'Spinning pyramid', 'One apex, four turning corners',
      'Equal dots trace the eight edges of a transparent square-based pyramid as it makes complete, continuous turns.', 61)
  ];

  // Unique cube corners and interior edge points avoid bright duplicate vertices.
  const cubeVertices = Array.from({ length: 8 }, (_, i) => [i & 1 ? 1 : -1, i & 2 ? 1 : -1, i & 4 ? 1 : -1]);
  const cubeEdges = [];
  for (let i = 0; i < 8; i++) for (let bit = 1; bit <= 4; bit *= 2) {
    if (!(i & bit)) cubeEdges.push([cubeVertices[i], cubeVertices[i | bit]]);
  }
  const pyramidVertices = [[0, -76, 0], [-60, 36, -60], [60, 36, -60], [60, 36, 60], [-60, 36, 60]];
  const pyramidEdges = [[1, 2], [2, 3], [3, 4], [4, 1], [0, 1], [0, 2], [0, 3], [0, 4]];

  function target(id, slot, t, particle) {
    const i = Math.max(0, Math.floor(slot));
    const shape = particle.shape;
    if (id === 'illusion-wheel') {
      // Anstis's local/global motion segmentation: all trajectories are lines,
      // while the ensemble lies on a rolling circle of radius 49 pixels.
      const theta = (i % 48) * Math.PI / 48;
      const travel = 98 * Math.cos(t * .45 - theta);
      return { x: travel * Math.cos(theta), y: travel * Math.sin(theta),
        radius: 5, angle: 0, opacity: 1, shape };
    }
    if (id === 'illusion-sphere') {
      // Orthographic projection of a rotating Fibonacci sphere. Neither depth
      // shading, dot size, nor draw order identifies the near hemisphere.
      const point = i % 72, y = -1 + 2 * (point + .5) / 72;
      const ring = Math.sqrt(1 - y * y), a = point * GOLDEN + t * .35;
      return { x: 88 * ring * Math.cos(a), y: 88 * y,
        radius: 5.8, angle: 0, opacity: 1, shape };
    }
    if (id === 'illusion-cube') {
      const point = i % 68;
      let p;
      if (point < 8) p = cubeVertices[point];
      else {
        const edge = cubeEdges[Math.floor((point - 8) / 5)], u = ((point - 8) % 5 + 1) / 6;
        p = edge[0].map((value, axis) => mix(value, edge[1][axis], u));
      }
      // A complete slow turn (about 45 seconds) retains orthographic ambiguity.
      const yaw = .58 + t * .14, pitch = .36;
      const x = p[0] * Math.cos(yaw) + p[2] * Math.sin(yaw);
      const z = -p[0] * Math.sin(yaw) + p[2] * Math.cos(yaw);
      const y = p[1] * Math.cos(pitch) - z * Math.sin(pitch);
      return { x: 44 * x, y: 44 * y, radius: 6, angle: 0, opacity: 1, shape };
    }
    if (id === 'illusion-weave') {
      const p = weaveDots[i % weaveDots.length], scale = .94 + .025 * Math.sin(t * .52);
      const roll = .12 * Math.sin(t * .35), c = Math.cos(roll), s = Math.sin(roll);
      const x = p.x * scale + 6 * Math.sin(t * .70 + p.y * .035);
      const y = p.y * scale + 4 * Math.sin(t * .53 + p.x * .035);
      return { x: x * c - y * s, y: x * s + y * c,
        radius: p.radius, angle: p.angle + roll, opacity: 1, shape };
    }
    if (id === 'illusion-pyramid') {
      const point = i % 61;
      let p;
      if (point < 5) p = pyramidVertices[point];
      else {
        const edge = pyramidEdges[Math.floor((point - 5) / 7)], u = ((point - 5) % 7 + 1) / 8;
        p = pyramidVertices[edge[0]].map((value, axis) => mix(value, pyramidVertices[edge[1]][axis], u));
      }
      const yaw = .5 + t * .28, pitch = .32;
      const x = p[0] * Math.cos(yaw) + p[2] * Math.sin(yaw);
      const z = -p[0] * Math.sin(yaw) + p[2] * Math.cos(yaw);
      const y = p[1] * Math.cos(pitch) - z * Math.sin(pitch);
      return { x, y, radius: 6.6, angle: 0, opacity: 1, shape };
    }
    return null;
  }
  return { EFFECTS, target };
});
