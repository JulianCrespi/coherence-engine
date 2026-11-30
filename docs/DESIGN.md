# Coherence Engine viewer design

## Judge replay

The graph is the main reading surface. A dark scene rail keeps the three story moments visible. A pale map field holds the relationships, and one evidence pane explains the selected node.

Use Avenir Next for controls and Georgia for scene titles. Use ink navy for text, ocean teal for the selected scene and actor, violet for decisions, and green for the verified receipt. Show type labels alongside color.

Select an evidence node without leaving the scene. In Respond, switch among Delivery, Legal, and Verifier. Each view draws only its replay projection. The Verifier presents scheduler and inbox state. Dashed edges indicate a comparison, an unsigned review, or a shared origin.

On smaller screens, put the scene rail across the top and the inspector under the graph. Keep a readable list of relationships for keyboard and screen reader use. Use the replay status to distinguish the original recorded model calls from the fresh Relate and simulator run.

## Live North comparison

Show Maya’s name, Delivery role, and knowledge cutoff over the question. Place the Commercial Ops finding next to the deadline it changes. Provide one **Ask Both** action for the shared question.

Show the two live answers side by side on wider screens and stack them on smaller screens. Give both answers equal space. Use the teal tint to identify the Relate answer. Put source passages and dated observations in expandable controls. Show the model, completion state, and input and output tokens. [Run the North slice](history/README.md#try-ask-both-as-maya)

## Research readback

For receiver views, label order by the clock that produced it. Show the
native consequence before the receiver acts and keep the decision visible
as a separate state. The receiver replay illustrates this evidence boundary.
[Receiver readback](../research/pilots/orgforge-paired/RECEIVER-READBACK.md)
