# Zoom Meeting Transcript
**Date:** 2026-11-19
**Topic:** Agree on pilot freshness criteria
**Attendees:** Lian, Ren, Sora

---

**[17:02:00] Lian:** Let’s leave with a freshness target we can measure, a clear rule for what operators see, and an owner for each check.

**[17:06:00] Ren:** I propose we measure freshness from the time the instrument captured the reading to the time it appears in the field client. For the pilot, let’s require at least 95 percent of expected readings to appear within two minutes. Missing readings and readings with invalid capture timestamps count as misses.

**[17:08:00] Sora:** Two minutes works as a pilot target. In the field, the operator also needs to know when the last reading is too old to act on. At five minutes, label it stale and keep its capture time visible. If we’ve never received a valid reading, show ‘No valid reading.’

**[17:10:00] Lian:** Can we apply the 95 percent threshold per instrument? I want us to catch a weak installation even if the rest of the pilot is doing well.

**[17:12:00] Ren:** Yes. I’ll use each instrument’s configured reporting interval to count the expected readings during a 24-hour dry run. Each instrument has to meet the threshold. I’ll include late arrivals and misses in the report so we can see where each instrument fell short.

**[17:16:00] Sora:** I’ll check the client during a connection drop and recovery. If an old reading arrives after reconnection, the stale label still needs to reflect when the instrument captured it.

**[17:17:00] Lian:** We’ve agreed on the pilot thresholds and what the field team should see when a reading goes stale. I’ll make the rollout call after Ren and Sora report the dry-run results.
