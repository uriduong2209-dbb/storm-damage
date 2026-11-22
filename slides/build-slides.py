"""Build the editable presentation and its PDF handout from the same slide content."""
from pathlib import Path
from textwrap import wrap
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor

root=Path(__file__).resolve().parents[1]
out=root/"slides"
# Heading, visual or large statistic, explanatory text, speaker cue.
slides=[
("Which storm reports should inspectors visit first?", "5%", "State and county emergency managers have a limited inspection budget. Can the basic facts of a reported storm help them find events with at least $100,000 in property damage?", "Opening / 1 minute. Introduce the audience and ask what makes an inspection valuable. Explain the use of 2024 dollars. Frame the project as retrospective prioritisation."),
("One event ID connects three public sources", "924,753", "NOAA provided storm records. Census supplied county and state population. CPI-U put reported losses on a common 2024 price basis. Each row represents one event in the 50 states or DC.", "Data / 1.5 minutes. Explain county versus forecast zone and why county population is absent for zones. Describe the inclusion rules, duplicate check and the frozen processed snapshot."),
("Unknown damage changes the population", "19.3%", "178,502 events had missing property damage. Another 540,804 explicitly recorded zero. The primary analysis uses known outcomes. A second analysis treats unknown losses as zero.", "Data quality / 1 minute. Discuss variation across offices and years. Mention the outcome threshold and risk of under-representing poorly reported events."),
("Earlier years determine every model choice", "2010-19  /  2020-21  /  2022-24", "Train on the earliest decade, tune the inspection ranking on the next two years and evaluate frozen scores on the last three. A separate transfer test excludes the entire West during training and tuning.", "Methods / 1.5 minutes. Describe medians, encoders, scaling and the separate West tuning. Explain that earlier descriptive EDA and baseline summaries included the test period."),
("Three rankings compete for the same slots", "7,914 slots", "Baseline: historical loss rate by event type. Lasso: sparse type, region and magnitude interactions. Forest: 100 trees with nonlinear splits. All three receive the same 5% inspection budget.", "Models / 1.5 minutes. Describe C=1 and depth 24, minimum leaf 10. Grid winners were selected by recall with AP breaking ties. The separate depth-three CART offers a readable rule."),
("The forest found 474 additional high-loss events", "test-main.png", "Of 4,221 high-loss events, the baseline found 1,509, Lasso 1,662 and the forest 1,983. Forest precision reached 25.1%. The paired recall gain was 11.2 points (95% interval 8.7 to 14.3).", "Results / 1.5 minutes. Explain the bars as 500 episode-bootstrap intervals. Each storm episode can contain several records. Shared draws preserve paired differences. Forest AP was 0.255 versus 0.123 for the baseline."),
("The national ranking missed most high-loss hail", "122 of 562", "The forest found 785 of 874 high-loss tornadoes and 11 of 135 high-wind events. Across all hazards it missed 2,238 high-loss cases. A single cutoff distributes inspection slots unevenly.", "Failure analysis / 1 minute. Give both numerators and denominators. Discuss which hazard types could be underserved and why missed cases should be reviewed."),
("Absolute probabilities need local checks", "test-calibration.png", "In the forest's 10-20% forecast band, predicted risk averaged 14.0% and observed risk was 10.9%. For wildfires, the mean forecast was 14.3% against an observed 27.0%.", "Calibration / 1 minute. Describe the diagonal and probability bands. Distinguish a useful ordering from well-calibrated absolute probabilities."),
("The baseline led in the held-out West", "test-west_holdout.png", "On 31,556 Western events, the baseline found 228 high-loss cases, the forest 180 and Lasso 24. Regional interactions had no Western training examples.", "Transfer / 1.5 minutes. Stress that all three were refitted without the West. Changes in event mix and unseen categories are possible explanations; the experiment does not isolate their effects."),
("Two sensitivity checks bound the interpretation", "47.0%  /  48.4%  /  48.5%", "Forest recall under the primary, EF-included and missing-as-zero analyses, respectively. EF can arrive after a damage survey. Assigning unknown losses to zero changes the population and shortlist size.", "Sensitivity / 1 minute. AP was 0.255, 0.294 and 0.205 respectively. Describe leakage and selective recording. Avoid interpreting the higher recall in isolation."),
("Pilot the ranking with local dispatch teams", "474 more found", "Use the forest alongside the event-type baseline in a local pilot. Collect timestamped initial reports, rank within real dispatch windows and audit missed cases by hazard and office before operational use.", "Conclusion / 1 minute. Explain that a national pooled shortlist is an approximation. Discuss privacy, local exposure, human override and fairness. Invite questions on the geographic reversal."),
]
prs=Presentation()
prs.slide_width,prs.slide_height=Inches(13.3333), Inches(7.5)
pdf=Canvas(str(out/"storm-damage-slides.pdf"),pagesize=(960,540))
pdf.setTitle("Storm damage prioritisation")
for i,(title,visual,body,notes) in enumerate(slides,1):
    sl=prs.slides.add_slide(prs.slide_layouts[6])
    def label(x,y,w,h,text,size,color="#183444",bold=False):
        shape=sl.shapes.add_textbox(Inches(x/72), Inches(y/72), Inches(w/72), Inches(h/72))
        tf=shape.text_frame
        tf.word_wrap=True
        tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
        p=tf.paragraphs[0]
        run=p.add_run()
        run.text=text
        run.font.name="Arial"
        run.font.size=Pt(size)
        run.font.bold=bold
        run.font.color.rgb=RGBColor.from_string(color[1:])
        font="Helvetica-Bold" if bold else "Helvetica"
        pdf.setFillColor(HexColor(color))
        pdf.setFont(font,size)
        line=""
        offset=0
        for word in text.split():
            trial=(line+" "+word).strip()
            if line and pdf.stringWidth(trial,font,size)>w:
                pdf.drawString(x,540-y-size-offset,line)
                offset+=size*1.25
                line=word
            else:
                line=trial
        pdf.drawString(x,540-y-size-offset,line)
    label(48,27,820,22,"42.510   /   STORM DAMAGE PRIORITISATION",12,"#007768",True)
    label(48,72,865,95,title,32,bold=True)
    if visual.endswith(".png"):
        img=str(root/"figures"/visual)
        sl.shapes.add_picture(img, Inches(86/72), Inches(153/72),width=Inches(690/72),height=Inches(260/72))
        pdf.drawImage(img,86,127,width=690,height=260)
        label(48,419,866,88,body,18)
    else:
        label(48,178,865,100,visual,48,"#007768",True)
        label(48,295,840,175,body,24)
    speaker = "Duong Hue Linh" if i <= 3 else "Zhang Yakun" if i <= 6 else "Nguyen Le Quynh Nhu"
    label(48,508,850,20,f"LS02  /  GROUP 1     |     {speaker}",10,"#5B707C")
    label(882,508,50,20,f"{i:02d}",10,"#5B707C")
    handoff = {3: "Yakun will explain how we trained and compared the models.",
               6: "Nhu will show which events we missed and where the ranking struggled."}
    sl.notes_slide.notes_text_frame.text = speaker + "\n" + notes
    if i in handoff:
        sl.notes_slide.notes_text_frame.text += "\n" + handoff[i]
    pdf.showPage()
pdf.save()
prs.save(out/"storm-damage-slides.pptx")
