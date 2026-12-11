(function (root) {
  'use strict';
  // The gallery and focused preview play the same model and vector artwork.
  root.SurpriseScenes.tetris = {
    create(env) {
      return {t: 0, game: new root.TetrisEngine.Game({seed: Math.floor(env.rand() * 0xffffffff)}).start()};
    },
    update(state, dt, input) { state.game.update(dt, {x: input.x, y: input.y}); },
    draw(ctx, state) { root.TetrisRenderer.draw(ctx, state.game); },
    action(state, which) {
      if (which === 'secondary') state.game.leave();
      else if (['ready', 'gameover', 'complete'].includes(state.game.state)) {
        state.game.start();
        state.t = 0;
      } else state.game.rotate();
    },
    cue(state) {
      if (state.game.state === 'complete') return 'Leaving the cargo well. A starts another run.';
      if (state.game.state === 'gameover') return 'Cargo full. A retries; the pendant returns to fluid.';
      if (state.game.state === 'clearing') return 'Row cleared. Salvage scattered back into space.';
      return 'Tilt left/right to move. A rotates. Forward tilt drops faster.';
    }
  };
})(globalThis);
