# Three-person class presentation

The [editable PowerPoint](storm-damage-slides.pptx) includes speaker notes in English. The footer on each slide identifies the speaker in both the PowerPoint and the [presentation PDF](storm-damage-slides.pdf).

## Rehearsal schedule

Allow 13 minutes 30 seconds. Each presenter covers one block of slides, with two handoffs.

| Slides | Speaker | Time | Topics |
|---|---|---|---|
| 1–3 | Duong Hue Linh | 3 min 30 sec | Introduce the inspection decision, explain how the three data sources fit together, and distinguish recorded zero loss from unknown loss. |
| 4–6 | Zhang Yakun | 4 min 30 sec | Explain the time split, model choices, and tuning criterion. Show how the forest found 474 additional high-loss events with the same inspection budget. |
| 7–11 | Nguyen Le Quynh Nhu | 5 min 30 sec | Discuss missed hail events, probability calibration, the held-out West, and two sensitivity analyses. Close with the proposed local pilot. |

## Handoffs and rebuilding the slides

The PowerPoint notes on slides 3 and 6 include the English handoff lines. To rebuild the deck from the [source file](build-slides.py), run `python slides/build-slides.py` from the project root.

## Offline HTML presentation

Open the [HTML deck](storm-damage-slides.html) in a browser. Use the arrow keys or on-screen buttons to move between slides and reveal steps. The dropdown jumps to a slide. Press **F** to toggle full screen or **N** to show or hide the English speaker notes. The notes appear in the projected window.

Slides 3, 5, and 9 invite the audience to choose how to handle unknown losses, which tuning metric to use, or which ranking to deploy in the West. Select an option to reveal the measured outcome. Orange feedback explains the trade-off. The correction button switches to the alternative result and updates the bar lengths. **Replay** resets the question, and **Inspect the project evidence** opens the underlying comparison. Animations respect the browser's reduced-motion setting.

The cover map plots 369,194 training records from 2010–2019 with start coordinates in the contiguous United States. Light dots mark event starts. Warm dots mark events with known property losses of at least $100,000 in 2024 dollars. Points can overlap, and reporting coverage affects their density. Each research section uses a two-column layout that stacks vertically on narrow screens.

On slide 5, expand the shallow CART decision tree example and choose among four tornado durations to see the share of high-loss events in each corresponding training leaf. Slide 6 opens with a three-step animation. Click **Play** or press the right arrow to compare baseline and forest hits at the same budget, then switch the denominator to see recall. Expand the comparison to view confidence intervals for all three methods.

Slide 2 follows a 2010 loss estimate through inflation adjustment to show how it crossed the threshold. Slide 4 uses an event timeline to show when a tornado rating becomes available. Slide 9 asks the audience to predict which model wins in the West before revealing the hit counts. On these slides, click **Play** for automatic playback or press the right arrow to advance one step at a time. Changing slides stops the animation.
