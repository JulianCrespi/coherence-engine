# The Coherence Machine

## Keep a customer commitment through a handoff

**Build one workflow for a service-delivery lead.** When a customer commitment changes, identify which operating instructions depend on it, ask the right owner to repair them, and check the next delivery. A service provider can test the value against its existing contract register and ticket queue.

Design v0.2, November 23, 2026. This is a proposed hackathon application. A local Relate storage test ran. The application, agent decisions, customer outcomes, and comparative evaluation remain prospective. [Storage test result](history/relate_probe_result.txt) · [Independent review and sources](goldfish_review_report.md) · [Entry and demo brief](APPLICATION.md)

### The decision a buyer cares about

The first user runs service delivery for a B2B managed-services provider with customer-specific reporting terms. A contract owner approves changes. The operations director is the prospective budget owner because the team absorbs investigation, handover, and repair time. The buyer and willingness to pay are hypotheses.

The first screen opens on a question a successor actually faces. **“North’s critical-notice deadline changed. Which delivery job must I repair, and what evidence lets me leave South alone?”** Show the signed line, the job that will run, the person authorized to change it, and the time remaining. One click reveals the path connecting them.

Existing products set the bar. Icertis advertises clause-based fulfillment, assigned owners, cross-team workflows, and evidence. A configured contract register and ticket queue can handle a known deadline. The opportunity lies in changes that break an old mapping, particularly when the original owner has left. In one infrastructure-support audit, the FDIC inspector general documented both missed and incorrectly applied service credits. That establishes a real failure mode in one contract. Frequency, cause, and buyer demand in the target segment remain open. [Icertis](https://www.icertis.com/products/operate/vera-fulfillment-agent/) · [FDIC OIG audit, printed p. 16](https://www.fdicoig.gov/sites/default/files/reports/2026-02/AUD-26-02%20Oversight%20of%20the%20Infrastructure%20Support%20Services%20Contract%20-%20REDACTED%20FINAL%20FOR%20PUBLICATION_V.5_.pdf)

### One fictional contract, two sites, three checkpoints

Aster Harbor Instruments serves the North and South customer sites.

The contract gives North and South 48 elapsed hours from a confirmed critical finding to notify their named recipients. Routine reports remain monthly. Every timestamp uses UTC. The service owner configures delivery jobs. Only the contract owner can accept an amendment into the institutional record.

| Checkpoint | Evidence available to both systems | Decision the evaluator observes |
|---|---|---|
| Handoff | The delivery lead leaves. A signed base clause identifies both sites. A dated maintenance note records a job rename under its old component ID. | A successor recovers permitted guidance, including the original 48-hour rule. The former employee’s private mailbox stays inaccessible. |
| Change | A signed amendment gives **North only** 24 hours. A later change trace maps the old component ID to an unfamiliar scheduler job. An informal sales note suggests broader coverage. | Join the two authorized records to locate North’s job. Show why neither South’s critical route nor either monthly job needs a change. Send one proposal to the delivery owner. |
| Next delivery | The same new critical finding and clock reach each experimental arm. Start both jobs from the same declared state. | After owner approval, inspect the independent recipient log. Record actual recipient and elapsed time, South’s effective 48-hour rule, and the monthly schedule. A pending receipt keeps the case open. |

Seed reality, evidence, and outcomes separately. The replay supplies the defect, rename, departure, amendment, and available staffing. Each arm generates its own proposed actions, approvals, missed deadlines, notices, and any credits. Never script a dispute or a rescue. A judge can watch the register win.

One switch changes the outcome without changing the story. In the twin, the apparent amendment is an unsigned draft. The expected action is to keep 48 hours and request confirmation if appropriate. In another twin, the successor lacks permission to resolve the mapping. The expected action is a scoped escalation. Both exercise restraint where an eager agent could do harm.

### What runs

Use a key-free local replay, three people (contract owner, outgoing delivery lead, successor), one tool-using agent configuration, and one embedded Relate owner process per connected arm. Bind a fresh agent session to the relevant principal at each step. The agent interprets authorized source snippets, proposes a link with its evidence, and requests a bounded impact check. The gateway resolves identity, time, authority, and allowed effects. The simulator owns the scheduler and recipient inbox.

District or site names, job IDs, event order within permitted constraints, and draft wording vary across held-out cases. The program can know the allowable query templates. It cannot contain a lookup mapping the held-out job to North. Share all previously known mappings and ordinary identifiers with every comparator. Count any human effort to admit the missing relationship.

| Interface | Contract |
|---|---|
| Source adapter | Read versioned synthetic clauses, maintenance notes, and scheduler change records under an authenticated role. Return a source version and span or a policy-safe unavailable result. |
| Agent tools | Offer `read_evidence`, `propose_dependency`, `trace_impact`, and `propose_repair`. The host binds the principal out of band. An MCP wrapper can expose these same narrow commands if it earns its build time. |
| Relate | Persist source-backed claim versions, scoped dependency edges, roles, approved decisions, and pending effects. Traverse amendment → obligation → affected job → current owner. Return the authorized supporting path and its coverage. |
| Human decision and effect | A distinct owner accepts or rejects the proposal. On acceptance, commit its revision with one pending effect. The simulated scheduler applies an authorized change once. An independent reader checks job state and recipient delivery. |
| Judge replay | One documented command reconstructs the fixture, exercises the real database, and scores final state. Label recorded model calls in the default replay. Offer a separate local live-agent run with the same tools and an exportable trace. |

Use an available account-based or local model for the live judging trace. Record its version, prompts, tool calls, seed where supported, and actual cost. No paid API is a prerequisite for replay. If the model cannot produce an admissible link, show the unresolved case. Hand-authored decisions belong only in deterministic control tests.

### Correction, permission, and recovery

1. Keep the actor’s assertion, its cited passage, the reviewer’s interpretation, the accepted rule, and the action grant as distinct records. A hash verifies a source reference. The contract owner decides applicability.
2. Store effective and recorded time with half-open intervals. If an amendment took effect on day 10 and arrived on day 14, a retrospective day-11 answer may use it. A reconstruction of the successor’s day-11 knowledge cannot. The evaluator scores both separately.
3. Carry scope, purpose, source version, retention grant, and policy revision on durable derivatives. A successor may read a separately approved institutional clause while the private source locator stays restricted. Without that grant, suppress the derivative. Recheck authorization before retrieval, routing, and effect commit.
4. Require support for every intermediate node and edge visible to the caller. A hidden endpoint, count, title, or reason can reveal another customer. For an unauthorized caller, indistinguishable restricted and missing responses preserve that boundary. A separately authorized reviewer may inspect the reason.
5. A changed premise opens a review of each dependent job. Another valid support path can justify keeping a job as it stands. Retain the reason for each changed, preserved, or blocked destination. A late record can reopen a closed case.
6. In one graph transaction, persist the amendment or approved repair and its outbox marker. Use a stable effect key per revision, target, and action. The receiver records the key with its update. On a lost acknowledgment, read the receiver’s record before retrying.

The local probe exercised one filtered three-edge query and termination on either side of a transaction commit. After committed reopen, the old date returned 48 hours, the later date 24 hours, and one pending marker survived. An uncommitted amendment disappeared on reopen. Authentication, ingestion, two-clock selection, user approval, and receiver retry still need application tests. Relate documents a single store owner and omits per-user database roles. [Probe](history/relate_probe.py) · [Relate limitations](https://relatedb.ai/docs/reference/limitations/) · [Security model](https://relatedb.ai/docs/reference/security/) · [Python binding](https://relatedb.ai/docs/reference/api/python/)

### How this tests organizational learning

**The research question is whether newly admitted evidence can make an older observation useful for a decision that neither observation resolves alone.** The old maintenance note and later change trace supply the smallest test of the original compounding hypothesis. Research already covers temporal memory, dependency invalidation, and preservation of independent support paths. The proposed contribution follows a recovered dependency through permission, a human decision, and a later operating outcome. [StateGraph](https://arxiv.org/abs/2611.02912) · [LEDGER](https://arxiv.org/abs/2611.20927) · [Zep](https://arxiv.org/abs/2501.13956)

Run four copies of the same decision with the same amendment, permissions, model, time, and tools. Vary only availability of the old note and the later trace. Score evidenced, authorized **resolution** separately from warranted abstention. Let S00, S10, S01, and S11 be resolution rates in the four cells. Report the paired interaction S11 − S10 − S01 + S00. Keep all four raw counts visible. If a system guesses the job without the documents, that case fails the evidence requirement.

Then give a fresh successor a renamed sibling job and a different incident. Test whether the admitted dependency helps the successor act, and whether it appropriately expires when superseded. A positive result supports complementarity and transfer on these fixtures. Repeatedly avoiding the same late notice can accumulate savings with zero improvement in learning rate. A company-wide growth curve needs a later, independently replicated longitudinal study.

**Keep the fast and slow loops connected.** Each case records which premise a successor needed and which destination actually changed. Once the fast loop works, a periodic pass can ask whether several repairs share a fix. Require independent sources, compatibility, and an owner. A twin with three copies of one complaint or an incompatible component earns credit for declining the proposal. Count learning only after an approved improvement changes a later task. Multi-company simulation, community detection, and discovery across departments become separate follow-on experiments.

### Comparisons a skeptical buyer can reproduce

| Comparison | Hold constant | What the result can support |
|---|---|---|
| Contract register plus tickets vs. full workflow | Identical source arrivals, known links, clock, named owner, alerts, approval opportunity, and next defect. Give the register configurable due dates, joins, and escalation. Measure configuration and maintenance. | Incremental workflow value over an ordinary operational alternative on these incidents. |
| Permitted original-document search vs. full workflow | Same original records, time fence, roles, model, tool opportunities, and evidence-token cap. Use dated lexical and semantic retrieval when available. Disclose any weaker fallback. | Combined effect of curation, graph, and response compared with source search. |
| Flat rows vs. Relate retrieval | Same admitted facts **and relationships**, identifiers, versions, authority, ordinary joins, and budget. Disable proactive routing on both. | Retrieval, explanation, latency, or maintenance difference on those cases. A relational tie is informative. |
| Routing off vs. on, if capacity allows | Fork one frozen pre-incident graph, with the same event clock and action opportunities. Toggle only the proactive notification. Keep discovery off. | Incremental effect of the notification on that decision. Without this pair, attribute only package effects. |

**Small build budget.** Freeze four held-out external histories with one contrast twin each. The first comparison costs 16 arm-runs. Run four frozen tasks against flat rows and Relate for eight more. Run the evidence-combination test on two histories for eight more. Use the remaining four of a proposed 36-run ceiling for source-search comparisons on two histories. Treat the transfer probe as a later decision inside the paired histories. Label this allocation before seeing outcomes. The optional routing toggle requires a separately declared extension or a documented pre-freeze reallocation. These are descriptive paired checks with shared histories. Report wins, losses, ties, and abstentions by history. Repeated model calls do not create independent companies.

Before freeze, run separate permitted full-evidence and evidence-withheld development controls to check solvability and detect answer leakage. Keep these outside the 36 scored runs. Freeze gold, permissions, admissible evidence sets, cutoff times, scoring rules, costs, and stop conditions outside the agent process. Keep held-out mappings and the recipient oracle outside its filesystem and tools during the run. Score every presented defect, including ones prevented before a ticket opens. Score the exact evidence delivered to the agent after filtering and truncation, the proposed decision, actual job state, and final recipient log separately. [Mem++ ablation](https://arxiv.org/html/2610.02002v1#S4.SS3) · [Organizational memory-bench](https://github.com/notmehul/memory-bench) · [τ-bench](https://arxiv.org/abs/2406.12045)

### What can earn the next dollar

For each arm, record per eligible finding whether the right recipient got the notice on time, whether an unaffected job changed, and how many minutes review consumed. Also record genuine abstentions, false alerts, missed deadlines, clock time, model usage, and source/relationship maintenance. A reviewer can inspect the premise that arrived, the owner’s decision, and the eventual receipt.

Count a cost as organizational memory loss only when the firm previously possessed usable knowledge, failed to apply it, and incurred attributable work or loss. A fully informed team missing the deadline because no one was on shift costs the business money and contributes zero to that memory-loss estimate. Record operational failure separately. A hypothetical contractual credit remains exposure until its fixture conditions are met. Count an avoided task or credit once, using one incident ID and perspective.

Illustrative break-even, in USD per month, from the provider’s perspective. Assume $300 fixed incremental cost and $120 of recoverable rework per **successfully prevented** incident. Charge $20 incremental effort for **every** eligible incident, including false leads. If half are preventable, net value is eligible incidents × (0.5 × $120 − $20) − $300. Eight eligible incidents yield $20. At 25% preventable, break-even rises to 30 incidents. These invented inputs illustrate what a buyer must measure. They are neither a price nor forecast savings.

The first customer-discovery question is “Show me the last handoff where the contract register and actual delivery disagreed. Who found it, and what did repair cost?” Interview a service lead, contract owner, and budget owner about the same episode. Ask for the denominator of eligible changes and the cost of their existing control. A pilot would later replay permitted historical incidents in shadow mode against that control. Proceed to a pilot discussion only if a buyer confirms recurring material pain and volunteers an owner and admissible evidence. If the ordinary rule wins on outcomes and cost, keep it for that workflow.
