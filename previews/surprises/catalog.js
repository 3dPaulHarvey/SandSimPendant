(function (root) {
  'use strict';
  const rows = [
    ['janitor','Tiny janitor','gags','Someone has to clean up after gravity. Tilt to undo a very small person’s very hard work.','Tilt to make a mess. A surprises the cleaner.',10,6,14,1,'15–40%','mint'],
    ['googly-eyes','Googly-eye outbreak','gags','The particles have noticed you. Every pair of eyes follows the tilt.','Tilt to look around. A makes everybody blink.',8,2,6,.5,'30–70%','blue'],
    ['gravity-error','Gravity malfunction','gags','Gravity briefly stops responding. Fortunately, the repair is mostly ceremonial.','Tilt while gravity is broken. A tries a repair.',7,1,4,.25,'5–20%','coral'],
    ['ufo','UFO inspection','gags','Three ordinary dots go up. Something slightly different comes back down.','Tilt the witnesses. A hurries the inspection.',9,4,10,1,'15–40%','purple'],
    ['fish','Emergency fish mode','gags','A peaceful school of dots suddenly remembers it is being chased.','Tilt the school. A drops some fish food.',9,5,12,3,'30–70%','blue'],
    ['dvd','The impossible DVD logo','gags','A classic screensaver faces one unfortunate detail: this screen has no corners.','Tilt its course. Try the rare ending.',9,1,4,.25,'5–20%','pink'],
    ['flush','Toilet flush','gags','Everything goes down the drain. Somehow, everything comes back.','Tilt the swirl. A pulls the handle.',8,3,8,1,'30–70%','blue'],
    ['eyeball','Pocket eyeball','gags','A sleepy eye tracks your movements, blinks, and gets a little dizzy.','Tilt to look around. A gives it a boop.',9,3,8,.5,'15–40%','mint'],
    ['maze','Marble maze','games','A tiny ball, three gates, and your very steady hands.','Tilt through gates in order. Hold A to brake. B resets.',24,8,18,4,'15–40%','gold'],
    ['invisible-maze','Invisible maze','games','Memorize the walls before they vanish. A bump reveals what you forgot.','Tilt through the gates. A peeks at walls and brakes. B resets.',24,9,20,4,'15–40%','purple'],
    ['coffee','Coffee emergency','games','Keep the coffee level for five seconds. Try not to think about the rim.','Keep tilt near center. A starts a fresh cup.',12,5,12,2,'20–50%','gold'],
    ['golf','One-putt golf','games','Tilt a ball into the hole. The rare hole has other plans.','Tilt gently to putt. Hold A to brake. B resets the ball.',24,8,18,3,'15–40%','mint'],
    ['breakout','Round Breakout','games','A paddle runs around the rim. Bricks are waiting in the middle.','Tilt to aim the paddle. A widens it briefly. B serves.',24,8,18,4,'15–40%','coral'],
    ['safe','Safecracker','games','A derelict vault in Asteroids space. Set three tumblers before the signal disappears.','Tilt onto each bright notch and hold. A retries. B leaves.',27,6,14,1,'5–20%','mint'],
    ['tetris','Orbital Tetris','games','Stack drifting salvage into complete rows. Clear the cargo well before the debris reaches the top.','Tilt left/right to move; forward to drop faster. A rotates or retries. B leaves.',180,8,18,2,'15–40%','mint'],
    ['claw','Orbital claw machine','games','The odd-shaped particle is the prize. Getting it is another matter.','Tilt to aim. A grabs. B aborts a drop.',24,8,18,4,'15–40%','pink'],
    ['oracle','Dice & dubious advice','games','A small oracle with a large amount of confidence.','A rolls again. B switches dice and answers.',10,2,6,.5,'5–20%','purple'],
    ['hatch','Someone lives in there','oddities','A hatch opens. A creature appears. One particle quietly disappears.','Tilt the snack supply. A knocks on the hatch.',9,5,12,1,'15–40%','mint'],
    ['union','Particle union meeting','oddities','Gravity has received a formal complaint from its employees.','Tilt to negotiate. A tries to get everyone working.',8,3,8,2,'20–50%','coral'],
    ['inspector','Gravity inspector','oddities','An official, a test apple, and an extremely important stamp.','Tilt the test. Try an unexpected rare inspection.',9,5,12,1,'15–40%','gold'],
    ['spill','The pendant spills','oddities','A gap opens at the rim. Someone arrives with a bucket, just in time.','Tilt toward an edge to spill. A helps with the bucket.',10,6,14,3,'30–70%','blue'],
    ['escape','Escape artist','oddities','One dot spots a way out. The others are terrible at keeping a secret.','Tilt toward the little door. A attracts attention.',10,4,10,.5,'10–30%','pink'],
    ['universe','Microscopic universe','oddities','Dots become planets, then galaxies, then something very small again.','Tilt to drift through the view. A changes the perspective.',12,12,28,6,'50–90% · 15 fps','purple'],
    ['asteroid','You are the asteroid','oddities','This time, the irritating little spaceship is somebody else’s problem.','Tilt the rock to dodge shots. A briefly shields you.',24,6,14,7,'15–40%','coral'],
    ['boss','A very small boss fight','oddities','An entrance worthy of a legend. A health bar worthy of a much bigger enemy.','A attacks the very small boss. Tilt to move.',10,5,12,3,'15–40%','gold'],
    ['hungry','The screen gets hungry','oddities','A mouth opens in the fluid. The final course is a surprise.','Tilt to feed it. A offers a snack.',9,5,12,2,'20–50%','pink'],
    ['resident','The recurring resident','oddities','Your tiny tenant slowly acquires a chair, a plant, and questionable television taste.','Replay to visit again. A changes activities. B adds furnishings.',12,12,28,3,'15–40%','mint']
  ];
  root.SurpriseCatalog = rows.map(r => ({id:r[0],title:r[1],category:r[2],description:r[3],controls:r[4],duration:r[5],flash:[r[6],r[7]],ram:r[8],cpu:r[9],accent:r[10]}));
  if (typeof module !== 'undefined') module.exports = root.SurpriseCatalog;
})(globalThis);
