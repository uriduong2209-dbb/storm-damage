"""Build static PowerPoint and PDF companions to the offline HTML presentation."""
import base64
import csv
import io
import json
import re
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Pt
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

OUT = Path(__file__).resolve().parent
html = (OUT / "storm-damage-slides.html").read_text(encoding="utf8")


def html_constant(name):
    return json.loads(re.search(rf"^const {name}=(.*?);$", html, re.M)[1])


content = html_constant("content")
atlas = io.BytesIO(base64.b64decode(re.search(r'base64,([^"]+)', html_constant("atlas"))[1]))
with (OUT.parent / "figures/final-results.csv").open() as f:
    results = {(r["scenario"], r["model"]): r for r in csv.DictReader(f)}

paper, ink, gold, muted, line = "#172826", "#F4F1E7", "#EFBB88", "#BFCBC2", "#50675B"
prs = Presentation()
prs.slide_width, prs.slide_height = Pt(960), Pt(540)
pdf = Canvas(str(OUT / "storm-damage-slides.pdf"), pagesize=(960, 540))
pdf.setTitle("Storm Events | Field study")


def rgb(color):
    return RGBColor.from_string(color[1:])


def rect(x, y, w, h, color):
    shape = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(x), Pt(y), Pt(w), Pt(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    shape.line.fill.background()
    pdf.setFillColor(HexColor(color))
    pdf.rect(x, 540-y-h, w, h, fill=1, stroke=0)


def text(x, y, width, value, size=18, color=ink, serif=False):
    font = "Times-Roman" if serif else "Helvetica"
    lines = []
    for word in value.split():
        if not lines or stringWidth(lines[-1]+" "+word, font, size) > width-8:
            lines.append(word)
        else:
            lines[-1] += " "+word
    for i, value_line in enumerate(lines):
        top = y+i*size*1.25
        tf = sl.shapes.add_textbox(Pt(x), Pt(top), Pt(width), Pt(size*1.4)).text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.word_wrap = False
        run = tf.paragraphs[0].add_run()
        run.text = value_line
        run.font.name = "Times New Roman" if serif else "Arial"
        run.font.size = Pt(size)
        run.font.color.rgb = rgb(color)
        pdf.setFont(font, size)
        pdf.setFillColor(HexColor(color))
        pdf.drawString(x, 540-top-size, value_line)
    return y+len(lines)*size*1.25


def table(headers, rows, widths):
    y = 153
    for row_num, row in enumerate([headers, *rows]):
        x, bottom = 46, y
        for val, w in zip(row, widths, strict=True):
            end = text(x, y, w-6, val, 14 if row_num == 0 else 19,
                       muted if row_num == 0 else ink)
            bottom = max(bottom, end)
            x += w
        rect(46, bottom+6, 867, 1, line)
        y = bottom+17
    return y


def interval(scenario, model):
    row = results[scenario, model]
    return f'{float(row["recall_top5_lo"]):.1%} to {float(row["recall_top5_hi"]):.1%}'


sections = ["Research question","Data construction","Label quality","Study design","Model selection",
            "National results","Error analysis","Calibration","Regional transfer","Sensitivity","Implications"]
titles = {2:"Would this wind report reach $100,000?",3:"What does a blank damage report mean?",
          4:"Could the inspector know that yet?",5:"Which tuning metric should choose the forest?",
          6:"Same budget, 474 more hits",9:"Would you keep the same rule in the West?"}
# Show the evidence that is revealed by choices or steps in the browser.
tables = {
 2:(["NOAA event 262459","Standardised amount","Threshold decision"],
    [["70.00K","$70,000 in 2010","California strong wind"],
     ["Apply annual CPI-U","$100,694 in 2024 dollars","Exceeds $100,000 by about $694"]],[275,277,315]),
 3:(["Forest label policy","Eligible test events","Slots","Recall","AP"],
    [["Known loss only","158,265","7,914","47.0%","0.255"],["Unknown as zero","205,135","10,257","48.5%","0.205"]],[270,210,125,130,132]),
 4:(["When","What can be known?","How we use it"],
    [["Storm begins","Start time and place","Complete duration is still unknown."],
     ["Storm ends","Duration can be calculated","Our retrospective scoring point."],
     ["Survey follows","EF rating may use damage evidence","Exclude EF from the primary ranking."]],[170,320,377]),
 5:(["Forest depth / minimum leaf","Top-5% recall","Average precision"],
    [["18 / 25","44.5%","0.283"],["24 / 10 (selected)","44.7%","0.279"]],[400,220,247]),
 8:(["Forest test cases","Predicted risk","Observed high-loss rate"],
    [["10-20% forecast band (8,621 events)","14.0%","10.9%"],["Wildfires across all bands","14.3%","27.0%"]],[410,190,267]),
 9:(["Model","High-loss cases found","Recall","95% recall interval"],
    [[name,results["west_holdout",m]["hits"],f'{float(results["west_holdout",m]["recall_top5"]):.1%}',interval("west_holdout",m)] for name,m in [("Forest","random_forest"),("Type baseline","baseline"),("Lasso","lasso")]],[183,265,135,284]),
 10:(["Assumption","Inspection slots","Recall","Average precision"],
     [["Known loss, exclude EF","7,914","47.0%","0.255"],["Include surveyed EF","7,914","48.4%","0.294"],["Unknown loss = zero","10,257","48.5%","0.205"]],[330,181,122,234]),
 11:(["Pilot stage","Decision for managers and inspectors"],
     [["At intake","Save the initial report, receipt time and measurements available then."],
      ["Each shift","Compare the forest and event-type rule under local travel and staffing constraints."],
      ["After review","Audit missed hazards and overrides for safety and vulnerable communities."]],[185,682])
}
captions={2:"NOAA supplies event IDs. Census adds population by year and geography. CPI-U puts losses on one price basis. The analysis table contains 924,753 distinct event IDs.",
3:"Of 924,753 records, 540,804 explicitly report zero and 178,502 have unknown loss. Coding unknowns as zero buys 2,343 extra inspections and changes the training labels.",
4:"Fit on 2010-2019, select settings on 2020-2021, evaluate frozen scores on 2022-2024. The archive lacks first-report timestamps. Earlier EDA and baseline summaries included the test period.",
5:"Choose by recall at the inspection budget; AP breaks ties. Type rates provide the baseline. Lasso tests sparse interactions. The forest tests nonlinear splits.",
6:"The forest found 474 more cases than the baseline. The paired recall gain was 11.2 percentage points (95% episode-bootstrap interval 8.7 to 14.3). Lasso found 1,662.",
7:"Across all hazards, 2,238 high-loss events fell outside the forest shortlist. A single national cutoff distributes inspection capacity unevenly.",
8:"The first row groups by forecast probability; the second groups by hazard. Ranking can help triage even when absolute risk needs local checks.",
9:"Training and tuning excluded the West. At the same 1,578 inspections, the type rule found 48 more cases than the forest among 562 high-loss events.",
10:"EF ratings may arrive after dispatch. The missing-as-zero scenario expands both the eligible population and the inspection budget.",
11:"The forest improved retrospective national ranking. The Western reversal supports local validation with timestamped reports before operational use."}
for i,(headline,_,summary,notes) in enumerate(content,1):
    sl=prs.slides.add_slide(prs.slide_layouts[6])
    sl.background.fill.solid()
    sl.background.fill.fore_color.rgb=rgb(paper)
    pdf.setFillColor(HexColor(paper))
    pdf.rect(0,0,960,540,fill=1,stroke=0)
    text(46,20,400,"Storm Events   /   Field study",17,ink,True)
    text(657,23,256,sections[i-1].upper(),12,muted)
    rect(46,51,867,1,line)
    text(46,71,867,titles.get(i,headline),34,ink,True)
    if i==1:
        text(46,185,280,"5 in 100",46,gold,True)
        text(46,254,280,summary,18)
        atlas.seek(0)
        sl.shapes.add_picture(atlas,Pt(358),Pt(145),width=Pt(546),height=Pt(346))
        atlas.seek(0)
        pdf.drawImage(ImageReader(atlas),358,49,546,346)
        text(358,474,550,"Geocoded event starts, contiguous US, 2010-2019. Gold = known high loss.",12,muted)
    elif i in (6,7):
        entries = ([("Baseline shortlist",1509,6405),("Forest shortlist",1983,5931),("All high-loss cases",1983,2238)]
                   if i==6 else [("Tornado",785,89),("Hail",122,440),("High wind",11,124)])
        text(46,140,860,"Gold = high-loss cases found. Bar length uses a common count scale." if i==6 else "Within each hazard: gold = found; grey = missed.",16,muted)
        for j,(name,found,other) in enumerate(entries):
            y=196+j*70
            scale=345/(7914 if i==6 else found+other)
            text(46,y,176,name,18)
            rect(225,y+4,scale*found,15,gold)
            rect(225+scale*found,y+4,scale*other,15,line)
            text(590,y,321,f"{found:,} / {found+other:,}  ({found/(found+other):.1%})",20)
        if i==6:
            text(46,393,866,"Forest precision: 1,983 / 7,914. Forest recall: the same 1,983 / 4,221.",17,gold)
    else:
        bottom=table(*tables[i])
        if i==5:
            text(46,bottom+10,860,"Shallow CART example: among tornado reports in the 1-minute and 20-minute example leaves, 8.7% and 59.9% reached the threshold (training data).",17,gold)
    if i!=1:
        text(46,430,867,captions[i],17,muted)
    speaker="Duong Hue Linh" if i<=3 else "Zhang Yakun" if i<=6 else "Nguyen Le Quynh Nhu"
    rect(46,497,867,1,line)
    text(46,506,830,speaker,12,muted)
    text(877,506,55,f"{i:02d}",12,muted)
    detail={3:"Unknown losses rose from 16.9% in 2010 to 21.5% in 2024. Yakun will explain the modelling and validation decisions.",
            5:"Training CART examples at 1, 4, 10 and 20 minutes have leaf rates of 8.7%, 23.5%, 40.6% and 59.9%. These are observational training rates.",
            6:"National 95% recall intervals: "+", ".join(f"{m}: {interval('main',m)}" for m in ("baseline","lasso","random_forest"))+". Nhu will explain which cases were missed."}
    sl.notes_slide.notes_text_frame.text="\n".join(x for x in (speaker,notes,captions.get(i),detail.get(i)) if x)
    pdf.showPage()
pdf.save()
prs.save(OUT/"storm-damage-slides.pptx")
