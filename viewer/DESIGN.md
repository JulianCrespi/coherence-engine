---
version: alpha
name: Coherence Engine judge walkthrough
description: A daylight decision workspace with a dark Relate graph and a separate archive of daily work.
colors:
  primary: "#10263a"
  secondary: "#445c68"
  tertiary: "#50666e"
  neutral: "#f5f7fa"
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

A hackathon judge can follow one North contract amendment from a handoff note through approval to a customer inbox. The judge can remove a graph relationship and rerun the decision. Keep the graph, its consequence, and the next action in the same reading area.

## Colors

Use navy for the graph surface, white for records and teal for actions. Reserve amber for a proposal awaiting approval. Label each state in words.

## Typography

Bricolage Grotesque gives the case title and wordmark their shape. Use the local system sans for controls and evidence. Use monospace for Cypher and source identifiers.

## Layout

Scene navigation spans the header. Place the relationship trace beside the decision and put the selected-node evidence next to the graph. Move the controls into the reading order on small screens. The calendar opens a dedicated, keyboard-accessible organization archive.

## Elevation & Depth

The dark graph field separates relationships from prose. Fine borders group records and source passages. The archive dialog takes focus and dims the background.

## Shapes

Use a circle or icon for a graph entity and a directed connector for a relationship. Keep positions stable when a judge removes the rename link. Give disconnected sources enough space to remain individually selectable.

## Components

The viewpoint switch changes the authorized graph. The decision panel uses the active run’s result. Verifier reads the independent scheduler and inbox. The archive shows attributed daily excerpts from the separate four-week simulation. Keep archive selections local to that view.

## Do's and Don'ts

Show a proposed deadline as a proposal until Operations approves it. Show the actual effect from the independent readback. Keep the recorded Product trial pending. Use native buttons, visible keyboard focus, and touch-friendly graph targets.

## Open Questions

Can a first-time judge reach and explain the North receipt without help on another machine?
