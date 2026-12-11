---
version: alpha
name: Coherence Engine
description: A cool, light visual system for the Coherence Engine casebook and Relate walkthrough.
colors:
  primary: "#191f32"
  muted: "#45546e"
  canvas: "#f6f8fd"
  paper: "#ffffff"
  frost: "#eef2fc"
  selected: "#e6eaff"
  line: "#d5deed"
  control: "#7381a7"
  action: "#4240b4"
  actionHover: "#312f91"
  stage: "#191f3a"
  stageText: "#dce6ff"
  signal: "#a1e6fe"
  pending: "#795021"
  pendingSurface: "#fcf3e4"
  verified: "#00665c"
  verifiedSurface: "#e5f5ef"
  unresolved: "#973e2d"
  unresolvedSurface: "#fff1ed"
typography:
  display:
    fontFamily: Instrument Sans
    fontSize: 48px
    fontWeight: 700
    lineHeight: 1.05
    letterSpacing: -0.035em
  body:
    fontFamily: Instrument Sans
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.5
  navigation:
    fontFamily: Instrument Sans
    fontSize: 14px
    fontWeight: 620
    lineHeight: 1.2
  navigationCompact:
    fontFamily: Instrument Sans
    fontSize: 13px
    fontWeight: 620
    lineHeight: 1.2
rounded:
  panel: 12px
  evidenceRecord: 15px
  evidenceGroup: 20px
  control: 7px
spacing:
  control: 12px
  panel: 20px
  section: 32px
components:
  workspace:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.primary}"
  divider:
    backgroundColor: "{colors.line}"
  controlOutline:
    backgroundColor: "{colors.control}"
  record:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.primary}"
    rounded: "{rounded.panel}"
  context:
    backgroundColor: "{colors.frost}"
    textColor: "{colors.muted}"
  selected:
    backgroundColor: "{colors.selected}"
    textColor: "{colors.action}"
  graph:
    backgroundColor: "{colors.stage}"
    textColor: "{colors.signal}"
  graphCaption:
    backgroundColor: "{colors.stage}"
    textColor: "{colors.stageText}"
  action:
    backgroundColor: "{colors.action}"
    textColor: "{colors.paper}"
    rounded: "{rounded.control}"
  actionHover:
    backgroundColor: "{colors.actionHover}"
    textColor: "{colors.paper}"
  pending:
    backgroundColor: "{colors.pendingSurface}"
    textColor: "{colors.pending}"
  verified:
    backgroundColor: "{colors.verifiedSurface}"
    textColor: "{colors.verified}"
  unresolved:
    backgroundColor: "{colors.unresolvedSurface}"
    textColor: "{colors.unresolved}"
---

## Overview

The *Coherence Engine · Collective Intelligence* reference uses interlocking loops, ink-dark type, cool whites, and a graph suspended over translucent plates. The open space gives the mark and title equal clarity. The glass layers and glow give depth to the network. Translate those cues to an interactive casebook for first-time judges. The cover and the Relate graph carry the strongest brand expression.

## Colors

Use ice white for the canvas, white for records and frost for grouped context. Use ink for headlines and slate for supporting copy. Use indigo for interactive states and focus. Run the gradient from cyan `#04cade` through blue `#4059f8` to violet `#862bf2` on the project mark and cover accent. Reserve the saturated cyan for the dark graph and decorative accents. Use amber for pending work, teal for verified results, and rust for unresolved states. Pair each status color with a text label. Use the line token for separators and the control token for boundaries that users need to identify.

## Typography

Use Instrument Sans across the site. Give the wordmark and headings more weight than body text and use `-.038em` tracking for the main desktop headlines. The viewer serves both subsets locally with their SIL Open Font License. Use monospace for Cypher, source IDs, and typed relationships. Keep the cover headline compact and give explanatory text a comfortable line length.

## Layout

Give each route one job. Start with the decision a visitor can make, then show the evidence that supports it.

- **Home** leads with how one team can reuse another team’s work. Pair the knowledge factory on Relate with Maya’s 24-hour deadline and the 48-hour schedule. Offer the captioned film and the North experiment together. Give the external Devpost entry its own row. Keep the archive, rename test and independent receipt visible on a short desktop.
- **North** keeps the current role, step and next action together. Let the visitor remove the rename or withhold approval before inspecting the independent receipt. Keep the two source passages reachable across the relationship test. Separate the detailed graph and monthly schedules from the decision.
- **Flint Pier** follows Jules from a misleading temperature reading to an escalation owner. Use the two clocks to explain the timing problem. Each chapter leads with a dated record, its author, and who acts next. Visitors can open the remaining evidence and see how the graph grows under that chapter’s cutoff.
- **Workday** opens with the source and agent assignment expanded. Keep adjacent dates within reach. Let visitors expand the calendar and full activity. Distinguish the simulated workday from the source timestamp.
- **Neo4j Relate** opens with Imani’s two reports. Pair the stored passage vectors with the three directed links that establish the recurrence. Keep the source note, typed properties, evidence path, community sizes and Cypher visible as the visitor scrolls. Use the query selector for further investigation. Keep all twelve questions in **Favorites → Aster Harbor questions**.
- **Research** reports the paired outcomes and unassessed cases first. Keep the graph model, employee workflow, four-stage Tideglass trace, and overnight examples available for deeper reading.

## Elevation & Depth

Photographs identify the person, workplace or instrument involved in a decision. Maya’s Home image is an AI-generated illustration based on her existing fictional portrait. Source passages, graph edges and inbox records supply the evidence.

Use dark surfaces for graph relationships and white for the work being reviewed. Reserve shadows for grouping and keep text over solid backgrounds or a high-contrast caption. Use type and spacing to distinguish supporting material from the current decision.

## Shapes

Use two interlocking loops for the project mark. Use a cyan beacon for Aster Harbor and a violet pier crane for Flint Pier. Give company badges a white upper rim and a tinted base. Pair each fictional organization’s mark with its role when the page first introduces it. Use matching site badges for North and South. Give the canvas-fitting mark transparent outer space so it works in the header and favicon. Use restrained rounding for panels and tighter corners for document controls. Use directed connectors and clear node shapes in graphs. Keep node positions stable when a judge removes a link.

## Components

Home and the Relate showcase use Neo4j’s transparent RGB logo on light surfaces. The viewer icon file contains the official artwork from the Neo4j Logo collection. Keep its original geometry, colors and clear space. [Logo guidelines](https://neo4j.design/40a8cff71/p/885563-logo) · [Asset collection](https://neo4j.bynder.com/share/9CCA5D86-122D-4D8F-8FF824C306847BC3/?viewType=grid)

The header links all six sections and identifies the active one. On narrow screens, the Sections button reveals those links. Escape closes the list and returns focus to the button.

Load the film when the viewer selects **Watch the demo**. Use native media controls inside a labeled dialog. Keep the transcript, chapter links and Close control outside the picture. Closing the dialog stops playback and leaves the experiment untouched.

Keep graph nodes stationary when a relationship changes. Put the state in text beside the changed edge. Indicate the active North step in text and visually. After receipt inspection, place keyboard focus on the receipt heading. Where a visitor can continue, describe the action with its object.

In Neo4j Browser, show archive loading progress before enabling Run. Let a judge inspect, edit and rerun the starter in the native editor. Preserve their saved queries and folder changes across visits.

Show the vector index score separately from recorded relationships. Put each vector on the same color scale and let visitors compare corresponding coordinates. Draw one mark per member of each offline Leiden community. Identify records and concepts by shape. Label the examples from actual members when multiple groups share a name.

Give vector, local and global search the same visual weight. Show their different inputs and outputs together before the cited answer. Explain the cutoff and any count discrepancy. Distinguish prewritten answers from runnable evidence queries.

Use ENG-124 as the shared example. Pair the Slack seed with its nearest passage, the Jira key with its description and latest comment, and the global query with matching communities. Label day 6 explicitly. Zero local matches and an unavailable global index mean different things.

On day 20, account for all 21 text matches. Show the 18 and 2 grouped passages beside the Datadog alert outside the index. Link the answer to the comment that supports it. Keep a deployment claim out of the answer unless a source confirms it.

Reload `#relate/graphrag` and each runnable example on a short screen. After fonts and charts settle, the sticky header must leave the target heading visible.

Keep the selected question, URL, Cypher and Browser launch in sync. Open direct question links at the editor. The opening case keeps its own launch link.

Give the graph room to arrange a new result. Once a judge drags a node, keep its neighbors where they were and redraw the attached edges. Keep native zoom, pan, expansion, properties and result views available. Use the Browser’s own theme and control names inside the workbench.

## Do's and Don'ts

Use the gradient on the mark and cover accent. Use solid indigo under button text. Keep native app marks and the fictional companies’ identities distinct. Identify people by their role on first mention. Introduce products, services, and internal terms in plain language. Preserve the original wording of archived records. Preserve generous gutters and visible keyboard focus. Show pending publications and unverified outcomes in the archived terms. Use 4.5:1 contrast for normal text and 3:1 for large text and essential graphics.

## Open Questions

- Can a first-time judge trace the Flint Pier handoff to its owner?
- Can the judge explain who approved the North repair and who verified the receipt?
- Can the judge find and run a second graph question without help?
