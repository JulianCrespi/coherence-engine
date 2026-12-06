---
version: alpha
name: Coherence Engine judge walkthrough
description: An interactive company casebook spanning twenty workdays and a hands-on customer notice experiment.
colors:
  primary: "#142b38"
  secondary: "#445c68"
  tertiary: "#50666e"
  neutral: "#f7f6f1"
  surface: "#ffffff"
  stage: "#11263c"
  action: "#006b63"
  signal: "#91e6d3"
typography:
  h1:
    fontFamily: Bricolage Grotesque
    fontSize: 48px
    fontWeight: 700
    lineHeight: 1.05
    letterSpacing: -0.035em
  body:
    fontFamily: system-ui
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.5
rounded:
  panel: 12px
spacing:
  control: 12px
  panel: 20px
  section: 32px
components:
  graph:
    backgroundColor: "{colors.stage}"
    textColor: "{colors.signal}"
    rounded: "{rounded.panel}"
  action:
    backgroundColor: "{colors.action}"
    textColor: "{colors.surface}"
  workspace:
    backgroundColor: "{colors.neutral}"
    textColor: "{colors.primary}"
  evidence:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.secondary}"
  caption:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.tertiary}"
---

## Overview

Introduce Aster Harbor through the Flint Pier freshness incident. Follow Jules from his first warning to the handoff and its next-day consequences. The judge can remove a graph relationship and rerun the decision. Keep the graph, its consequence, and the next action in the same reading area.

## Colors

Use navy for the graph surface, white for records and teal for actions. Reserve amber for a proposal awaiting approval. Label each state in words.

## Typography

Bricolage Grotesque gives the case title and wordmark their shape. Use the local system sans for controls and evidence. Use monospace for Cypher and source identifiers.

## Layout

The global header links the case, workday archive, North notice test and optional official Neo4j Browser. Place the relationship trace beside the decision and put the selected-node evidence next to the graph. Move the controls into the reading order on small screens. Every day on the chapter timeline opens a milestone or an original daily work record. A return link restores the chapter.

## Elevation & Depth

The dark graph field separates relationships from prose. Fine borders group records and source passages. The depot and close-ups of its sensor and receiver introduce the incident. Readers choose each opening shot. Chapter illustrations identify people at work beside the source records. The clock exercise sets its timestamps, offset and cutoff in HTML. App icons identify native records and a separate icon marks each assigned agent.

## Shapes

Use a circle or icon for a graph entity and a directed connector for a relationship. Keep positions stable when a judge removes the rename link. Give disconnected sources enough space to remain individually selectable.

## Components

The viewpoint switch changes the authorized graph. The decision panel uses the active run’s result. Verifier reads the independent scheduler and inbox. The Flint Pier chapters pair source passages with day-bounded native links. The decision graph stays beside the record on wide screens. On phones, a sticky preview shows the current connection and opens the accumulated graph. New links trace from their source in about 320 milliseconds. Reduced-motion mode and keyboard activation show the change immediately. Highlight the open record and keep earlier connections available for inspection. Moving back restores the earlier day’s cutoff. The ending distinguishes agreed ownership, temporary coverage and open publication.

## Do's and Don'ts

Show a proposed deadline as a proposal until Operations approves it. Show the actual effect from the independent readback. Keep the recorded Product trial pending. Use native buttons, visible keyboard focus, and touch-friendly graph targets.

## Open Questions

Can a first-time judge reach and explain the North receipt without help on another machine?
