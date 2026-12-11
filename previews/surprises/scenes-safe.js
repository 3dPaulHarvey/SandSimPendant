(function(root){
  'use strict';
  // Same model and renderer as the focused Asteroids-style preview.
  root.SurpriseScenes.safe={
    create(e){return {t:0,game:new root.SafecrackerEngine.Game({seed:Math.floor(e.rand()*0xffffffff)}).start()};},
    update(s,dt,input){s.game.update(dt,input);},
    draw(ctx,s){root.SafecrackerRenderer.draw(ctx,s.game);},
    action(s,which){if(which==='secondary')s.game.escape();else{const before=s.game.state;s.game.action();if(['ready','opened','escaped','complete'].includes(before))s.t=0;}},
    cue(s){return s.game.state==='cracking'?'Tilt onto the bright notch and hold. Three locks open the vault.':s.game.state==='opened'?'Vault open. Salvage +1000.':s.game.state==='escaped'?'Disengaging. The signal fades back into space.':s.game.state==='complete'?'Signal ended. A retries; the pendant would return to fluid.':'A derelict vault emerges from the field.';}
  };
})(globalThis);
