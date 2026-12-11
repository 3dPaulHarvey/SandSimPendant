"""Inspect local routing obstacles without changing a PCB."""
from pathlib import Path
import argparse,json,tempfile
import numpy as np
import pcbnew as p
from lcd_mate_route_geometry import LocalRouter
from review_simcircle_lcd_routing import private_load
a=argparse.ArgumentParser();a.add_argument('board',type=Path);a.add_argument('quiet',type=Path);a.add_argument('output',type=Path)
args=a.parse_args()
with tempfile.TemporaryDirectory(prefix='mate_route_mask_') as temp:
    b=private_load(args.board,Path(temp),'b');r=LocalRouter(b,json.loads(args.quiet.read_text()))
    m=r.mask('UART_RX',.15);v=r.mask('UART_RX',.45,True).any(axis=0)
    np.savez_compressed(args.output,m=m,v=v)
