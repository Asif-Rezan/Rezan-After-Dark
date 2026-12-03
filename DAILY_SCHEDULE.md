# Daily generation schedule

Primary: 00:00 Asia/Dhaka (18:00 UTC previous day). Backups: 00:17, 00:47 and 01:17 Asia/Dhaka. GitHub schedules are best effort, so exact start times are not guaranteed.

Each scheduled run checks earlier runs of this same production workflow since Dhaka midnight. Any earlier run (including queued, manual, push, failed or cancelled) owns the slot; later scheduled runs skip all generation and publishing jobs. This prevents duplicate uploads and regenerating a failed expensive run. Repair failed generation explicitly using existing recovery workflows. Explicit manual/push/recovery requests remain allowed.

The guard uses the run creation timestamp, not runner start time, so concurrency queues crossing midnight do not change its date. API failures retry three times and fail closed. A later backup can recover a missing trigger, but cannot guarantee delivery if GitHub drops every scheduled event.

Test: `node --test .github/scripts/daily-schedule-guard.test.cjs`. Inspect the Daily schedule guard job summary for the owning run ID. Existing publication, Drive cleanup and Facebook pause settings are unchanged.
