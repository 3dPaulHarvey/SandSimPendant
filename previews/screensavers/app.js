(function () {
  'use strict';
  const { Engine, EFFECTS } = window.ScreensaverLab;
  const $ = id => document.getElementById(id);
  const illusionEffects = EFFECTS.filter(effect => effect.group === 'illusions');
  const geometryEffects = EFFECTS.filter(effect => effect.group === 'geometry');
  const visualizerEffects = EFFECTS.filter(effect => effect.group === 'visualizers');
  const fishEffects = EFFECTS.filter(effect => effect.group === 'fish');
  const candidateCount = EFFECTS.filter(effect => effect.previewOnly).length;
  const deviceCount = EFFECTS.filter(effect => !effect.previewOnly).length;
  const initialRoute = location.hash;
  const initialIllusion = illusionEffects.find(effect => '#' + effect.id === initialRoute);
  const initialGeometry = geometryEffects.find(effect => '#' + effect.id === initialRoute);
  const initialVisualizer = visualizerEffects.find(effect => '#' + effect.id === initialRoute);
  const initialFish = fishEffects.find(effect => '#' + effect.id === initialRoute);
  $('mode-screensavers').querySelector('span').textContent = EFFECTS.length + ' motion studies';
  $('mode-illusions').querySelector('span').textContent = illusionEffects.length + ' optical studies';
  $('mode-geometry').querySelector('span').textContent = geometryEffects.length + ' on device';
  $('mode-visualizers').querySelector('span').textContent = visualizerEffects.length + ' on device';
  $('mode-fish').querySelector('span').textContent = fishEffects.length + ' on device';
  $('filter-all').querySelector('span').textContent = EFFECTS.length;
  $('filter-illusions').querySelector('span').textContent = illusionEffects.length;
  $('filter-geometry').querySelector('span').textContent = geometryEffects.length;
  $('filter-visualizers').querySelector('span').textContent = visualizerEffects.length;
  $('filter-fish').querySelector('span').textContent = fishEffects.length;
  $('gallery-note').textContent = deviceCount + ' device scenes' + (candidateCount ? ' + ' + candidateCount + ' experiments for review' : ' in the screensaver rotation');
  document.querySelector('.local-badge').replaceChildren(document.createElement('i'), document.createTextNode('Local preview · ' + deviceCount + ' device scenes' + (candidateCount ? ' + ' + candidateCount + ' candidates' : '')));
  const screen = $('screen');
  const ctx = screen.getContext('2d');
  const palettes = window.SIMCIRCLE_PALETTES;
  let palette = palettes.find(p => p.id === 'the-great-wave') || palettes[0];
  const engine = new Engine({ seed: 30617, count: 36, sizePolicy: 'mixed' });
  let mode = ['#screensavers', '#illusions', '#geometry', '#visualizers', '#fish'].includes(initialRoute) || initialIllusion || initialGeometry || initialVisualizer || initialFish ? 'screensavers' : 'fluid';
  let galleryFilter = initialRoute === '#fish' || initialFish ? 'fish' : initialRoute === '#visualizers' || initialVisualizer ? 'visualizers' : initialRoute === '#geometry' || initialGeometry ? 'geometry' : initialRoute === '#illusions' || initialIllusion ? 'illusions' : 'all';
  let revealTrick = false;
  let preset = 'mixed', overlay = 'off', selectedId = engine.particles[0].id;
  let paused = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let dragging = false, rearmAt = Infinity, lastTime = 0, cpuMs = 0;
  let lastUi = 0, lastThumb = 0, actualSize = false;
  const thumbnails = [];

  // The same unit outlines and corresponding rays as FluidShapes/FluidMorph.
  // Extra outline vertices are used only while two shapes are blending.
  const polygons = [null,
    [[0, -1], [.866025404, .5], [-.866025404, .5]],
    [[-.707106781, -.707106781], [.707106781, -.707106781], [.707106781, .707106781], [-.707106781, .707106781]],
    [[0, -1], [.293892626, -.404508497], [.951056516, -.309016994], [.475528258, .154508497], [.587785252, .809016994], [0, .5], [-.587785252, .809016994], [-.475528258, .154508497], [-.951056516, -.309016994], [-.293892626, -.404508497]]
  ];
  const rays = [[0,-1],[.309016994,-.951056516],[.587785252,-.809016994],[.707106781,-.707106781],[.852640164,-.522498565],[.951056516,-.309016994],[1,0],[.951056516,.309016994],[.866025404,.5],[.707106781,.707106781],[.587785252,.809016994],[.309016994,.951056516],[0,1],[-.309016994,.951056516],[-.587785252,.809016994],[-.707106781,.707106781],[-.866025404,.5],[-.951056516,.309016994],[-1,0],[-.951056516,-.309016994],[-.852640164,-.522498565],[-.707106781,-.707106781],[-.587785252,-.809016994],[-.309016994,-.951056516]];
  const cross = (a, b) => a[0] * b[1] - a[1] * b[0];
  const outlines = polygons.map(poly => rays.map(ray => {
    if (!poly) return ray;
    let distance = Infinity;
    poly.forEach((a, j) => {
      const b = poly[(j + 1) % poly.length], edge = [b[0] - a[0], b[1] - a[1]];
      const determinant = cross(ray, edge);
      if (Math.abs(determinant) < 1e-9) return;
      const r = cross(a, edge) / determinant, u = cross(a, ray) / determinant;
      if (r > 0 && u >= -1e-7 && u <= 1 + 1e-7) distance = Math.min(distance, r);
    });
    return [ray[0] * distance, ray[1] * distance];
  }));

  function drawParticle(context, particle, tint) {
    if (particle.opacity < .005) return;
    context.save();
    context.translate(particle.x, particle.y);
    context.rotate(particle.angle);
    context.scale(particle.radius, particle.radius);
    context.globalAlpha = particle.opacity;
    context.fillStyle = tint || palette.main[particle.color % palette.main.length].hex;
    const weights = particle.shapeWeights;
    const solid = weights ? weights.findIndex(w => w > .99999) : ['circle', 'triangle', 'square', 'star'].indexOf(particle.shape);
    context.beginPath();
    if (solid === 0) context.arc(0, 0, 1, 0, Math.PI * 2);
    else if (solid > 0) {
      polygons[solid].forEach((v, i) => i ? context.lineTo(v[0], v[1]) : context.moveTo(v[0], v[1]));
      context.closePath();
    } else {
      for (let i = 0; i < rays.length; i++) {
        let x = 0, y = 0;
        for (let j = 0; j < 4; j++) { x += outlines[j][i][0] * weights[j]; y += outlines[j][i][1] * weights[j]; }
        if (i) context.lineTo(x, y); else context.moveTo(x, y);
      }
      context.closePath();
    }
    context.fill();
    context.restore();
  }

  function draw(context, canvas, scene) {
    context.setTransform(1, 0, 0, 1, 0, 0);
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.setTransform(canvas.width / 240, 0, 0, canvas.height / 240, canvas.width / 2, canvas.height / 2);
    context.save();
    context.beginPath(); context.arc(0, 0, 118, 0, Math.PI * 2); context.clip();
    context.fillStyle = palette.backgrounds[0].hex;
    context.fillRect(-120, -120, 240, 240);
    // Paint distant dots first in the tunnel; never change their identity/order.
    const illusion = EFFECTS.find(effect => effect.id === scene.effect)?.group === 'illusions' && scene.state === 'saver';
    const geometry = EFFECTS.find(effect => effect.id === scene.effect)?.group === 'geometry' && scene.state === 'saver';
    const visualizer = EFFECTS.find(effect => effect.id === scene.effect)?.group === 'visualizers' && scene.state === 'saver';
    const fish = EFFECTS.find(effect => effect.id === scene.effect)?.group === 'fish' && scene.state === 'saver';
    const dots = scene.effect === 'tunnel' && scene.state === 'saver'
      ? scene.particles.slice().sort((a, b) => a.radius - b.radius) : scene.particles;
    const inspectScene = scene === engine && mode === 'fluid' && overlay !== 'off';
    let diagnostics = null, maxPressure = 0;
    if (inspectScene && overlay === 'pressure' && scene.fluidSolver) {
      diagnostics = scene.fluidSolver.diagnostics(scene.particles);
      maxPressure = Math.max(.01, ...diagnostics.map(item => Math.max(0, item.pressure + item.nearPressure)));
    }
    for (const particle of dots) {
      const diagnostic = diagnostics && diagnostics[scene.particles.indexOf(particle)];
      const compression = diagnostic ? Math.max(0, diagnostic.pressure + diagnostic.nearPressure) / maxPressure : 0;
      drawParticle(context, particle, diagnostic ? 'hsl(' + (190 - compression * 165) + ' 76% ' + (68 - compression * 10) + '%)' : null);
    }
    if (scene === engine && illusion && revealTrick) drawIllusionGuide(context, scene);
    if (inspectScene && scene.fluidSolver) drawInspection(context, scene);
    if (!inspectScene && !illusion && !geometry && !visualizer && !fish && scene.saverOverlayAlpha() > 0) {
      context.save(); context.lineWidth = .65; context.strokeStyle = '#f6f4e6';
      const fade = scene.saverOverlayAlpha();
      const ringCount = Math.min(4, scene.particles.length);
      for (let ring = 0; ring < ringCount; ring++) {
        const dot = scene.particles[Math.floor(ring * scene.particles.length / ringCount)];
        context.globalAlpha = fade * dot.opacity;
        context.beginPath(); context.arc(dot.x, dot.y, dot.radius * .5, 0, Math.PI * 2); context.stroke();
      }
      context.restore();
    }
    context.restore();
  }

  function drawIllusionGuide(context, scene) {
    const reveal = EFFECTS.find(effect => effect.id === scene.effect)?.reveal;
    context.save(); context.lineWidth = .8; context.strokeStyle = '#edf9c9'; context.globalAlpha = .9;
    if (reveal === 'wheel') {
      const dot = scene.particles.find(p => p._slot === 0);
      context.setLineDash([3, 3]);
      context.beginPath(); context.moveTo(-98, 0); context.lineTo(98, 0); context.stroke();
      context.setLineDash([]);
      if (dot) { context.beginPath(); context.arc(dot.x, dot.y, dot.radius + 2, 0, Math.PI * 2); context.stroke(); }
    }
    context.restore();
  }

  function selectedIndex() {
    const index = engine.particles.findIndex(p => p.id === selectedId);
    return index < 0 ? 0 : index;
  }

  function inspectionInfo(scene, index) {
    if (scene.physicsModel === 'contacts') {
      const physicalRadius = scene.particles[index].radius * .52;
      return { physicalRadius, wallLimit: scene.screenRadius - physicalRadius, neighbors: [] };
    }
    return scene.fluidSolver.inspect(scene.particles, index);
  }

  function drawInspection(context, scene) {
    const index = selectedIndex(), p = scene.particles[index];
    if (!p) return;
    const info = inspectionInfo(scene, index);
    context.save(); context.lineWidth = .65;
    if (overlay === 'sizes' || overlay === 'neighbors') {
      context.strokeStyle = '#edf7ff88';
      for (const dot of scene.particles) {
        context.beginPath(); context.arc(dot.x, dot.y, dot.radius * (scene.physicsModel === 'contacts' ? .52 : .5), 0, Math.PI * 2); context.stroke();
      }
    }
    if (overlay === 'neighbors') {
      context.strokeStyle = '#cbe89d9a'; context.lineWidth = .55;
      for (const neighbor of info.neighbors) {
        const other = scene.particles[neighbor];
        context.beginPath(); context.moveTo(p.x, p.y); context.lineTo(other.x, other.y); context.stroke();
      }
      context.setLineDash([2, 2]); context.strokeStyle = '#cbe89dbb';
      context.beginPath(); context.arc(p.x, p.y, info.supportRadius, 0, Math.PI * 2); context.stroke();
    } else if (overlay === 'sizes') {
      context.setLineDash([2, 3]); context.strokeStyle = '#d3e89d88';
      context.beginPath(); context.arc(0, 0, info.wallLimit, 0, Math.PI * 2); context.stroke();
    }
    context.setLineDash([]); context.strokeStyle = '#f9fbdd'; context.lineWidth = 1;
    context.beginPath(); context.arc(p.x, p.y, info.physicalRadius, 0, Math.PI * 2); context.stroke();
    context.restore();
  }

  function setMode(value, preserve = true) {
    if (value === 'fluid' && engine.state === 'saver') { preset = 'current'; $('fluid-preset').value = preset; }
    mode = value === 'screensavers' ? 'screensavers' : 'fluid';
    document.body.dataset.mode = mode;
    rearmAt = Infinity;
    if (mode === 'fluid') engine.wake();
    else if (engine.state !== 'saver') engine.setResting(true);
    if (!preserve && mode === 'fluid') loadPreset(preset);
    history.replaceState(null, '', mode === 'screensavers' && galleryFilter !== 'all' ? '#' + galleryFilter : '#' + mode);
    updateUi(); draw(ctx, screen, engine);
  }

  function loadPreset(value) {
    if (value === 'current') {
      preset = value; $('fluid-preset').value = value; setMode('fluid'); return;
    }
    preset = ['mixed', 'gaps', 'uniform'].includes(value) ? value : 'mixed';
    $('fluid-preset').value = preset;
    engine.reset(preset === 'gaps' ? 42 : 36).setSizePolicy('mixed');
    $('size-policy').value = 'mixed';
    engine.setGravity(0, 1);
    const sizes = [4, 6, 8, 12, 17, 20];
    const common = Math.sqrt(sizes.reduce((sum, r) => sum + r * r, 0) / sizes.length);
    engine.particles.forEach((p, i) => {
      p.radius = preset === 'uniform' ? common : sizes[i % sizes.length];
      p.shape = i === engine.particles.length - 1 ? 'star' : 'circle';
      p.shapeWeights = p.shape === 'star' ? [0, 0, 0, 1] : [1, 0, 0, 0];
      p.color = i % 5;
      if (preset === 'gaps') {
        const large = i < 12, j = large ? i : i - 12;
        p.radius = large ? 18 : 4.5 + (j % 3);
        p.x = (j % 6 - 2.5) * (large ? 28 : 13);
        p.y = large ? 35 + Math.floor(j / 6) * 24 : -78 + Math.floor(j / 6) * 13;
      }
    });
    selectedId = engine.particles[preset === 'gaps' ? 2 : 5].id;
    mode = 'fluid'; document.body.dataset.mode = mode;
    history.replaceState(null, '', '#fluid'); rearmAt = Infinity;
    updateUi(); draw(ctx, screen, engine);
  }

  function updateUi() {
    const effect = EFFECTS.find(item => item.id === engine.effect);
    const saver = engine.state === 'saver';
    const fluidMode = mode === 'fluid';
    const illusion = !fluidMode && effect.group === 'illusions';
    const geometry = !fluidMode && effect.group === 'geometry';
    const visualizer = !fluidMode && effect.group === 'visualizers';
    const fish = !fluidMode && effect.group === 'fish';
    const candidate = !fluidMode && !!effect.previewOnly;
    if (!saver) revealTrick = false;
    const label = paused ? 'Paused' : saver ? 'Screensaver' : engine.state === 'resting' ? 'Rest check' : fluidMode ? 'Mixed-size fluid' : 'Fluid play';
    $('state-label').replaceChildren(Object.assign(document.createElement('i'), {}), document.createTextNode(label));
    $('stage-caption').textContent = paused ? 'Paused. Resume whenever you’re ready.' : saver
      ? 'This scene keeps looping. Drag to wake.'
      : engine.state === 'resting' ? 'Random scene in ' + Math.max(0, 3 - engine.restProgress * 3).toFixed(1) + ' seconds of stillness.'
      : fluidMode ? 'Drag to tilt. Fluid lab stays awake.' : 'Tilt to play. Set down to start the rest check.';
    const titles = { mixed: 'Different sizes, together', gaps: 'Finding a way through', uniform: 'One size, same area', current: 'Current dots, in motion' };
    const descriptions = { mixed: 'Small and large dots share a fluid. Watch their spacing, pressure, and wall contact as they settle.', gaps: 'Small dots pour into a bed of larger dots. Tilt or stir to see them exchange neighbors.', uniform: 'The same number of dots and total circular area, with one common radius. Compare how the pile flows.', current: 'The dots already on screen continue into fluid play without resetting. Choose below whether their sizes stay varied or blend.' };
    $('effect-name').textContent = fluidMode ? titles[preset] : effect.title;
    $('effect-number').textContent = fluidMode ? 'FLUID STUDY' : String(EFFECTS.indexOf(effect) + 1).padStart(2, '0') + ' / ' + String(EFFECTS.length).padStart(2, '0');
    $('effect-description').textContent = fluidMode ? descriptions[preset] : effect.description;
    $('intro-eyebrow').textContent = fluidMode ? 'SMALL DOTS. LARGE DOTS. ONE FLUID.' : illusion ? 'OPTICAL ILLUSIONS · LOCAL PREVIEW' : 'THE PENDANT, AT REST';
    $('intro-title').innerHTML = fluidMode ? 'Room to flow<span>.</span>' : illusion ? 'Seeing things<span>.</span>' : 'After hours<span>.</span>';
    $('intro-copy').innerHTML = fluidMode ? 'Explore how different sizes move together.<br>Tilt, stir, and look beneath the surface.' : illusion ? 'Simple dots. Unexpected depth and motion.<br>Look closely, then let your eyes wander.' : 'Set it down. Let the dots wander.<br>Pick it up, and the world becomes fluid again.';
    $('mode-fluid').setAttribute('aria-pressed', String(fluidMode));
    $('mode-screensavers').setAttribute('aria-pressed', String(!fluidMode && galleryFilter === 'all'));
    $('mode-illusions').setAttribute('aria-pressed', String(!fluidMode && galleryFilter === 'illusions'));
    $('mode-geometry').setAttribute('aria-pressed', String(!fluidMode && galleryFilter === 'geometry'));
    $('mode-visualizers').setAttribute('aria-pressed', String(!fluidMode && galleryFilter === 'visualizers'));
    $('mode-fish').setAttribute('aria-pressed', String(!fluidMode && galleryFilter === 'fish'));
    $('preview-status').hidden = !illusion && !geometry && !visualizer && !fish;
    $('preview-status').querySelector('span').textContent = candidate ? 'Preview only · awaiting selection' : geometry || visualizer || fish ? 'Selected for the device' : 'Local preview';
    $('preview-status').querySelector('p').textContent = candidate
      ? 'One of ' + candidateCount + ' fish experiments for review. This design is not on the ESP32; compare the motion at actual size before choosing.'
      : geometry ? 'One of the ' + deviceCount + ' device screensavers. Gyroscope and Torus knot are now 20% larger, with their current shapes and colors preserved.'
      : visualizer ? 'One of the ' + deviceCount + ' device screensavers. These four selected visualizers are included in the pendant rotation, preserving the current palette and shapes.'
      : fish ? 'One of the ' + deviceCount + ' device screensavers. These four selected fish scenes join the pendant rotation. Koi triplet keeps three full-size fish swimming together.'
      : 'One of ' + illusionEffects.length + ' optical studies in the ' + deviceCount + '-scene firmware design. This local preview matches the scene geometry and dot sizes.';
    $('preview-status').dataset.kind = candidate ? 'candidate' : 'device';
    document.body.dataset.previewGroup = fish ? 'fish' : visualizer ? 'visualizers' : geometry ? 'geometry' : illusion ? 'illusions' : 'motion';
    if (geometry) {
      $('intro-eyebrow').textContent = 'SELECTED GEOMETRIC SCREENSAVERS';
      $('intro-title').innerHTML = 'Shapes in motion<span>.</span>';
      $('intro-copy').innerHTML = 'Two favorites, a little closer.<br>Now part of the pendant’s screensaver rotation.';
    } else if (visualizer) {
      $('intro-eyebrow').textContent = 'FOUR SELECTED VISUALIZERS';
      $('intro-title').innerHTML = 'Let it get strange<span>.</span>';
      $('intro-copy').innerHTML = 'Four favorites made of dots.<br>Now part of the pendant screensaver rotation.';
    } else if (fish) {
      $('intro-eyebrow').textContent = 'FOUR SELECTED FISH SCREENSAVERS';
      $('intro-title').innerHTML = 'A little ocean<span>.</span>';
      $('intro-copy').innerHTML = 'Fins, currents, and curious creatures.<br>Now part of the pendant screensaver rotation.';
    }
    $('illusion-controls').hidden = !illusion || !saver || !effect.reveal;
    $('reveal-trick').disabled = engine._saverTime < 1.2;
    $('reveal-trick').setAttribute('aria-pressed', String(revealTrick));
    $('reveal-trick').textContent = revealTrick ? 'Hide the guides' : 'Reveal the trick';
    $('trick-explanation').hidden = !revealTrick;
    $('trick-explanation').textContent = 'The outlined dot only slides along the dashed diameter. Every dot follows a fixed line; together they suggest a rolling wheel.';
    $('gesture-hint').textContent = fluidMode ? 'Drag the pendant to tilt. Fluid lab keeps playing until you switch modes.' : 'Three seconds of rest chooses a random scene. It loops until you wake the fluid. Cards preview a scene directly.';
    if (candidate) $('gesture-hint').textContent = 'Cards preview each experiment. Pause or use Actual 240px size to compare. Set down chooses from the ' + deviceCount + ' device scenes.';
    $('size-label').textContent = fluidMode ? 'Size behavior' : 'When you pick it up';
    $('size-help').textContent = engine.sizePolicy === 'average' ? 'Sizes blend over 0.45s while fluid motion continues. Reload a scene to restore its variety.' : 'Keep each dot’s radius throughout fluid play and on wake.';
    $('new-dots').textContent = fluidMode ? preset === 'current' ? 'New mixed pour' : 'Reload scene' : 'New handful';
    $('dot-count').textContent = engine.particles.length;
    const radii = engine.particles.map(p => p.radius);
    $('rest-value').textContent = fluidMode ? Math.min(...radii).toFixed(1) + '–' + Math.max(...radii).toFixed(1) : saver ? 'Resting' : (engine.restProgress * 3).toFixed(1) + ' / 3s';
    $('middle-metric-label').textContent = fluidMode ? 'visual radius · px' : 'stillness check';
    $('rest-fill').style.width = engine.restProgress * 100 + '%';
    document.querySelector('.rest-track').setAttribute('aria-valuenow', (engine.restProgress * 3).toFixed(2));
    $('frame-cost').textContent = cpuMs ? cpuMs.toFixed(2) : '—';
    $('pause').textContent = paused ? 'Resume' : 'Pause';
    const direction = fluidMode ? engine.gravity : engine.down;
    $('down-marker').querySelector('span').style.transform = 'rotate(' + (Math.atan2(direction.y, direction.x) - Math.PI / 2) + 'rad)';
    $('down-marker').querySelector('small').textContent = fluidMode ? Math.hypot(direction.x, direction.y) < .01 ? 'zero tilt' : 'tilt direction' : saver ? 'captured down' : 'down captured on rest';
    $('inspection').hidden = !fluidMode || overlay === 'off';
    $('pressure').disabled = engine.physicsModel === 'contacts';
    $('solver-note').textContent = engine.physicsModel === 'contacts'
      ? 'Earlier lightweight contact model: no fluid pressure, different gravity and damping. Device performance is not measured here.'
      : 'Browser fluid prototype based on the firmware’s pressure model. Device performance is not measured here.';
    $('pressure-value').textContent = Number($('pressure').value).toFixed(1) + '×';
    $('overlay').querySelector('[value="neighbors"]').disabled = engine.physicsModel === 'contacts';
    $('overlay').querySelector('[value="pressure"]').disabled = engine.physicsModel === 'contacts';
    $('overlay-help').textContent = overlay === 'sizes'
      ? engine.physicsModel === 'contacts' ? 'Outlines show the earlier model’s collision radius: 52% of the visible radius. Hover to inspect wall clearance.' : 'Outlines show collision bodies, half the visible radius. Hover over a dot to see its wall clearance.'
      : overlay === 'neighbors' ? 'Hover over a dot to follow its neighbors. Pair ranges grow with the two physical radii.'
      : overlay === 'pressure' ? 'Warm shows a stronger compression response: base plus near pressure. Each push also depends on neighbor distance.'
      : 'Every size has its own spacing, wall limit, and interaction range.';
    if (fluidMode && overlay !== 'off' && engine.fluidSolver) {
      const p = engine.particles[selectedIndex()], info = inspectionInfo(engine, selectedIndex());
      $('inspection-title').textContent = overlay === 'sizes' ? 'Collision circles · dot ' + p.id : overlay === 'neighbors' ? info.neighbors.length + ' neighbors · dot ' + p.id : 'Compression response · cool to warm';
      $('inspection-text').textContent = overlay === 'sizes'
        ? 'Drawn radius ' + p.radius.toFixed(1) + 'px · physical ' + info.physicalRadius.toFixed(1) + 'px. Dashed ring: this dot’s center limit at the wall.'
        : overlay === 'neighbors' ? 'Lines show valid interacting pairs. Dashed ring shows the largest possible reach; each neighbor has its own pair range.'
        : 'Base + near pressure, scaled to this scene. Warm dots have a stronger compression response; pair distance also affects the force.';
    }
    document.querySelectorAll('.effect-card').forEach(card => card.setAttribute('aria-pressed', String(card.dataset.effect === engine.effect)));
  }

  function chooseEffect(id) {
    const effect = EFFECTS.find(item => item.id === id);
    if (!effect) return;
    mode = 'screensavers'; document.body.dataset.mode = mode; history.replaceState(null, '', ['illusions', 'geometry', 'visualizers', 'fish'].includes(effect.group) ? '#' + effect.id : '#screensavers');
    revealTrick = false;
    engine.setEffect(id).forceSaver();
    rearmAt = Infinity;
    updateUi(); draw(ctx, screen, engine);
  }

  function setGalleryFilter(value) {
    galleryFilter = ['illusions', 'geometry', 'visualizers', 'fish'].includes(value) ? value : 'all';
    $('filter-all').setAttribute('aria-pressed', String(galleryFilter === 'all'));
    $('filter-illusions').setAttribute('aria-pressed', String(galleryFilter === 'illusions'));
    $('filter-geometry').setAttribute('aria-pressed', String(galleryFilter === 'geometry'));
    $('filter-visualizers').setAttribute('aria-pressed', String(galleryFilter === 'visualizers'));
    $('filter-fish').setAttribute('aria-pressed', String(galleryFilter === 'fish'));
    document.querySelector('.collection').dataset.filter = galleryFilter;
    document.querySelectorAll('.effect-card').forEach(card => {
      card.hidden = galleryFilter !== 'all' && card.dataset.group !== galleryFilter;
    });
    document.querySelector('.collection-heading h3').textContent = galleryFilter === 'illusions'
      ? illusionEffects.length + ' optical studies' : galleryFilter === 'geometry' ? geometryEffects.length + ' geometric screensavers' : galleryFilter === 'visualizers' ? visualizerEffects.length + ' selected visualizers' : galleryFilter === 'fish' ? fishEffects.length + ' selected fish screensavers' : EFFECTS.length + ' motion studies';
    document.querySelector('.collection-heading p').textContent = galleryFilter === 'illusions'
      ? 'Explore the firmware designs at 240px.' : galleryFilter === 'geometry' ? 'Selected for the device. Enlarged by 20%.' : galleryFilter === 'visualizers' ? 'Selected for the device. Four worlds made of dots.' : galleryFilter === 'fish' ? 'Selected for the device. Four underwater scenes.' : 'Click to preview. Rest chooses from the ' + deviceCount + ' device scenes.';
    updateUi();
  }

  function openIllusions(id) {
    setGalleryFilter('illusions');
    const effect = illusionEffects.find(item => item.id === id) || illusionEffects[0];
    if (effect) chooseEffect(effect.id);
    if (!id) history.replaceState(null, '', '#illusions');
  }

  function openGeometry(id) {
    setGalleryFilter('geometry');
    const effect = geometryEffects.find(item => item.id === id) || geometryEffects[0];
    if (effect) chooseEffect(effect.id);
    if (!id) history.replaceState(null, '', '#geometry');
  }

  function openVisualizers(id) {
    setGalleryFilter('visualizers');
    const effect = visualizerEffects.find(item => item.id === id) || visualizerEffects[0];
    if (effect) chooseEffect(effect.id);
    if (!id) history.replaceState(null, '', '#visualizers');
  }

  function openFish(id) {
    setGalleryFilter('fish');
    const effect = fishEffects.find(item => item.id === id) || fishEffects[0];
    if (effect) chooseEffect(effect.id);
    if (!id) history.replaceState(null, '', '#fish');
  }

  EFFECTS.forEach((effect, index) => {
    const button = document.createElement('button');
    button.type = 'button'; button.className = 'effect-card'; button.dataset.effect = effect.id;
    button.dataset.group = effect.group || 'device';
    button.dataset.previewOnly = String(!!effect.previewOnly);
    button.setAttribute('aria-label', effect.title + '. ' + (effect.previewOnly ? 'Preview only, awaiting selection. ' : '') + effect.description);
    const top = document.createElement('div'); top.className = 'card-top';
    const number = document.createElement('span'); number.textContent = String(index + 1).padStart(2, '0');
    const active = document.createElement('span'); active.textContent = '●'; top.append(number, active);
    const canvas = document.createElement('canvas'); canvas.width = canvas.height = 240; canvas.setAttribute('aria-hidden', 'true');
    const title = document.createElement('strong'); title.textContent = effect.title;
    const subtitle = document.createElement('small'); subtitle.textContent = effect.subtitle;
    button.append(top, canvas, title, subtitle);
    if (effect.group === 'illusions') {
      const badge = document.createElement('span'); badge.className = 'card-preview-badge'; badge.textContent = 'Optical study'; button.append(badge);
    } else if (effect.previewOnly) {
      const badge = document.createElement('span'); badge.className = 'card-preview-badge'; badge.textContent = 'Preview only'; button.append(badge);
    }
    button.addEventListener('click', () => chooseEffect(effect.id));
    $('effect-grid').append(button);
    const scene = new Engine({ seed: 30617, count: effect.count || 28, effect: effect.id });
    if (!['illusions', 'geometry', 'visualizers', 'fish'].includes(effect.group)) {
      scene.setResting(true);
      for (let i = 0; i < 30; i++) scene.step(.1);
    }
    // Timed rest chooses randomly; thumbnails are explicit previews instead.
    scene.setEffect(effect.id).forceSaver();
    for (let i = 0; i < 150; i++) scene.step(.1);
    thumbnails.push({ scene, canvas, context: canvas.getContext('2d') });
  });

  function renderThumbnails(dt = 0) {
    for (const thumb of thumbnails) {
      if (dt) thumb.scene.step(dt);
      draw(thumb.context, thumb.canvas, thumb.scene);
    }
  }

  for (const item of palettes) {
    const option = document.createElement('option'); option.value = item.id; option.textContent = item.name;
    $('palette').append(option);
  }
  $('palette').value = palette.id;
  function applyPalette() {
    palette = palettes.find(p => p.id === $('palette').value);
    $('swatches').replaceChildren(...palette.main.map(color => {
      const swatch = document.createElement('i'); swatch.style.backgroundColor = color.hex; return swatch;
    }));
    draw(ctx, screen, engine); renderThumbnails();
  }
  $('palette').addEventListener('change', applyPalette);
  $('mode-fluid').addEventListener('click', () => setMode('fluid'));
  $('mode-screensavers').addEventListener('click', () => { setGalleryFilter('all'); setMode('screensavers'); });
  $('mode-illusions').addEventListener('click', () => openIllusions());
  $('mode-geometry').addEventListener('click', () => openGeometry());
  $('mode-visualizers').addEventListener('click', () => openVisualizers());
  $('mode-fish').addEventListener('click', () => openFish());
  $('filter-all').addEventListener('click', () => setGalleryFilter('all'));
  $('filter-illusions').addEventListener('click', () => setGalleryFilter('illusions'));
  $('filter-geometry').addEventListener('click', () => setGalleryFilter('geometry'));
  $('filter-visualizers').addEventListener('click', () => setGalleryFilter('visualizers'));
  $('filter-fish').addEventListener('click', () => setGalleryFilter('fish'));
  $('reveal-trick').addEventListener('click', () => { revealTrick = !revealTrick; updateUi(); draw(ctx, screen, engine); });
  $('fluid-preset').addEventListener('change', () => loadPreset($('fluid-preset').value));
  $('use-current').addEventListener('click', () => setMode('fluid'));
  $('physics-model').addEventListener('change', () => {
    engine.setPhysicsModel($('physics-model').value);
    if (engine.physicsModel === 'contacts' && (overlay === 'pressure' || overlay === 'neighbors')) {
      overlay = 'sizes'; $('overlay').value = overlay;
    }
    updateUi(); draw(ctx, screen, engine);
  });
  $('pressure').addEventListener('input', () => {
    engine.fluidSolver.pressureScale = Number($('pressure').value);
    updateUi(); draw(ctx, screen, engine);
  });
  $('overlay').addEventListener('change', () => {
    overlay = $('overlay').value;
    updateUi(); draw(ctx, screen, engine);
  });
  $('next-dot').addEventListener('click', () => {
    selectedId = engine.particles[(selectedIndex() + 1) % engine.particles.length].id;
    updateUi(); draw(ctx, screen, engine);
  });
  document.querySelectorAll('[data-gravity]').forEach(button => button.addEventListener('click', () => {
    engine.wake().setGravity(...button.dataset.gravity.split(',').map(Number));
    rearmAt = mode === 'fluid' ? Infinity : engine.time + 1;
    updateUi(); draw(ctx, screen, engine);
  }));
  $('stir').addEventListener('click', () => {
    engine.wake(); rearmAt = Infinity;
    for (const p of engine.particles) {
      const radius = Math.max(18, Math.hypot(p.x, p.y));
      p.vx += -p.y / radius * 220;
      p.vy += p.x / radius * 220 - 70;
    }
    updateUi();
  });
  $('size-policy').addEventListener('change', () => {
    engine.setSizePolicy($('size-policy').value);
    if (mode === 'fluid' && engine.sizePolicy === 'average') engine.forceSaver().wake();
    updateUi();
  });
  $('set-down').addEventListener('click', () => { rearmAt = Infinity; engine.setResting(true); updateUi(); });
  function pickUp() {
    engine.wake(); rearmAt = mode === 'fluid' ? Infinity : engine.time + 1; updateUi(); draw(ctx, screen, engine);
  }
  $('pick-up').addEventListener('click', pickUp);
  $('skip-rest').addEventListener('click', () => { engine.forceSaver(); rearmAt = Infinity; updateUi(); });
  $('pause').addEventListener('click', () => { paused = !paused; lastTime = 0; updateUi(); });
  $('new-dots').addEventListener('click', () => {
    if (mode === 'fluid') loadPreset(preset === 'current' ? 'mixed' : preset);
    else { engine.reset(28).setResting(true); rearmAt = Infinity; updateUi(); draw(ctx, screen, engine); }
  });
  $('actual-size').addEventListener('click', () => {
    actualSize = !actualSize;
    $('pendant').classList.toggle('actual', actualSize);
    screen.width = screen.height = actualSize ? 240 : 720;
    $('actual-size').setAttribute('aria-pressed', String(actualSize));
    $('actual-size').textContent = actualSize ? 'Enlarge preview ↗' : 'Actual 240px size ↗';
    draw(ctx, screen, engine);
  });
  function pointerTilt(event) {
    const rect = screen.getBoundingClientRect();
    engine.setGravity((event.clientX - rect.left - rect.width / 2) / (rect.width * .36), (event.clientY - rect.top - rect.height / 2) / (rect.height * .36));
  }
  screen.addEventListener('pointerdown', event => {
    dragging = true; rearmAt = Infinity; engine.wake(); screen.setPointerCapture(event.pointerId); pointerTilt(event); updateUi();
  });
  screen.addEventListener('pointermove', event => {
    if (dragging) pointerTilt(event);
    else if (mode === 'fluid' && overlay !== 'off') {
      const rect = screen.getBoundingClientRect();
      const x = (event.clientX - rect.left) / rect.width * 240 - 120;
      const y = (event.clientY - rect.top) / rect.height * 240 - 120;
      let nearest = Infinity;
      for (const p of engine.particles) {
        const distance = Math.hypot(p.x - x, p.y - y);
        if (distance < nearest) { nearest = distance; selectedId = p.id; }
      }
      if (paused) { updateUi(); draw(ctx, screen, engine); }
    }
  });
  function release() { if (dragging) { dragging = false; if (mode === 'screensavers') engine.setResting(true); updateUi(); } }
  screen.addEventListener('pointerup', release); screen.addEventListener('pointercancel', release); screen.addEventListener('lostpointercapture', release);
  screen.addEventListener('keydown', event => {
    const directions = { ArrowUp: [0, -1], ArrowRight: [1, 0], ArrowDown: [0, 1], ArrowLeft: [-1, 0] };
    if (directions[event.key]) {
      event.preventDefault(); engine.wake().setGravity(...directions[event.key]); rearmAt = mode === 'fluid' ? Infinity : engine.time + 1;
    } else if (event.code === 'Space') { event.preventDefault(); pickUp(); }
  });
  document.addEventListener('visibilitychange', () => { lastTime = 0; });
  window.addEventListener('hashchange', () => {
    const linkedIllusion = illusionEffects.find(effect => '#' + effect.id === location.hash);
    const linkedGeometry = geometryEffects.find(effect => '#' + effect.id === location.hash);
    const linkedVisualizer = visualizerEffects.find(effect => '#' + effect.id === location.hash);
    const linkedFish = fishEffects.find(effect => '#' + effect.id === location.hash);
    if (location.hash === '#illusions') openIllusions();
    else if (linkedIllusion) openIllusions(linkedIllusion.id);
    else if (location.hash === '#geometry') openGeometry();
    else if (linkedGeometry) openGeometry(linkedGeometry.id);
    else if (location.hash === '#visualizers') openVisualizers();
    else if (linkedVisualizer) openVisualizers(linkedVisualizer.id);
    else if (location.hash === '#fish') openFish();
    else if (linkedFish) openFish(linkedFish.id);
    else if (location.hash === '#screensavers') { setGalleryFilter('all'); setMode('screensavers'); }
    else if (location.hash === '#fluid') setMode('fluid');
  });

  function frame(now) {
    const dt = lastTime ? Math.min(.05, (now - lastTime) / 1000) : 0;
    lastTime = now;
    if (!document.hidden && !paused) {
      const start = performance.now();
      if (mode === 'screensavers' && !dragging && engine.time >= rearmAt) { engine.setResting(true); rearmAt = Infinity; }
      engine.step(dt);
      draw(ctx, screen, engine);
      cpuMs += ((performance.now() - start) - cpuMs) * .045;
      if (now - lastThumb >= 100) { renderThumbnails(.1); lastThumb = now; }
    }
    if (now - lastUi >= 100) { updateUi(); lastUi = now; }
    requestAnimationFrame(frame);
  }
  if (mode === 'fluid') loadPreset('mixed');
  else if (initialRoute === '#illusions') openIllusions();
  else if (initialIllusion) openIllusions(initialIllusion.id);
  else if (initialRoute === '#geometry') openGeometry();
  else if (initialGeometry) openGeometry(initialGeometry.id);
  else if (initialRoute === '#visualizers') openVisualizers();
  else if (initialVisualizer) openVisualizers(initialVisualizer.id);
  else if (initialRoute === '#fish') openFish();
  else if (initialFish) openFish(initialFish.id);
  else { document.body.dataset.mode = mode; engine.reset(28).setResting(true); }
  setGalleryFilter(galleryFilter);
  applyPalette(); updateUi();
  window.previewLab = { engine, chooseEffect, setMode, loadPreset, setGalleryFilter, openIllusions, openGeometry, openVisualizers, openFish, get mode() { return mode; }, get galleryFilter() { return galleryFilter; }, draw: () => draw(ctx, screen, engine), advanceThumbnails: renderThumbnails };
  requestAnimationFrame(frame);
})();
