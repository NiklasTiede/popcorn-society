# Local dispatcher drill

Run from the repository root with the checked-in three slots and two corrections.
The reference run used base `af05dfe89483`, Python 3.15.3 and Git 2.54.0
(Apple Git-157). Record the tested revision and tool versions on each rerun.

```sh
git rev-parse HEAD
python3 --version
git --version
make test-orchestrator
python3 -m unittest -v scripts/tests/test_dispatcher_lifecycle.py
```

The original suite passed 66 tests. The expanded suite passed 73 tests and
the isolated Compose configuration check. The focused six tests ran in under
one second locally. Injected errors produce expected failed reports in the
output. Check the final unittest result.

Each of the six lifecycle cases owns a temporary directory. Dispatcher polls enter main again with
fresh arguments, sharing lock files, pending state, reservations and fixture
inventory. The verifier writes actual local reports and attempt markers.
The tests replace the alarm, inventory, Git, GitHub, setup, checks, Orca and
independent reviewer with local doubles and block subprocess creation during
the cases. Worker concurrency means overlapping occupied slots across serial
polls. Restart means re-entry after an exception. No OS crash, live worker,
network, timer delivery, browser, cross-machine coordination or real merge
was tested. Browser evidence belongs to #170.

## Observed transitions

| Scenario | Expected and observed result |
| --- | --- |
| Fill and correct | 901, 902 and 903 enter in-progress one per poll. 904 waits. The reviewer flags a zero count in 902. Rechecking the same revision reuses the finding. Changing the file to 1 and moving HEAD from a to c passes on the second review. |
| Release | With 902 in review, unavailable PR data, an open PR, stale merged SHA and untracked notes each keep all slots full. A same-repository merge to master matching branch and HEAD with a clean checkout admits only 904. Slots become 901, 904, 903. The old checkout remains. |
| Correction limit | For 901 the counts −2, −1 and 0 yield fix, fix and human. A fourth revision fails before another review. |
| Interrupted review | A pass for 903 interrupted by HEAD drift and a timeout consume two attempts without saving verdicts. The third succeeds and is reusable. A base change cannot reuse it or exceed the budget. |
| Setup interruption | A new poll pauses. After explicit resume the unfinished checkout still blocks dispatch. Even if hidden from fixture inventory, the duplicate registry claim fails and dispatch pauses again. |
| Lost receipt | The simulated worker starts once. The pending marker blocks retries. After inspection and resume the next start is 902. |
| Dirty setup | Before the fix the dispatcher launched despite untracked notes. The regression failed because no exception was raised. The dispatcher now checks the local child with Git status before claiming and launching. Notes survive and the next poll pauses. |

A separate regression uses real Git in a temporary repository without remotes.
Run `python3 -m unittest discover -s scripts/tests -p test_dispatcher.py -k CheckoutTests`.
Staged, unstaged and untracked changes block handoff. Restoring the working
file to HEAD while keeping a different staged version makes `git diff HEAD`
empty. The shared status check still detects both changes and preserves them.

Across the six cases the reviewer double receives 2 + 3 + 3 calls.
Each fresh ticket budget permits at most three attempts including failures.
The drill uses zero model tokens and starts zero real agents. Attempt counts
do not establish a token ceiling or cost for live workers.

## Recovery

Rerun the focused command for fresh fixtures. TemporaryDirectory removes only
its own files on teardown, including after assertion failures. No reset of the
operator registry or workspaces is needed.

For a comparable operational incident, keep dispatch paused. Inspect the
pending issue, registry reservation, local claim, checkout, untracked files
and existing chat before deciding whether any work is missing. Preserve edits.
Repair interrupted setup in the existing checkout and confirm ownership.
If a launch receipt is missing, reconcile the session before any manual
handoff. Never delete a claim to force another launch. Only after resolution
should the operator use `make dispatcher-resume` in the coordinator. It clears
the pause and does not restart a worker. An unresolved manual slot can still
block selection.

Compare the ticket report with current HEAD and base. Inspect attempt markers
and findings before correcting confirmed defects and verifying a new commit.
Escalate outages, ambiguity and exhausted attempts to a human. Keep a slot
reserved until PR identity, merge and checkout cleanliness can be verified.
