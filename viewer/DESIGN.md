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

Introduce Aster Harbor and its customer through the Flint Pier freshness incident. Follow Jules from his first warning to the handoff and temporary Support coverage. Each chapter leads with the decision, identifies the next person to act, and shows the archived Relate connection behind that action. End with a separate North test where the judge can remove a relationship and rerun the decision.

## Colors

Use warm paper for the case, teal for actions and a dark caption band for illustrations. Give the sensor maker and customer distinct marks. In the North test, use navy for the graph and amber for a proposal awaiting approval. Label each state in words.

## Typography

Bricolage Grotesque gives the case title and wordmark their shape. Use the local system sans for controls and evidence. Use monospace for Cypher and source identifiers.

## Layout

Keep the case story in the main navigation. Group the standalone archive, North test, and official Neo4j Browser under Explore. Use one five-step timeline for the case. Open the 20-workday calendar inside the chapter and keep its selected day when the judge closes it. Put source records, the accumulated graph, and agent assignments behind disclosures. On small screens, place the illustration after the headline and before the next action.

## Elevation & Depth

Use one large illustration per scene, with a concise caption for the person and team. Use light borders to group the current connection and deeper evidence. The optional simulation orientation includes the depot, the outage, and a two-clock exercise. App icons identify records. A separate icon marks each assigned agent.

## Shapes

Use a circle or icon for a graph entity and a directed connector for a relationship. Keep positions stable when a judge removes the rename link. Give disconnected sources enough space to remain individually selectable.

## Components

The North test uses the active run’s result. Verifier reads the independent scheduler and inbox. In the Flint Pier case, opening a source updates the next action and the current Relate connection. The evidence panel keeps the decision graph beside the record on wide screens. On phones, a sticky preview shows the current connection and opens the accumulated graph. New links trace from their source in about 320 milliseconds. Reduced-motion mode and keyboard activation show the change immediately. Moving back restores the earlier day’s cutoff. The Day 20 closeout leads with the contact available to the customer. Show the shared Relate topic across the meeting decision, temporary coverage, and Jira task. Keep pending checks, publication, and unverified resolution together.

## Do's and Don'ts

Show a proposed deadline as a proposal until Operations approves it. Show the actual effect from the independent readback. Keep the recorded Product trial pending. Use native buttons, visible keyboard focus, and touch-friendly graph targets.

## Open Questions

Can a first-time judge reach and explain the North receipt without help on another machine?
