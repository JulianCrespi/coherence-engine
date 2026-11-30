# Aster Harbor receiver readback replay

Three fresh receivers opened the repaired native evidence. Two accepted
effects they had declined in the original pair. The record-search HarborQueue
receiver declined again after flagging an order mismatch.

| Arm and effect | Original simulated receiver cutoff | Replay decision and remaining work |
| --- | --- | --- |
| Record search, HarborQueue | 2026-11-06 15:45 Santiago | Declined. The reply compared the pinned measurement order with the native receipt-order control. It requested an independent rerun. |
| Relate plus Coherence Pass, HarborQueue | 2026-11-06 15:45 Santiago | Accepted the executed replay. Kept the independent field recovery check open. |
| Relate plus Coherence Pass, Whitecap | 2026-11-03 13:00 Santiago | Accepted the destination readback for approved dispatch wording. Kept signed terms and implementation checks open. |

Both HarborQueue receivers saw identical source and replay evidence.
The pinned source's `control_order` lists buffered then live by measurement
time. The receipt-order control lists live then buffered by arrival time.
The stored replay matches measurement time. Publish separate clock labels
in future receiver views and qualify them with a case where the orders differ.
Keep the sealed fixture and saved responses for this test.

## Qualification and scope

The adversarial pass identified future evidence at the deadline cutoff and
the saved decline's decision lock. The replay used the original receiver
cutoffs and disposable databases with empty witness storage. All three
prompts and role scopes matched the originals. The receivers chose their tools
without evaluator context or follow-up instructions.

The offline pass matched nine historical reads except for the native
readback addition. Twelve negative controls passed. They covered a read at
apply time, missing native evidence, a witness write before opening the
action, and a prior decision locking the receipt.

Julián authorized this separate three-session retention exception, and normal
review cleared the exact frozen request. Three GPT-6.2 Sol Low sessions
completed without retries or peer dispatch. The postflight verified the
three prompt hashes, tool ledgers, native witness records, and 102 frozen
file hashes. The original 20-day grades remain five of six and four of six.
The three replay cases were selected for historical declines. Their choices
leave causality and comparative advantage unresolved.

[Recorded outcomes and verification](results/receiver-replay-live.json) ·
[Adversarial audit](../../evidence/receiver-and-ceo-replay/receiver-check/AUDIT.md) ·
[Frozen manifest](../../evidence/receiver-and-ceo-replay/receiver-check/frozen.json) ·
[Offline controls](../../evidence/receiver-and-ceo-replay/receiver-check/offline.json) ·
[Postflight](../../evidence/receiver-and-ceo-replay/receiver-check/live/postflight.json) ·
[Original full-pair study](LIVE-SIX-EFFECTS-02.md)
