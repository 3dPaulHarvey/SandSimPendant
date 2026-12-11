# Surprise preview scene contract

Browser-only prototypes. Do not import or modify firmware.

Each scene pack is a plain script that registers into
`globalThis.SurpriseScenes` (create the object if absent). A registered scene is:

```js
SurpriseScenes['scene-id'] = {
  create(env) { return {t: 0}; },
  update(state, dt, input, env) {},
  draw(ctx, state, env) {},
  action(state, which, env) {}, // optional; which is 'primary' or 'secondary'
  cue(state) { return 'A short instruction or status'; } // optional
};
```

The engine increments `state.t` before each update. dt is seconds, capped at
1/30. Input is `{x, y, primary, secondary}`; x/y range -1..1 (right/down positive).
Draw into a 240x240 canvas, centered at 120,120. The engine supplies a dark
background and circular clip of radius 117. Keep important text within that
circle. Scenes must be distinct and tell their story visibly; interactive
games should have actual objectives, collision checks and success/failure.
Don't create DOM elements, timers, animation loops, or external assets.

`env` provides:
- `C`: bg, ink, muted, mint, gold, coral, blue, purple, pink (CSS colors).
- `rand()`: seeded random value 0..1.
- `variant`: 'normal' or 'rare'. Rare endings may change the joke or prize.
- `visit`: positive integer visit count for this concept, stored by the gallery.
- `clamp(value, min, max)`, `lerp(a,b,t)`.
- `text(ctx, string, x, y, size=10, color=C.ink, align='center')`.
- `circle(ctx,x,y,r,fill,stroke)`; stroke optional.
- `line(ctx,x1,y1,x2,y2,color=C.ink,width=2)`.
- `star(ctx,x,y,r,fill=C.gold,rotation=0)`.
- `person(ctx,x,y,scale=1,color=C.ink,pose=0)`; head centered at y-15*scale,
  feet near y+10*scale. pose moves arms/legs.
- `dot(ctx,p)`: p has x,y,r,color,shape ('circle','triangle','square','star').
- `makeDots(count=26)`: bounded initial particles with x,y,vx,vy,r,color,shape.
- `updateDots(dots,dt,input,options={})`: circular bounds, gravity(default80),
  bounce(default0.7), damping(default0.985). Damping is normalized to 60Hz.
- `drawDots(ctx,dots,eyes=false)`.

No helper besides these is assumed. Use local canvas helpers for anything else.
Reset requires only a new call to create(). Frame drawing must not mutate state.
