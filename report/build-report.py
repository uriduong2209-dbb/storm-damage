"""Render the English course report with reportlab; run from any directory."""
from pathlib import Path
import csv
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Image, Table, TableStyle, PageBreak, Spacer

root = Path(__file__).resolve().parents[1]
rows = list(csv.DictReader((root/"figures/final-results.csv").open()))
story = []
ink, teal = "#172F40", "#006B60"
def para(s, size=11, bold=False, color=ink):
    style = ParagraphStyle("body", fontName="Helvetica-Bold" if bold else "Helvetica",
                           fontSize=size, leading=size*1.34, textColor=colors.HexColor(color), spaceAfter=7)
    story.append(Paragraph(s,style))
def heading(s): para(s,16,True,teal)
def fig(name,caption):
    story.append(Image(str(root/"figures"/name),width=165*mm,height=66.4*mm))
    para(caption,9)
def table(data):
    t=Table(data,hAlign="LEFT")
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor(ink)),("TEXTCOLOR",(0,0),(-1,0),colors.white),("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),("FONTSIZE",(0,0),(-1,-1),11),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#EAF2F2")]),("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6)]))
    story.extend([t,Spacer(1,10)])
para("42.510  /  STATISTICAL LEARNING FOR DATA SCIENCE",10,True,teal)
para("Which storm reports should damage assessors inspect first?",24,True)
para("Zhang Yakun, Duong Hue Linh and Nguyen Le Quynh Nhu",11)
heading("Abstract")
para("State and county emergency managers have limited inspection capacity. We ranked US storm events by the probability that reported property damage reached US$100,000 in 2024 dollars. Among 158,265 test events with known loss in 2022-2024, a random forest found 1,983 of 4,221 high-loss events in its first 7,914 selections. A historical event-type baseline found 1,509. The forest gained 11.2 percentage points in recall (paired 95% episode-bootstrap interval 8.7 to 14.3). In a separate test on a region excluded from fitting, the baseline found more events. These results support a local pilot with timestamped reports and regional validation.")
heading("Question and data")
para("For state and county emergency managers, can basic facts of a reported storm event prioritise US events with at least US$100,000 in property damage? We use the end of an event as the retrospective decision time. The archive records event times but lacks first-report or dispatch timestamps. Consequently, this analysis measures ranking performance with archived fields.")
para("The processed snapshot contains 924,753 NOAA event IDs across the 50 states and DC, 2010-2024. The cleaning log starts with 965,331 raw rows and records zero duplicate IDs. County and forecast-zone records were linked to Census regions. County population was joined by county and year for county-coded records; forecast zones retain state population. Population joins missed 1,162 county events. Original dollar amounts were multiplied by the ratio of the 2024 annual mean CPI-U to the event-year mean.")
para("Zero loss was explicit in 540,804 records. A further 178,502 had missing loss. In the primary analysis we retained known labels, including genuine zeroes. Of the known labels, 26,841 reached the threshold. Missingness varies by office and year, so selective reporting limits generalisation to all storms.")
story.append(PageBreak())
heading("Methods and validation")
para("Training covered 2010-2019, tuning 2020-2021 and testing 2022-2024. The transparent baseline assigned the training prevalence for each event type and the overall training prevalence to unseen types. Two alternatives used event type, Census region, season, start hour, duration, magnitude and log county/state populations. Medians, missingness indicators, encoders and Lasso scaling were fitted on training data. Narrative text, injuries, deaths, loss values and surveyed tornado dimensions were excluded.")
para("L1 logistic regression added type-region and magnitude interactions. Four penalty settings competed. The random forest used 100 trees and three depth/leaf-size pairs. The top-5% recall on the tuning set selected C=1 and depth 24 with at least 10 observations per leaf. Average precision broke ties. A separate depth-three CART provided readable rules. These settings won within the tested grids. For geographic transfer, the entire West was excluded from fitting and tuning, then evaluated in the test years.")
para("Each ranking selected the ceiling of 5% of eligible events, with fixed-seed tie breaking. Recall divides hits by all positive labels; precision divides hits by shortlist size. Average precision (AP) summarises the precision-recall curve. We also assessed Brier score and observed event rates by probability band. We drew 500 bootstrap samples of storm episodes with replacement and recomputed rankings and cutoff budgets. Using identical samples for all models estimates paired differences conditional on the trained models.")
heading("Results at the same inspection budget")
table([["Model","Found","Recall","Precision","AP","Brier"]]+[[n,r["hits"],f'{float(r["recall_top5"]):.1%}',f'{float(r["precision_top5"]):.1%}',f'{float(r["pr_auc"]):.3f}',f'{float(r["brier"]):.4f}'] for r,n in zip(rows[:3],["Type baseline","Lasso","Forest"])])
fig("test-main.png","Figure 1. Recall in 2022-2024 with 95% storm-episode bootstrap intervals. Test prevalence was 2.67%. All three methods selected 7,914 events.")
story.append(PageBreak())
heading("Where prioritisation fails")
para("The forest missed 2,238 of the 4,221 high-loss events. It found 785 of 874 high-loss tornadoes but only 122 of 562 hail events and 11 of 135 high-wind events. A single national cutoff allocates inspection slots unevenly across hazards. These differences warrant review with the affected offices before deciding how to allocate inspectors.")
fig("test-calibration.png","Figure 2. Each point is a nonempty probability band. Below the diagonal the model assigns more risk than is observed. Band sizes and rates are available in final-calibration.csv.")
para("For the forest, the 0.10-0.20 band averaged 14.0% predicted versus 10.9% observed across 8,621 events. Across wildfire records, however, mean predicted risk was 14.3% and observed risk 27.0%. Ranking can assist triage even when absolute risk needs local recalibration.")
heading("Transfer and sensitivity")
table([["Test scenario","Eligible","Baseline recall","Lasso recall","Forest recall"]]+[[title, f'{int(rr[0]["events"]):,}',*[f'{float(r["recall_top5"]):.1%}' for r in rr]] for scenario,title in [("west_holdout","Held-out West"),("with_ef","Include EF rating"),("missing_as_zero","Missing as zero")] for rr in [[r for r in rows if r["scenario"]==scenario]]])
para("On 31,556 held-out Western events, the baseline found 228 of 562 high-loss cases, the forest 180 and Lasso 24. Western region and region-interaction levels had no training examples. Their encoding and shifts in the hazard mix are plausible explanations requiring separate investigation. Adding survey-based EF ratings raised forest AP from 0.255 to 0.294. This estimate uses information that may arrive after dispatch. Treating unknown losses as zero raised forest recall to 48.5% while reducing AP to 0.205; the larger eligible pool changes both the budget and label assumptions.")
story.append(PageBreak())
heading("Discussion and next decision")
para("With known damage and a pooled 5% inspection budget, the forest found 474 additional high-loss events over three test years. Its AP gain over the baseline was 0.132 (paired 95% interval 0.114 to 0.150). The geographic reversal and the number of missed losses limit a nationwide recommendation. A pilot could compare forest and baseline rankings side by side, retain human override, and audit missed high-loss cases by hazard and office.")
para("Historical storm reports omit unreported events. Loss values are estimates; reporting coverage and property exposure differ by region. Damage in dollars also places more weight on expensive assets, so priority should be reviewed alongside vulnerability and safety needs. CPI adjustment supports comparison across years but cannot correct unequal reporting. Population vintages, event magnitude and timing may be revised after an initial report. No causal effect of model-based dispatch was estimated.")
para("The shortlist is pooled across the full test interval. Real teams operate in local batches with travel and timing constraints. Next, evaluate within dispatch windows using timestamped first reports and contemporaneous population estimates. The test years had already appeared in descriptive EDA and baseline output before the final comparison. The model scripts select parameters using the tuning years. Bootstrap intervals describe sampling variation across observed episodes and omit retraining and future reporting shifts.")
heading("Reproducibility and contributions")
para("The repository README lists acquisition and training commands. Run analysis/06_evaluate.py on the frozen score files for test results, calibration bands, subgroup counts and figures. Rebuild this document from report/build-report.py. The stored analysis snapshot defines the reported counts; the downloader can retrieve later NOAA revisions. No individual-level identifiers were used as model features.")
para("The approved division assigned data preparation to Nguyen Phuoc Hao, exploration and baseline to Duong Hue Linh, model fitting and tuning to Zhang Yakun, and evaluation, uncertainty, figures and reporting to Nguyen Le Quynh Nhu. This lists assigned roles. The team should verify actual contributions before submission. AI assistance covered evaluation and presentation code and drafting, as recorded in AI_USE.md.")
heading("Sources")
para("NOAA/NCEI, Storm Events Database, annual details files (2010-2024), ncei.noaa.gov/pub/data/swdi/stormevents/csvfiles/. US Census Bureau, county population estimates, 2019 and 2024 vintages, census.gov/programs-surveys/popest. BLS CPI-U, CPIAUCSL via FRED, fred.stlouisfed.org/series/CPIAUCSL. Source links, access details and transformations are documented in DATA_GUIDE.md.",10)
para("Software: pandas, NumPy, SciPy, scikit-learn and Matplotlib. The project uses scikit-learn average precision, logistic regression, random forest and decision tree implementations (scikit-learn.org).",10)
def footer(c,doc):
    c.setFont("Helvetica",9)
    c.drawString(20*mm,12*mm,"42.510  /  Storm damage prioritisation")
    c.drawRightString(A4[0]-20*mm,12*mm,str(doc.page))
doc=SimpleDocTemplate(str(root/"report/storm-damage-report.pdf"),pagesize=A4,leftMargin=20*mm,rightMargin=20*mm,topMargin=17*mm,bottomMargin=19*mm,title="Which storm reports should damage assessors inspect first?")
doc.build(story,onFirstPage=footer,onLaterPages=footer)
