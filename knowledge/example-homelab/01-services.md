# Services (fabricated example)

A service is a long-running program that something else depends on. Each service has one owner and
one restart rule.

## Backup job
The backup job copies the notes folder to the second disk every night at 02:00. It depends on the
second disk being mounted. Restart rule: run it by hand the next morning if the night run failed.

## Recall index
The recall index is rebuilt after the backup job finishes. It depends on the backup job, because it
reads the copy and not the live folder. Restart rule: safe to rebuild at any time.
