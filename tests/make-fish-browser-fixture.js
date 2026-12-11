'use strict';
// Independent browser target fixture consumed by fish_screensaver_test.cpp.
const fs = require('fs');
const fish = require('../previews/screensavers/fish-scenes.js');
const ids = ['fish-koi-triplet','fish-manta-glide','fish-seahorse-waltz','fish-lanternfish'];
const rates = [[.14,1.25],[.85,1,.22,.20,.31],[.52,.85,1.9,.31,.27,.43],[1.7,1.5,.68,.70,.36,.29,.37]];
const lines = [];
ids.forEach((id,scene) => {
  const effect = fish.EFFECTS.find(e => e.id === id);
  if (!effect) throw new Error('Missing approved scene ' + id);
  const times = [0,.0001,.5,1.5,3,8,30,63,127,317,2048,28800];
  rates[scene].forEach(rate => {
    [1,2].forEach(turn => [-1/60,0,1/60].forEach(offset => times.push(turn * Math.PI * 2 / rate + offset)));
  });
  for (const t of times) for(let i=0;i<effect.count;i++) {
    const p = fish.target(id,i,t,{shape:'star'});
    lines.push([scene,i,t,p.x,p.y,p.radius,p.angle,p.opacity].join(' '));
  }
});
fs.mkdirSync('build/approved-fish', { recursive: true });
fs.writeFileSync('build/approved-fish/browser-fish-targets.txt', lines.join('\n') + '\n');
console.log('Generated ' + lines.length + ' independent browser targets');
