# ADR-193: Give Relate Daydreamer’s organizational memory capabilities

**Status**: Proposed

**Date**: 2026-11-27

**Category**: graph-memory

**Complexity**: Complex

## Context

Coherence Engine needs to recover what an organization knew, when it knew it,
who could use it, and what happened after a decision. OrgForge’s native
relationship weight measures modeled interaction. Aster Harbor also supplies
messages, meetings, issue state changes, documents, and records of work.

Daydreamer already separates asserted knowledge from derived retrieval state.
Its memory MCP provides temporal, evidence, and semantic retrieval. Candidate
links, qualified observations, and operational traces have different authority.
Relate must preserve these contracts as its organizational vocabulary grows.
ADR-136 ·
ADR-139 ·
ADR-172 ·
ADR-173 ·
ADR-190

## Decision

Adopt **capability parity with independent verification**. Use an isolated native
Relate graph and a memory adapter. Each Daydreamer capability needs a mapping,
a positive test, and a negative control before it earns a parity claim.

1. **Keep evidence addressable.** Capture source identity, revision or digest,
   selector, and clocks. Give each observation a witness. Keep the meeting,
   transcript, utterance, decision, action, and resulting record independently
   addressable. Retain unknown references and provider-specific semantics.
2. **Keep time and authority explicit.** Preserve assigned simulation time,
   occurrence, source record time, knowledge/acquisition time, and validity.
   Queries declare effective-at and known-by independently of present
   authority. Use current grants for access, even when reading past knowledge.
   An unknown acquisition is ineligible for knowledge-at outside a declared
   replay-clock contract. Keep evaluator data outside agent tools.
3. **Use reproducible retrieval.** Reuse Jina v3 at 256 dimensions for the pilot.
   Combine lexical and semantic entry with evidence traversal. Build Leiden
   discovery groups from meaningful links. Derive lexical statistics,
   candidate sets, witness paths, communities, and caches within the eligible
   temporal and permission scope. Bind derived state to the input manifest,
   policy revision, cutoff, and recipe. Invalidate scope after revocation.
4. **Make the knowledge factory inspectable.** Separate capture, versioned
   evidence, ontology, retrieval, worker flags, curator proposals, authorization,
   action receipts, and evaluation. Resolve the caller from trusted runtime context.
   Bind approval to an immutable revision, target, operation, and audience at commit.
   Persist the outbox atomically, recheck revocable authority at dispatch, and
   use a stable effect id. Keep the effect receipt separate from the proposal.
5. **Verify tool and workflow contracts.** Mirror Daydreamer’s observable
   behavior where useful. Preserve names where the inputs, results, and
   permission semantics match. Use explicit Relate-only names for partial
   contracts. Keep operator maintenance distinct from principal-facing tools.
6. **Track connector authority outside the graph.** Authenticate each provider
   separately. Resolve a trigger to a permissioned record version. Treat
   revocation, missed events, and unknown deletions as distinct outcomes.
   Source content and provider events cannot grant new authority.

Julián owns acceptance and permission to connect live accounts or activate
automated external effects. The Coherence Engine handoff owns pilot readback.
The frozen archive and pilot artifacts remain separate from the public demo
and the Daydreamer production graph.
[ADR-192](ADR-192-coherence-engine-session-governance.md)

## Alternatives

| Approach | Strength | Cost or risk |
| --- | --- | --- |
| Use the Daydreamer Neo4j graph directly | Reuses the existing runtime, indexes, and tools. | Couples replay to personal production memory and its governance. |
| Maintain a flat evidence register | Simple capture, stable identifiers, inexpensive exact lookup. | Multi-record responsibility and temporal dependency queries require explicit joins. Preserve it as a credible comparison. |
| Copy labels and expose general Cypher | Fast route to familiar symbols and exploratory queries. | Preserves syntax while delegating authority, evidence, and cutoff semantics to callers. |
| Isolated Relate with a verified adapter | Preserves native graph traversal and makes parity measurable. | Requires conformance tests, policy design, and explicit coverage per tool. |

## Qualification and consequences

The Aster Harbor pilot supplies an archive replay, source-local evidence reads,
a day index, Jina passage vectors, a Leiden projection, and an operator viewer.
It does not establish production account visibility or improved organizational
decisions. Use an authorization-matched flat comparator before assigning a
measured gain to graph topology.

Relate 1.2.0 can persist native cosine indexes. An unrestricted vector limit
can admit a higher-scoring ineligible hit and hide the eligible record.
The pilot’s exact cosine path ranks eligible evidence, with no automatic authority grant. The locked
single-file store requires sequenced writer and independent reader opens.
[Python package](https://pypi.org/project/relate-db/1.2.0/#transactions) ·
[Relate filter behavior](https://relatedb.ai/docs/reference/changelog/#130) ·
[Relate file locking](https://relatedb.ai/docs/guides/operate/two-processes-one-store/)

| Acceptance slice | Evidence required |
| --- | --- |
| Source and symbol admission | Frozen census, hash readback, relation domain/range constraints, stable identity, and missing-reference witness. |
| Temporal and access behavior | Earlier and later cutoffs, late corrections, unknown acquisition, denied bridges, and warm caches after revocation. |
| Retrieval | Source-backed local and global responses, pre-limit eligibility, stale-index rejection, and evidence delivered to the consumer. |
| Durable writes and curator | Atomic records, rollback and reopen, spoofed principal, revision drift, duplicate retries, and revocation between approval and dispatch. |
| Activation | Authorized sandbox outbox, receipt and outcome readback, duplicate delivery control, and no action outside the intended scope. |
| MCP parity | All equivalent tools called through MCP with success, refusal, and failure cases. Record differences in the tool contract before migration. |
| Comparative use | Hold sources, authority, model, cutoff, and budget constant. Measure evidence accuracy and confirmed decisions separately. |

Use [Microsoft local search](https://microsoft.github.io/graphrag/query/local_search/)
for source-backed neighborhood design. Separate
[global search](https://microsoft.github.io/graphrag/query/global_search/)
and its [graph-free comparator](https://arxiv.org/html/2404.16130v2#S4.SS1.SSS2).
LangChain’s [knowledge factory](https://www.langchain.com/blog/knowledge-factory)
supplies the worker and curator split. The
[Jina model card](https://huggingface.co/jinaai/jina-embeddings-v3)
defines the model and its license. Review licensing before commercial deployment.

## Related ontology and workflow guidance

Use [The Business Ontology’s vocabulary](https://thebusinessontology.com/reference/vocabulary)
for candidate mappings for mandates, commitments, and qualified assertions.
Use [PROV-O](https://www.w3.org/TR/prov-o/) for source provenance and
[OWL-Time](https://www.w3.org/TR/owl-time/) for temporal regions.
No conformance claim follows from these mappings.

In the Aster Harbor replay, a learning candidate preserves a source-backed
lesson. A propagation pulse routes a versioned finding or change to its
affected owner. An action receipt verifies a witnessed effect. The project
[implementation record](../../research/RELATE-MEMORY.md)
carries the capability comparison and source coverage.

## Employee-agent follow-through

The [PBC and observation journal fixture](../../research/pilots/aster-harbor-pbc/README.md)
verified owner and assignment binding across 20 archived rosters. The
separate write check accepted owner, self and work observations with exact
attribution and linked a reply to its witnessed request. These tests ran
without model calls. The proposed workflow uses a simulation-day cutoff for
curation and verifies authorized propagation separately.
[Live acceptance plan](../../research/VALIDATION_ROADMAP.md#test-the-employee-agent-workflow)

## Pilot evidence

The bounded receiver replay verified that three fresh receivers opened the
repaired native evidence and two accepted. The two HarborQueue receivers
read identical evidence and made different decisions. The source's pinned
order follows measurement time. The native control follows receipt time.
The full-pair grades remain five of six and four of six. The research leaves
the effect of graph topology, the nightly pass, and the view unresolved.
[Receiver evidence](../../research/pilots/orgforge-paired/RECEIVER-READBACK.md)

The read-only CEO pilot recovered an eligible ticket update at Day 20 and
kept final release sign-off open. Both blind briefs centered on Tideglass.
Use unrelated workstreams to test wider discovery.
[CEO evidence](../history/HANDOFF.md#ceo-archive-reader)

The isolated replay has a verified scheduled repair pass and native viewer
readback. Eligibility and exact source evidence govern its changes. Paired
daily grading passed fixture controls. Production parity and live agent
outcomes retain the [acceptance requirements](#qualification-and-consequences).
[Improvements and receipts](../../research/pilots/orgforge-four-weeks/IMPROVEMENTS.md)

- [Ontology, source adapters and tool parity](../../research/evidence/archive-and-preview/aster-harbor-relate/README.md)
- [Live Daydreamer property and tool inventory](../../research/evidence/archive-and-preview/aster-harbor-relate/daydreamer-inventory.json)
- [Graph census](../../research/evidence/archive-and-preview/aster-harbor-relate/build-receipt.json) and [native retrieval readback](../../research/evidence/archive-and-preview/aster-harbor-relate/relate-search-receipt.json)
