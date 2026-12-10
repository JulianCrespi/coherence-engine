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

Open on Home with the existing glass hero and three equal-width cards for Business, Relate, and Impact. Put the primary North experiment action and secondary Flint Pier story link in the hero. On wide screens, align each card’s lead metric with its title. Tighten the hero spacing on short desktop viewports so the cards and their actions fit together. Give research evidence its own view. Begin with Why, How, and So what. Follow it with a four-layer stack beside one evidence panel. Put the layers above the panel on phones. Open Connect first and give Neo4j Relate the largest layer. Use disclosures for additional cases and the paired study. Keep the cover, five-step timeline, evidence panels, and inline calendar. In the standalone workday archive, place the calendar beside a chronological list and an inspector. Give app records their own view so a source file does not count as a second event. Leave clear gaps between the calendar, timeline, and inspector. Use a soft shadow and a pale highlight to lift the selected record panel. Align the cover text and picture to the same page guides as the chapters. Keep the Day 20 closeout in three columns on wide screens and stack the sections on phones. Keep the current link above the open record on phones and alongside it on wider screens. Give the cover clear space around the title and use a single accent rule beneath it. On desktop, leave at least 40px after a chapter scene before its evidence row.

In the Impact comparison, read each case from the overnight note to the next-day record. Put the two sources side by side on desktop and stack them in that order on phones. State the recorded outcome next to the follow-up.

Use the depot, sensor, and character images as cues where the judge meets the work. Captions identify the subject and role. The North portrait shows Maya, the Delivery lead.

<!-- Maya portrait generated with the built-in image tool using this prompt.
Use case: photorealistic-natural. Create a landscape 3:2 environmental portrait of Maya, the fictional new Delivery lead at an industrial refrigeration sensor company, for the Coherence Engine casebook. Show one original person, a woman in her late thirties with dark brown hair tied back, in an understated slate-blue work shirt, thoughtfully reviewing a paper handoff beside her workstation. Her face is central, unobstructed and large enough to read in a square thumbnail; her eyes are directed down toward the handoff. Show shoulders and a little of the muted industrial office. Quiet editorial realism, cool natural window light, candid expression, restrained blue-gray palette and a small warm practical light. Match the existing casebook's photographic mood while giving Maya her own face and setting. Subtle background blur. No legible text, logos, watermarks, artificial overlays, digital graph, or posing for the camera.
-->

Use the same dark graph surface, labeled nodes, and visible edges for live graphs and the previews on Home, Research, and the Browser launcher. In the Home hero, let judges remove and restore North’s rename link. Keep both nodes in place as the verified target disappears and returns. Use a short edge transition when the viewer allows motion. Keep the preview beside the introduction on desktop and below it on phones. Pair each diagram with the evidence it describes.

## Elevation & Depth

Light the desktop from the upper left. Fade white into cool blue across the page and keep the shadows cool and soft. Put a clean white highlight on the upper edge of glass. Use cyan `#79badd` and violet `#a79aeb` for the rims where layers separate.

Set the photograph over two offset panes. Blend additive cyan and violet across the lower pane and keep the strongest reflections beneath the photograph. Carry those colors through the source and target of the current Relate connection. Keep the graph glow close to the selected node and use amber for selected proposals.

Use 91% frost and backdrop blur on the pinned desktop masthead and pinned mobile graph. Use opaque frost for reduced transparency. Keep the records on solid white and keep a gap between the desktop masthead and pinned evidence graph.

Use the Research evidence view as the visual reference across the casebook. Use a restrained cyan `#cdeafb` and lilac `#e1daf8` wash to group related work and near-white paper to foreground individual records. Give controls and adjacent cards a shallow shadow. Use a broader, softer shadow for the surrounding panel. The dark graph remains the strongest element inside an evidence group.

The labeled Collective Intelligence reference arranges Capture, Connect, Reason, and Discover as a stack. Give the four Home layers white rim lights and staggered depth. Use the brightest cyan-to-violet wash on Connect and keep the evidence on a near-white surface. In the comparison, use the reference’s violet and cyan glass rims to distinguish the overnight analysis from the follow-up. Join them with a narrow lit edge for the Relate retrieval. Keep the layers flat and the text on near-white so judges can read the records at a glance.

## Shapes

Use two interlocking loops for the project mark. Use a cyan beacon for Aster Harbor and a violet pier crane for Flint Pier. Give company badges a white upper rim and a tinted base. Pair each fictional organization’s mark with its role when the page first introduces it. Use matching site badges for North and South. Give the canvas-fitting mark transparent outer space so it works in the header and favicon. Use restrained rounding for panels and tighter corners for document controls. Use directed connectors and clear node shapes in graphs. Keep node positions stable when a judge removes a link.

## Components

The header gives every section a direct link. Home and North experiment lead, followed by Flint Pier story, Workday archive, Neo4j Browser, and Research evidence. Highlight the active section. Keep the links in one row on wide desktops and use two rows on phones. On Pages, the launcher opens the read-only archive in a separate tab with a prefilled query. In the case, record buttons reveal new connections while keeping earlier ones available. Use violet to identify a newly revealed link. Keep the existing 320 ms reveal and honor reduced motion. In the closeout, put temporary operator coverage and the agreed Support owner first. Show the Relate topic and pending work in adjacent sections. In North, place the original passages and rename controls beside the live Relate graph on wide screens. Stack the graph directly after the controls on phones. Keep the three scenario outcomes in view and highlight the active one. Keep the graph and role views visible. Put the graph beside the records in each Flint Pier chapter and open the connection history by default. Show one rename control beside the resolved job. Place Verifier’s inbox and schedule before its graph. Move focus and scroll to the receipt when the judge selects it.

In the workday archive, start on November 24. Show the total event count, source file count, and number of team plans. Label the recorded date when an event crosses the simulator’s assigned day. Keep the full event data and its archived source files discoverable from the inspector. Use names and types to filter the chronology. Open the full day on the standalone route and make it expandable inside a story chapter.

## Do's and Don'ts

Use the gradient on the mark and cover accent. Use solid indigo under button text. Keep native app marks and the fictional companies’ identities distinct. Identify people by their role on first mention. Introduce products, services, and internal terms in plain language. Preserve the original wording of archived records. Preserve generous gutters and visible keyboard focus. Show pending publications and unverified outcomes in the archived terms. Use 4.5:1 contrast for normal text and 3:1 for large text and essential graphics.

## Open Questions

Can a first-time judge trace the Flint Pier handoff and explain the North receipt without help?
