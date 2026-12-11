"""Exact, authorized LCD_MATE-only electrical remap; legacy profiles stay intact."""
PAD_REMAP = {
    '6': ('LCD_CS', 'unconnected-(U1-GPIO1-Pad6)'),
    '7': ('LCD_DC', 'LCD_SCK'),
    '9': ('unconnected-(U1-GPIO4-Pad9)', 'LCD_MOSI'),
    '12': ('LCD_SCK', 'LCD_DC'),
    '13': ('LCD_RST', 'LCD_CS'),
    '14': ('LCD_MOSI', 'LCD_RST'),
    '17': ('IMU_SDA', 'unconnected-(U1-GPIO12-Pad17)'),
    '18': ('IMU_SCL', 'unconnected-(U1-GPIO13-Pad18)'),
    '19': ('USB_EN1', 'unconnected-(U1-GPIO14-Pad19)'),
    '21': ('USB_EN2', 'unconnected-(U1-XTAL_32K_P-Pad21)'),
    '41': ('unconnected-(U1-GPIO36-Pad41)', 'USB_EN1'),
    '42': ('unconnected-(U1-GPIO37-Pad42)', 'USB_EN2'),
    '38': ('unconnected-(U1-GPIO33-Pad38)', 'IMU_SDA'),
    '39': ('unconnected-(U1-GPIO34-Pad39)', 'IMU_SCL'),
}
SIGNAL_MOVES = {
    'LCD_RST': {'old_pad':'13','pad':'14','old_gpio':8,'gpio':9},
    'LCD_CS': {'old_pad':'6','pad':'13','old_gpio':1,'gpio':8},
    'LCD_DC': {'old_pad':'7','pad':'12','old_gpio':2,'gpio':7},
    'LCD_MOSI': {'old_pad':'14','pad':'9','old_gpio':9,'gpio':4},
    'LCD_SCK': {'old_pad':'12','pad':'7','old_gpio':7,'gpio':2},
    'USB_EN1': {'old_pad':'19','pad':'41','old_gpio':14,'gpio':36},
    'USB_EN2': {'old_pad':'21','pad':'42','old_gpio':15,'gpio':37},
    'IMU_SDA': {'old_pad':'17','pad':'38','old_gpio':12,'gpio':33},
    'IMU_SCL': {'old_pad':'18','pad':'39','old_gpio':13,'gpio':34},
}
NC_MOVES = [('9','6'),('41','19'),('42','21'),('38','17'),('39','18')]
NEW_NC_NETS = {after for before,after in PAD_REMAP.values() if after.startswith('unconnected-')}
OLD_NC_NETS = {before for before,after in PAD_REMAP.values() if before.startswith('unconnected-')}
GROUPS={'lcd':{'6','7','9','12','13','14'},'charger':{'19','21','41','42'},
        'imu':{'17','18','38','39'}}

def remap_groups(pad_nets):
    active=[]
    for name,pins in GROUPS.items():
        before=all(pad_nets[pin]==PAD_REMAP[pin][0] for pin in pins)
        after=all(pad_nets[pin]==PAD_REMAP[pin][1] for pin in pins)
        assert before or after, 'Partial or unexpected '+name+' GPIO remap'
        if after:active.append(name)
    return active

def remapped_graph(original,groups=None):
    """Move only the declared U1 terminals, preserving every other graph node."""
    result={net:list(nodes) for net,nodes in original.items()}
    selected=set().union(*(GROUPS[g] for g in (groups if groups is not None else GROUPS)))
    changes={pin:pair for pin,pair in PAD_REMAP.items() if pin in selected}
    for pad,(before,after) in changes.items():
        assert ('U1',pad) in result[before], (pad,before)
        result[before].remove(('U1',pad))
    for pad,(before,after) in changes.items():result.setdefault(after,[]).append(('U1',pad))
    return {net:sorted(nodes) for net,nodes in result.items() if nodes}

def detail(groups=None):
    groups=list(GROUPS) if groups is None else list(groups);selected=set().union(*(GROUPS[g] for g in groups))
    return {'profile':'SIMCIRCLE_LCD_MATE','applied_groups':groups,'U1_pad_net_changes':{pin:{'before':v[0],'after':v[1]} for pin,v in PAD_REMAP.items() if pin in selected},
            'signals':{net:v for net,v in SIGNAL_MOVES.items() if v['pad'] in selected},'legacy_profiles_unchanged':True,'USB_input_limit_mA':100,
            'reason':'Order LCD exits with fixed header and use upper I2C/charger GPIOs for short routes; exact FH4R2 Quad memories retained'}
