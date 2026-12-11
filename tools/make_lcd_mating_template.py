"""Create a dimensionally scaled paper-fit template from the mating contract."""
from pathlib import Path
import argparse
import math
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
import pymupdf


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    path = out / "mating_fit_template.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setTitle("SimCircle LCD mating fit template - print at100 percent")
    c.setFont("Helvetica-Bold", 19)
    c.drawString(18*mm, 276*mm, "SimCircle / LCD mating check")
    c.setFont("Helvetica", 10)
    c.drawString(18*mm, 266*mm, "Print at 100% / Actual Size. Disable Fit to Page. Check the 50 mm scale first.")
    c.setFillColorRGB(.45,.28,.02)
    c.drawString(18*mm, 257*mm, "Working header position from dummy geometry; this is not a manufacturing drawing.")
    c.setFillColorRGB(0,0,0)
    c.saveState()
    c.translate(62*mm, 211*mm)
    c.scale(mm,mm)
    r=18.5; join=math.sqrt(r*r-11.5**2)
    start=-math.degrees(math.atan2(join,11.5))
    p=c.beginPath();p.moveTo(11.5,-join)
    p.arc(-r,-r,r,r,startAng=start,extent=180-2*start)
    p.lineTo(-11.5,-27);p.lineTo(11.5,-27);p.close()
    c.setLineWidth(.15);c.drawPath(p)
    for x in [-9.625,9.625]:c.circle(x,-21.15,1)
    for i in range(7):
        x=-7.62+2.54*i;c.circle(x,-24.75,.55)
        c.setLineWidth(.08);c.line(x-.85,-24.75,x+.85,-24.75);c.line(x,-25.6,x,-23.9)
    c.rect(-8.57,-25.7,1.9,1.9,stroke=1,fill=0)
    c.setLineWidth(.1);c.line(-2,0,2,0);c.line(0,-2,0,2)
    c.restoreState()
    c.setFont("Helvetica-Bold", 10);c.drawString(107*mm,236*mm,"LCD FRONT VIEW / USB AT TOP")
    c.setFont("Helvetica",9)
    lines=[
      "Circle diameter: 37.00 mm",
      "Overall PCB height: 45.50 mm",
      "Lower tab width: 23.00 mm",
      "Mount holes: 2.00 mm diameter",
      "Mount centers: X +/-9.625, Y +21.15 mm",
      "Header: 7 holes, 1.10 mm drill, 2.54 mm pitch",
      "Header row: Y +24.75 mm (provisional)",
      "Pin1: X -7.62 mm; Pin7: X +7.62 mm",
      "Coordinates use circle center; Y points down."]
    for i,line in enumerate(lines):c.drawString(107*mm,(228-6*i)*mm,line)
    c.setFont("Helvetica",9)
    c.drawString(30*mm,174*mm,"Pin1 RST (square) is left; Pin7 VCC is right.")
    c.setLineWidth(.5);c.line(35*mm,159*mm,85*mm,159*mm)
    for x in [35,85]:c.line(x*mm,157*mm,x*mm,161*mm)
    c.drawCentredString(60*mm,153*mm,"50.00 mm print-scale check")
    c.setFont("Helvetica-Bold",12);c.drawString(18*mm,133*mm,"Before freezing the hole positions")
    c.setFont("Helvetica",10)
    notes=[
      "1. Check the printed scale with a ruler or calipers.",
      "2. Compare the real LCD outline, mounting holes and all seven pin centers.",
      "3. Verify pin1 is RST and pin7 is VCC while viewing the screen face.",
      "4. Check the real header's pin length, plastic spacer and underside components.",
      "5. The proposed PCB-to-PCB gap is 2.5 mm; solder and tolerances may need more.",
      "This template checks only nominal XY alignment. Paper cannot establish assembly tolerances.",
      "The two mounting holes follow the user model; fastener type and clearance remain undecided.",
      "Motherboard routing, fabrication review and electrical testing are still outstanding."]
    for i,line in enumerate(notes):c.drawString(18*mm,(123-7*i)*mm,line)
    c.setFont("Helvetica",8);c.drawString(18*mm,25*mm,"Mechanical authority: user STEP37648490724969314078; header pitch inferred from breadboard fit.")
    c.save()
    with pymupdf.open(path) as doc:
        doc[0].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5),alpha=False).save(out/"mating_fit_template.png")
    print(path)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--output",type=Path,required=True)
    main(ap.parse_args().output)
