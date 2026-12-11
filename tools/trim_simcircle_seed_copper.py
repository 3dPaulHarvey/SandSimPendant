"""Single-use native worker removing an exact, explicitly supplied copper set."""
from pathlib import Path
import json,sys
import pcbnew as p
from review_simcircle_lcd_routing import copper_key

source,output,keys=map(Path,sys.argv[1:])
assert source.resolve()!=output.resolve()
board=p.LoadBoard(str(source))
wanted={tuple(x) for x in json.loads(keys.read_text())}
items=list(board.GetTracks())
found={copper_key(t) for t in items}
assert wanted<=found,'Missing old copper'
for item in items:
    if copper_key(item) in wanted:
        board.Remove(item)
board.BuildConnectivity()
p.SaveBoard(str(output),board)
print('Removed exact old seed copper objects:',len(wanted))
