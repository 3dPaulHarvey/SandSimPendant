"""SimCircle Rev B integrated, radio-free, two-layer engineering prototype.

Uses KiCad 10 pcbnew. Custom IC footprints are independently source-reviewed.
The generated board requires native DRC and independent schematic/net audits.
"""
from pathlib import Path
import csv, json, math, sys, uuid
import pcbnew as p

if '--route' in sys.argv:
    raise SystemExit('Use --routing-seed, then the dedicated Freerouting finishing workflow. Seeds are not fabrication files.')

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'hardware/pcb/simcircle_rev_b'
OUT.mkdir(parents=True,exist_ok=True)
CUSTOM=OUT/'SimCircle_RevB.pretty'
LIB=Path(r'C:\Program Files\KiCad\10.0\share\kicad\footprints')
NAME='simcircle_rev_b'
W,H=65.0,50.0
board=p.BOARD();board.SetCopperLayerCount(2)
ds=board.GetDesignSettings();ds.SetBoardThickness(p.FromMM(1.6))
ds.m_MinClearance=p.FromMM(.1);ds.m_TrackMinWidth=p.FromMM(.15)
ds.m_CopperEdgeClearance=p.FromMM(.35);ds.m_ViasMinSize=p.FromMM(.45)
ds.m_ViasMinAnnularWidth=p.FromMM(.125);ds.m_MinThroughDrill=p.FromMM(.2)
ds.m_HoleClearance=p.FromMM(.127);ds.m_HoleToHoleMin=p.FromMM(.2)
ds.m_MinSilkTextHeight=p.FromMM(.7);ds.m_MinSilkTextThickness=p.FromMM(.1)
ds.m_SilkClearance=p.FromMM(.1)
parts=[];nets={};fps={}
paths_file=OUT/'schematic_paths.json'
schematic_paths=json.loads(paths_file.read_text()) if paths_file.exists() else {'symbols':{}}
procurement=json.loads((OUT/'reference/assembly_procurement.json').read_text())
selected_parts={ref:item for item in procurement['passive_and_switch_candidates'] for ref in item['refs']}
def at(x,y):return p.VECTOR2I(p.FromMM(x+100),p.FromMM(y+100))
def xy(q):return (round(p.ToMM(q.x)-100,6),round(p.ToMM(q.y)-100,6))
def net(name):
    if name not in nets:
        n=p.NETINFO_ITEM(board,name);board.Add(n);nets[name]=n
    return nets[name]
def silk(s,x,y,size=.8,layer=p.F_SilkS,align=p.GR_TEXT_H_ALIGN_CENTER):
    q=p.PCB_TEXT(board);q.SetText(s);q.SetPosition(at(x,y));q.SetLayer(layer)
    q.SetTextSize(p.VECTOR2I(p.FromMM(size),p.FromMM(size)));q.SetTextThickness(p.FromMM(.12))
    q.SetHorizJustify(align)
    if layer==p.B_SilkS:q.SetMirrored(True)
    board.Add(q)

def add(ref,value,footprint,x,y,pins,block,angle=0,mpn='',label=None,dnp=False):
    if ref in selected_parts:mpn=selected_parts[ref]['mpn']
    mpn=mpn.removeprefix('Murata ').removeprefix('Coilcraft ')
    if '--spec-only' in sys.argv:
        parts.append(dict(ref=ref,value=value,mpn=mpn or value,footprint=footprint,
                          x=x,y=y,angle=angle,pins=pins,block=block,dnp=dnp))
        for n in pins.values():
            if n is not None:net(n)
        return None
    lib,fpname=footprint.split(':',1)
    directory=CUSTOM if lib=='SimCircle_RevB' else LIB/(lib+'.pretty')
    fp=p.FootprintLoad(str(directory),fpname)
    if fp is None:raise RuntimeError('Missing '+footprint)
    fp.SetFPID(p.LIB_ID(lib,fpname));fp.SetReference(ref);fp.SetValue(value)
    fp.SetField('MPN',mpn or value);fp.GetField('MPN').SetVisible(False)
    if ref in schematic_paths['symbols']:
        fp.SetPath(p.KIID_PATH(schematic_paths['symbols'][ref]['path']))
        fp.SetSheetfile(NAME+'.kicad_sch');fp.SetSheetname('Root')
    fp.SetPosition(at(x,y));fp.SetOrientationDegrees(angle)
    fp.Reference().SetVisible(False);fp.Value().SetVisible(False)
    board.Add(fp);fps[ref]=fp
    if ref=='U6':fp.SetLocalClearance(p.FromMM(.1))
    seen=set()
    for pad in fp.Pads():
        pn=pad.GetNumber()
        if not pn:continue
        seen.add(pn)
        if pn not in pins:raise RuntimeError(f'{ref} missing pin definition {pn}')
        if pins[pn] is not None:pad.SetNet(net(pins[pn]))
    if set(pins)-seen:raise RuntimeError(f'{ref} unknown footprint pins {set(pins)-seen}')
    parts.append(dict(ref=ref,value=value,mpn=mpn or value,footprint=footprint,
                      x=x,y=y,angle=angle,pins=pins,block=block,dnp=dnp))
    if label is not False:
        lx,ly=label if isinstance(label,tuple) else (x,y-1.4)
        silk(ref,lx,ly)
    return fp

def passive(ref,value,x,y,a,b,block,angle=0,package='0603',mpn='',label=False):
    lib='Resistor_SMD' if ref.startswith('R') else 'Capacitor_SMD'
    prefix='R' if ref.startswith('R') else 'C'
    dims={'0402':'1005','0603':'1608','0805':'2012','1206':'3216','2512':'6332'}[package]
    return add(ref,value,f'{lib}:{prefix}_{package}_{dims}Metric',x,y,{'1':a,'2':b},block,angle,mpn,label)

def wirefoot(name,n):
    fp=p.FOOTPRINT(None);fp.SetValue(name);fp.SetReference('REF**');fp.SetFPID(p.LIB_ID('SimCircle_RevB',name))
    for i in range(n):
        a=p.PAD(fp);a.SetNumber(str(i+1));a.SetPosition(p.VECTOR2I(p.FromMM(2.54*i),0))
        a.SetSize(p.VECTOR2I(p.FromMM(1.9),p.FromMM(1.9)))
        a.SetDrillSize(p.VECTOR2I(p.FromMM(1.1),p.FromMM(1.1)))
        a.SetAttribute(p.PAD_ATTRIB_PTH);a.SetShape(p.PAD_SHAPE_RECT if i==0 else p.PAD_SHAPE_CIRCLE)
        a.SetLayerSet(p.PAD.PTHMask());fp.Add(a)
    for aa,bb in [((-1.2,-1.2),(2.54*(n-1)+1.2,-1.2)),((2.54*(n-1)+1.2,-1.2),(2.54*(n-1)+1.2,1.2)),((2.54*(n-1)+1.2,1.2),(-1.2,1.2)),((-1.2,1.2),(-1.2,-1.2))]:
        l=p.PCB_SHAPE(fp);l.SetShape(p.SHAPE_T_SEGMENT);l.SetStart(p.VECTOR2I(p.FromMM(aa[0]),p.FromMM(aa[1])));l.SetEnd(p.VECTOR2I(p.FromMM(bb[0]),p.FromMM(bb[1])));l.SetWidth(p.FromMM(.05));l.SetLayer(p.F_CrtYd);fp.Add(l)
    p.FootprintSave(str(CUSTOM),fp)

for count in [2,3,7]:wirefoot(f'WirePads_1x{count}_P2.54',count)
def wire(ref,value,x,y,nn,block='INTERFACE',angle=0,label=None):
    return add(ref,value,f'SimCircle_RevB:WirePads_1x{len(nn)}_P2.54',x,y,
               {str(i+1):n for i,n in enumerate(nn)},block,angle,label=label)

# Bare ESP32-S3FH4R2: four MB flash and two MB PSRAM inside package.
mpins={str(i):None for i in range(1,58)}
mpins.update({str(k):v for k,v in {
    2:'RF_3V3',3:'RF_3V3',4:'EN',5:'BOOT',6:'LCD_CS',7:'LCD_DC',8:'STRAP3',
    10:'SENSE',11:'HOLD',12:'LCD_SCK',13:'LCD_RST',14:'LCD_MOSI',15:'GAME1',16:'GAME2',
    17:'IMU_SDA',18:'IMU_SCL',19:'USB_EN1',20:'3V3',21:'USB_EN2',25:'USB_DM_MCU',
    26:'USB_DP_MCU',29:'VDD_SPI',46:'3V3',49:'UART_TX',50:'UART_RX',51:'STRAP45',
    52:'STRAP46',53:'XTAL_N',54:'XTAL_P',55:'3V3',56:'3V3',57:'GND'}.items()})
add('U1','ESP32-S3FH4R2','SimCircle_RevB:ESP32-S3FH4R2_QFN56_7x7_EP5.7_VIPPO',32,29,mpins,'MCU',label=(38.5,28.4))
# Radio is intentionally omitted; RF supply pins still require correct biasing.
add('L2','2nH','Inductor_SMD:L_0402_1005Metric',26.5,26.8,{'1':'3V3','2':'RF_3V3'},'MCU',0,
    mpn='Murata LQG15HS2N0S02D',label=False)
for args in [
 ('C1','10uF',24.5,28,'3V3','GND',90,'0805'),
 ('C2','1uF',22,29,'3V3','GND',90,'0603'),
 ('C3','100nF',26.5,28.6,'RF_3V3','GND',270,'0402'),
 ('C4','1uF',27.8,23.3,'3V3','GND',90,'0603'),
 ('C5','10nF',29.1,23.5,'3V3','GND',90,'0402'),
 ('C6','100nF',31.4,34.6,'3V3','GND',0,'0402'),
 ('C7','100nF',34.2,23.5,'3V3','GND',90,'0402'),
 ('C8','100nF',37.2,31.6,'VDD_SPI','GND',0,'0402'),
 ('C9','1uF',39.4,31.6,'VDD_SPI','GND',90,'0603'),
 ('C10','1uF',25.5,31.2,'EN','GND',90,'0603'),
]:
    r,v,x,y,a,z,ang,pkg=args;passive(r,v,x,y,a,z,'MCU',ang,pkg)
passive('R6','10k',22,32.2,'3V3','EN','MCU',90)
passive('R7','10k',25,35.5,'3V3','BOOT','MCU',90)
passive('R8','10k',27,35.5,'STRAP3','GND','MCU',90)
passive('R9','10k',36.7,21.3,'STRAP45','GND','MCU',90)
passive('R10','10k',39,21.3,'STRAP46','GND','MCU',90)
add('Y1','40MHz CL10pF','Crystal:Crystal_SMD_2016-4Pin_2.0x1.6mm',31.4,20.8,
    {'1':'XTAL_LOAD','2':'GND','3':'XTAL_N','4':'GND'},'MCU',mpn='ECS-400-10-37B-CKY-TR',label=(31.4,18.9))
add('L3','24nH','Inductor_SMD:L_0402_1005Metric',30.2,23.6,
    {'1':'XTAL_P','2':'XTAL_LOAD'},'MCU',90,mpn='Murata LQG15HS24NJ02D',label=False)
passive('C11','16pF C0G',29.2,20.8,'XTAL_LOAD','GND','MCU',90,'0402')
passive('C12','16pF C0G',34.1,20.8,'XTAL_N','GND','MCU',90,'0402')

# Integrated modern IMU, no GY-521 module. Bus remains GPIO12/13, address 0x68.
add('U2','ICM-42670-P','SimCircle_RevB:ICM42670P',16,25,
    {'1':'GND','2':None,'3':None,'4':None,'5':'3V3','6':'GND','7':'GND',
     '8':'3V3','9':None,'10':None,'11':None,'12':'3V3','13':'IMU_SCL','14':'IMU_SDA'},'IMU',label=(16,22.7))
passive('C13','10nF',14.7,27.8,'3V3','GND','IMU',0,'0402')
passive('C14','100nF',19,25.8,'3V3','GND','IMU',90,'0402')
passive('C15','2.2uF',20.8,25.7,'3V3','GND','IMU',90)
passive('R11','4.7k',17.4,21,'3V3','IMU_SCL','IMU',90)
passive('R12','4.7k',19.5,21,'3V3','IMU_SDA','IMU',90)

# Charger power path is BEFORE the load latch; battery has a direct charge path.
add('U3','BQ24074RGTR','SimCircle_RevB:BQ24074_VQFN16_EP1.6_VIPPO',50.5,10,
    {'1':'BAT_TS','2':'BAT_POS','3':'BAT_POS','4':'GND','5':'USB_EN2','6':'USB_EN1',
     '7':None,'8':'GND','9':'CHG_N','10':'SYS_RAW','11':'SYS_RAW','12':'ILIM',
     '13':'VBUS','14':'TMR','15':None,'16':'ISET','17':'GND'},'CHARGER',label=(56.5,6.4))
passive('C16','1uF',54.4,9.0,'VBUS','GND','CHARGER',270)
passive('C17','10uF 10V X7R',46.8,9.4,'BAT_POS','GND','CHARGER',90,'0805',mpn='Murata GRM21BR71A106KE51L')
passive('C18','10uF 10V X7R',50.5,13.6,'SYS_RAW','GND','CHARGER',0,'0805',mpn='Murata GRM21BR71A106KE51L')
passive('R13','8.87k 0.1%',49.4,6.0,'ISET','GND','CHARGER',90)
passive('R14','3.24k 1%',54.1,12.5,'ILIM','GND','CHARGER',90)
passive('R15','71.5k 0.1%',52,5.4,'TMR','GND','CHARGER',0)
passive('R16','100k',47.3,13,'USB_EN1','GND','CHARGER',90)
passive('R17','100k',45.3,13,'USB_EN2','GND','CHARGER',90)
passive('R18','2.2k',56.4,12.9,'VBUS','CHG_LED','CHARGER',90)
add('D2','GREEN','LED_SMD:LED_0603_1608Metric',56.4,16.4,
    {'1':'CHG_N','2':'CHG_LED'},'CHARGER',90,mpn='Kingbright APG1608ZGC',label=(58.4,16.4))

# Surface-mount latch. Pin numbers intentionally differ from Rev A TO-92 parts.
add('Q1','DMP2035U-7','Package_TO_SOT_SMD:SOT-23',40.5,10,
    {'1':'GATE','2':'SYS_RAW','3':'SYS_SW'},'LATCH',label=(40.5,7.7))
add('Q2','MMBT3904,215','Package_TO_SOT_SMD:SOT-23',35.5,12.5,
    {'1':'Q2_BASE','2':'GND','3':'Q2_COL'},'LATCH',label=(35.5,10.2))
add('Q3','MMBT3904,215','Package_TO_SOT_SMD:SOT-23',29,12.5,
    {'1':'Q3_BASE','2':'GND','3':'SENSE'},'LATCH',label=(29,10.2))
add('D1','BAT54GW,115','Diode_SMD:D_SOD-123',30,17,
    {'1':'GATE','2':'Q3_BASE'},'LATCH',label=(26,18.4))
for args in [('R1','1k',39.5,14.2,'SYS_RAW','GATE',0),
             ('R2','4.7k',35.5,17,'HOLD','Q2_BASE',0),
             ('R3','100k',32.3,13.2,'Q2_BASE','GND',90),
             ('R4','470',37.5,10,'GATE','Q2_COL',90),
             ('R5','22k',25.8,13,'3V3','Q3_BASE',90)]:
    r,v,x,y,a,z,ang=args;passive(r,v,x,y,a,z,'LATCH',ang)

# Fixed 3.3V buck-boost, with short manually routed switching and capacitor loops.
add('U4','TPS63021DSJR','SimCircle_RevB:TPS63021DSJ',50,25,
    {'1':'VINA','2':'GND','3':'3V3','4':'3V3','5':'3V3','6':'SW_L2','7':'SW_L2',
     '8':'SW_L1','9':'SW_L1','10':'SYS_SW','11':'SYS_SW','12':'VINA','13':'VINA',
     '14':None,'15':'GND'},'REGULATOR',label=(50,21.6))
add('L1','1.5uH','SimCircle_RevB:XFL4020',50,30.7,
    {'1':'SW_L2','2':'SW_L1'},'REGULATOR',mpn='Coilcraft XFL4020-152MEC',label=(49.5,34.4))
passive('C19','100nF',48.3,21.6,'VINA','GND','REGULATOR',90,'0402')
for r,x,y in [('C20',54.6,23.8),('C21',57.4,23.8)]:
    passive(r,'10uF 10V X7R',x,y,'SYS_SW','GND','REGULATOR',90,'0805',mpn='Murata GRM21BR71A106KE51L')
for r,x,y in [('C22',43.2,24.8),('C23',43.2,28.4),('C24',43.2,32.0)]:
    passive(r,'22uF 10V X5R',x,y,'3V3','GND','REGULATOR',180,'1206',mpn='Murata GRM31CR61A226KE19L')

# Raw 1S cell protection. CELL_N is isolated from system GND by back-to-back FETs.
add('U6','BQ29700DSER','SimCircle_RevB:BQ29700_DSE',52.8,35.2,
    {'1':None,'2':'FET_COUT','3':'FET_DOUT','4':'CELL_N','5':'PROT_VDD','6':'PROT_VM'},'PROTECTION',label=(52.8,33.1))
add('Q4','SiSA40DN-T1-GE3','Package_SO:Vishay_PowerPAK_1212-8_Single',56.8,36.8,
    {'1':'CELL_N','2':'CELL_N','3':'CELL_N','4':'FET_DOUT','5':'FET_MID'},'PROTECTION',label=(56.8,34.3))
add('Q5','SiSA40DN-T1-GE3','Package_SO:Vishay_PowerPAK_1212-8_Single',62,36.8,
    {'1':'SENSE_IN','2':'SENSE_IN','3':'SENSE_IN','4':'FET_COUT','5':'FET_MID'},'PROTECTION',label=(62,34.3))
passive('R19','330',54,29.8,'BAT_POS','PROT_VDD','PROTECTION',90)
passive('R20','2.2k',56.4,29.8,'GND','PROT_VM','PROTECTION',90)
passive('C25','100nF',55.2,33.8,'PROT_VDD','CELL_N','PROTECTION',0,'0402')
add('R25','33mohm 2W','SimCircle_RevB:WSL2512_18_7m_40m',55.4,43.8,{'1':'SENSE_IN','2':'SENSE_MID'},'PROTECTION',angle=180,mpn='WSL2512R0330FEA18',label=False)
add('R26','33mohm 2W','SimCircle_RevB:WSL2512_18_7m_40m',47,43.8,{'1':'SENSE_MID','2':'GND'},'PROTECTION',angle=180,mpn='WSL2512R0330FEA18',label=False)
passive('R27','5.1M 1%',56.8,40,'FET_DOUT','CELL_N','PROTECTION')
passive('R28','5.1M 1%',61.3,40,'FET_COUT','SENSE_IN','PROTECTION')

# USB-C 5V sink, native USB programming, ESD, independent CC pulldowns.
usb={'A1':'GND','A4':'VBUS','A5':'CC1','A6':'USB_DP','A7':'USB_DM','A8':None,'A9':'VBUS','A12':'GND',
     'B1':'GND','B4':'VBUS','B5':'CC2','B6':'USB_DP','B7':'USB_DM','B8':None,'B9':'VBUS','B12':'GND','SH':'GND'}
add('J2','USB4105-GF-A-120','Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal',36,46.1,usb,'USB',label=(42.8,47))
add('U5','USBLC6-2P6','Package_TO_SOT_SMD:SOT-666',35.6,38.2,
    {'1':'USB_DM','2':'GND','3':'USB_DP','4':'USB_DP','5':'VBUS','6':'USB_DM'},'USB',90,label=(33,38.5))
passive('R21','22',33.1,35.2,'USB_DM_MCU','USB_DM','USB',270,'0402')
passive('R22','22',34.1,35.2,'USB_DP_MCU','USB_DP','USB',270,'0402')
passive('R23','5.1k 1%',30.2,39.2,'CC1','GND','USB',90)
passive('R24','5.1k 1%',41.5,39.2,'CC2','GND','USB',90)
passive('C26','100nF',38.8,38.8,'VBUS','GND','USB',90)

# Existing LCD remains external. All buttons use solder-through wire holes.
wire('J1','CELL + -',61.2,28.6,['BAT_POS','CELL_N'],'PROTECTION',-90,label=(61.2,26.7))
wire('J3','LCD RST CS DC SDA SCL GND VCC',3.8,10.2,
     ['LCD_RST','LCD_CS','LCD_DC','LCD_MOSI','LCD_SCK','GND','SYS_SW'],angle=-90,label=(4.5,7.6))
wire('J4','NTC 103AT-2',61.2,21.2,['BAT_TS','GND'],'CHARGER',-90,label=(61.2,19.2))
wire('J5','REMOTE POWER',8.8,45,['GATE','GND'],label=(10,42.9))
wire('J6','REMOTE GAME1',17,45,['GAME1','GND'],label=(18.3,42.9))
wire('J7','REMOTE GAME2',25.2,45,['GAME2','GND'],label=(26.5,42.9))
wire('J8','UART TX RX GND',44,37.5,['UART_TX','UART_RX','GND'],label=(46.5,35.5))
add('S1','RESET','Button_Switch_SMD:SW_SPST_TL3342',7,37.5,{'1':'EN','2':'GND'},'INTERFACE',label=False)
add('S2','BOOT','Button_Switch_SMD:SW_SPST_TL3342',18,37.5,{'1':'BOOT','2':'GND'},'INTERFACE',label=False)
for i,(x,y) in enumerate([(3,3),(62,3),(3,47),(62,47)],1):
    add(f'H{i}','M2','MountingHole:MountingHole_2.2mm_M2',x,y,{},'MECHANICAL',label=False)

silk('SIMCIRCLE B / BARE S3',21,3,1.15)
silk('2L / NO RADIO',20,5.3,.8)
silk('IMU',16,29.5)
silk('RESET / S1',7,33,.7);silk('BOOT / S2',18,33,.7)
silk('PWR WIRE',10,41.3);silk('G1 WIRE',18.3,41.3);silk('G2 WIRE',26.5,41.3)
silk('TX RX G',46.5,39.3,.7)
for x in [8.8,17,25.2]:silk('SIG  G',x+1.27,47.4,.8)
for i,s in enumerate(['RST','CS','DC','SDA','SCL','GND','VCC']):silk(s,6.1,10.2+2.54*i,.8,align=p.GR_TEXT_H_ALIGN_LEFT)
silk('+',59.4,28.6,.8);silk('-',59.4,31.14,.8)
silk('PACK NTC',59.2,21.5,.8,align=p.GR_TEXT_H_ALIGN_RIGHT)
silk('65 x 50 mm | 2 layers | 1.6 mm',32.5,3,1,p.B_SilkS)
silk('REV B ENGINEERING PROTOTYPE',32.5,6,1,p.B_SilkS)
silk('THERMAL VIAS: RESIN FILL + COPPER CAP',32.5,9,.8,p.B_SilkS)
for a,c in [((0,0),(W,0)),((W,0),(W,H)),((W,H),(0,H)),((0,H),(0,0))]:
    edge=p.PCB_SHAPE();edge.SetShape(p.SHAPE_T_SEGMENT);edge.SetStart(at(*a));edge.SetEnd(at(*c))
    edge.SetWidth(p.FromMM(.05));edge.SetLayer(p.Edge_Cuts);board.Add(edge)

project={'meta':{'filename':NAME+'.kicad_pro','version':1},
 'board':{'design_settings':{'meta':{'version':2},'drc_exclusions':[],
  'rules':{'min_clearance':.1,'min_copper_edge_clearance':.35,'min_track_width':.15,
   'min_through_hole_diameter':.2,'min_via_diameter':.45,'min_via_annular_width':.125,
   'min_hole_to_hole':.2,'min_hole_clearance':.127,'min_silk_clearance':.1,
   'min_text_height':.7,'min_text_thickness':.1,'min_resolved_spokes':2},
  'rule_severities':{k:'warning' for k in ['missing_courtyard','track_not_centered_on_via',
   'tuning_profile_track_geometries','footprint_filters_mismatch','footprint_type_mismatch']}}},
 'net_settings':{'meta':{'version':3},'classes':[{'name':'Default','clearance':.127,
  'track_width':.18,'via_diameter':.6,'via_drill':.3}]}}
(OUT/'fp-lib-table').write_text('(fp_lib_table\n (version 7)\n (lib (name "SimCircle_RevB")(type "KiCad")(uri "${KIPRJMOD}/SimCircle_RevB.pretty")(options "")(descr "Source-reviewed integrated board footprints"))\n)\n')
design={'revision':'B','status':'ENGINEERING PROTOTYPE; NOT PRODUCTION VALIDATED',
 'dimensions_mm':[W,H],'layers':2,'thickness_mm':1.6,'radio':'omitted by user',
 'cell':{'capacity_mAh':500,'chemistry':'1S LiPo','nominal_charge_mA':100,'charge_rating_unconfirmed':True},
 'parts':parts,'nets':sorted(nets),'required_firmware_profile':'SIMCIRCLE_REV_B',
 'physical_validation_pending':['clock loading','USB electrical behavior','power startup/shutdown',
 'battery protection fault SOA','charger thermistor and termination','IMU orientation/calibration','enclosure fit']}
for part in parts:
    part['assembly_kind']='PCB feature' if part['ref'].startswith('H') or part['footprint'].startswith('SimCircle_RevB:WirePads_') else 'SMT component'
    if part['assembly_kind']=='PCB feature':part['mpn']=''
design['external_items']=procurement['external_items']
(OUT/'design.json').write_text(json.dumps(design,indent=2)+'\n')
with (OUT/'bom.csv').open('w',newline='') as f:
    wr=csv.DictWriter(f,fieldnames=['ref','value','mpn','footprint','dnp','assembly_kind']);wr.writeheader()
    for a in parts:wr.writerow({k:a[k] for k in wr.fieldnames})
with (OUT/'assembly_bom.csv').open('w',newline='') as f:
    wr=csv.DictWriter(f,fieldnames=['references','quantity','mpn','value','footprint']);wr.writeheader()
    grouped={}
    for a in parts:
        if a['assembly_kind']=='PCB feature' or a['dnp']:continue
        key=(a['mpn'],a['value'],a['footprint']);grouped.setdefault(key,[]).append(a['ref'])
    for (mpn,value,fp),refs in grouped.items():
        wr.writerow(dict(references=','.join(refs),quantity=len(refs),mpn=mpn,value=value,footprint=fp))

board_path=OUT/('routing_seed.kicad_pcb' if '--routing-seed' in sys.argv else NAME+'.kicad_pcb')
board.SetFileName(str(board_path))
if '--routing-seed' in sys.argv:
    from route_simcircle_rev_b import route_board
    route_board(board,OUT,seed_only='--routing-seed' in sys.argv)
if '--spec-only' not in sys.argv:p.SaveBoard(str(board_path),board)
(OUT/(NAME+'.kicad_pro')).write_text(json.dumps(project,indent=2)+'\n')
if '--routing-seed' in sys.argv:(OUT/'routing_seed.kicad_pro').write_text(json.dumps(project,indent=2)+'\n')
print(json.dumps({'parts':len(parts),'nets':len(nets),'board':str(board_path)}))
