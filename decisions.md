# decisions.md: observe-claude-code

Append-only. Add each new decision at the end with its date and the issue it came from; never edit
or remove an earlier entry. Decisions taken before 2026-11-01 are in `PROJECT_STATE.md` ("Locked
decisions") and `docs/design.md`; they are not copied here.

## 2026-11-01 · The README says who this repo is and points at the knowledge repos (#10)

**Decision:** README.md gains a "This talk" table that gives the title, the speakers, the argument,
the form, the event, the status, what the repo is built from, where it is registered, and the
sibling repo. AGENTS.md (CLAUDE.md is a symlink to it) names talks-knowledge for the register
entry and abstracts, conference-knowledge for event state, and the sibling repo.

**Why:** talks-knowledge asked on 2026-10-14 that every talk repo say who it is and point at
talks-knowledge, which is the source of truth for the register (`talks/register.md`, row 8 for
this talk) and the abstracts.

**Event state stays a pointer.** The Event row says only that nothing is booked or delivered as
of 2026-11-01, and names conference-knowledge for submissions, dates and bookings. It lists no
submissions, because #7 removed copied conference facts from this repo and a copied list would go
stale.

**Built from:** this repo is the source; the demo is written here. The Toronto
standby deck, `peopleforrester/reading-agent-mcp-calls-through-otel`, is a separate repo built from
this one (Michael, 2026-10-05: each talk has its own repo; source repos are read, never written).
`tests/test_repo_identity.py` fails if any of these pointers goes missing.

## 2026-11-01 · An unreachable Collector skips the replay pass in --loop and fails a single pass (#23)

**Decision:** when `demo/replay/replay.py` cannot reach the Collector at all (refused connection,
DNS failure, socket timeout: any `OSError` out of `post()`), `--loop` prints a warning, skips the
rest of that pass, and tries again after `--interval`. A single pass (no `--loop`) exits non-zero
with "Collector unreachable at <endpoint>: <reason>" instead of a traceback. A 4xx/5xx rejection
still warns per record and moves on, as #13 decided.

**Why the pass, not the record:** a down Collector fails every record the same way, and with the
10-second `urlopen` timeout, skipping record by record could stall a pass for 10 seconds per record.
Skipping the pass costs at most one timeout per interval, and the next pass re-shifts the whole
capture to the new "now", so nothing is lost by dropping the rest of the failed pass.

**Why a single pass still fails:** a one-shot replay is run by hand or by the integration test,
which checks the exit code; a silent zero exit with nothing sent would hide a dead Collector.
`tests/test_replay_unit.py` drives both paths against a closed loopback port.

## 2026-11-01 · Integration runs on one host take turns on a host lock; host ports are overridable (#25)

**Decision:** both fixes the issue offered. A session-scoped autouse fixture in
`tests/conftest.py` holds an exclusive `flock` on `/run/lock/observe-claude-code-stack.lock` for the
whole pytest session whenever the run selects an `integration` test, so a second run on the same
host waits (up to `OCC_STACK_LOCK_TIMEOUT`, 1800 s by default) and then fails with a message that
names the lock. Every published host port also reads an `OCC_*_PORT` variable
(`OCC_PROMETHEUS_PORT`, `OCC_LOKI_PORT`, `OCC_JAEGER_UI_PORT`, `OCC_GRAFANA_PORT`,
`OCC_OTLP_GRPC_PORT`, `OCC_OTLP_HTTP_PORT`, `OCC_COLLECTOR_HEALTH_PORT`) in both
`compose/docker-compose.yml` and `tests/conftest.py`, defaulting to today's ports.

**Why the lock is the fix and the ports are the escape hatch:** each run defaults to the same ports,
so overridable ports alone still collide unless every caller picks its own. The lock makes the
default case safe with no setup. The port variables cover what a lock cannot: a stack that is not
a test run's (the demo box), or a run that needs to go alongside one.

**Why /run/lock:** the runs are different users, and a service's `/tmp` can be private
(`PrivateTmp`), while `/run/lock` is one sticky world-writable directory per host. The file is
opened without `O_CREAT` first, because `fs.protected_regular` refuses `O_CREAT` on another user's
file there, and it is made `0644` so every user can open it to lock it.

**Why session-scoped and autouse:** pytest sets up session fixtures before function ones and tears
them down in reverse, so a session fixture that brings the stack up (#15) runs inside the lock and
its `down` finishes before the lock is released.

## 2026-11-01 · A run that starts its own stack moves off host ports already taken (#26)

**Decision:** option 1 of the three the issue offered. Inside the #25 host lock, and only when no
container of this Compose project exists on the host, `tests/conftest.py` checks each default host
port before the stack starts. A port another listener holds on `0.0.0.0` moves to one the kernel
reports free. The matching `OCC_*_PORT` variable is exported to the process environment, which
`docker compose` inherits, and the endpoint constants (`GRAFANA_URL`, `GRAFANA_PORT` and the rest)
are rebound in `conftest` and in every collected test module. A variable the caller set is used
as set, even when its port is taken, so the failure stays loud. Each moved port is named in the
pytest terminal summary.

**Why not an uncommon port block (option 2):** fixed ports collide with whatever else picks them,
which is the #25 reasoning against a shared default; an uncommon block only makes the collision
rarer. **Why not re-running the gate (option 3):** the issue's own criterion asks for the
collision to stop turning the gate red.

**Why only when no stack exists:** a running stack (the demo box) is reused, as #15 decides, on the
ports it already publishes. Its own containers hold the defaults there, and moving them would make
`up` recreate the demo containers on new ports.

**Why inside the lock and after collection:** the free ports are chosen right before `up`, not up
to 30 minutes earlier while the run waits on the lock. Test modules import the constants by name
at collection, which comes before the lock; a test function reads its module's globals when it
runs, so rebinding them before the first test reaches every test without changing the test files.

**Why the probe uses `SO_REUSEADDR`, bind and listen on `0.0.0.0`:** that is what the Compose port
forwarder (rootlessport or docker-proxy, both Go listeners that set `SO_REUSEADDR`) does, so the
probe agrees with it: a port left in `TIME_WAIT` by an earlier stack is free to both.

## 2026-11-15 · #32's runs fail at the dispatcher's alert read, and question 1578 waits on Chrome (#34)

**Decision:** nothing in this repo changes for the failure. The lock bump #32 asks for lands
through a child of #32 that carries no `dependabot-fix`, and the browser read question 1578 asked
for is not escalated again from this repo until Michael's Chrome with remote debugging (CDP on
127.0.0.1:9222) runs on tanjiro-wsl2.

**The cause:** runs 26138, 26148 and 26257 on #32 each committed a correct `uv.lock` bump, then
ended executor-error with HTTP 403 (`HTTPError: HTTP Error 403: Forbidden`) before any gate ran.
Because #32 carries `dependabot-fix`, the dispatcher reads each listed alert (GET
/repos/peopleforrester/observe-claude-code/dependabot/alerts/N) with the hecatongithub App token,
which has no Dependabot alerts permission, so GitHub refuses the read and the refusal ends the run.
Michael's own token reads the same 19 alerts: all open, none dismissed. No change in this repo
fixes it. Michael granting Dependabot alerts: Read-only on the App and accepting it on the
peopleforrester installation does, because the dispatcher mints its token with the installation's
whole reach. peopleforrester/hecaton#768 asks for the same App change for the heavy gate's token.

**Question 1578:** a run on #32 asked for a browser read of
https://github.com/settings/apps/hecatongithub/permissions, to confirm whether the hecatongithub
App's Dependabot alerts permission reads No access. The answer, word for word:

> Back to the run (hecaton#510): `browser read github.com` was refused by a rule hecaton has decided (hecaton#538), so asking again changes nothing. What to do instead: the elevated tier did not run it: "step 1: precondition: Michael's Chrome with remote debugging (CDP on 127.0.0.1:9222) is not running on tanjiro-wsl2. The wrapper's browser read fails with 'fetch failed', and a curl to :9222/json/version there is refused (exit 7). Re-run this read once that Chrome is up again. Until then the hecaton follow-up can go ahead without it: add 'Dependabot alerts: Read-only' to the hecatongithub App and accept the change on the peopleforrester installation. The 403 from GET /repos/.../dependabot/alerts/N with the App token is already strong evidence that the permission is missing.". The tier found that something the act needs does not hold yet, named above, so it did not run it, and no tier above would. Do not escalate the act again until that holds. If your own work can make it hold (a commit or a fix on your branch, which the dispatcher merges into staging after your run), do that first and put the act in `escalate` in that same report. If it waits on something no run makes happen, such as the dispatcher promoting staging to main, another issue closing or a day, end with a `wait` on it (kind `issue` or `date`, else `recheck`); once it holds, read it back and put the same act in `escalate` with that evidence in its why.

Who decided it, word for word:

> Decided by the coordinator under Michael's standing rules, not by Michael.

**What follows for #32:** a child of #32 with no `dependabot-fix` makes no App-token read, so its
lock bump can pass the gates. #32 itself can close through a run that commits nothing and finds
every criterion met, which ends before the read. A run on #32 that commits anything still fails at
the read until the App has the permission. The fix for the dispatcher is tracked on
peopleforrester/hecaton, filed from #34.

## 2026-11-15 · question 1732: the Collector runs as the checkout owner for a capture (#24)

**Question 1732:** a run on #24 asked for one command to run as Michael on netcup in the canonical
checkout, `~/repos/talks/Value_with_Agents_Observability_in_action`: fast-forward to staging, bring
the stack up, run `demo/replay/capture-session.sh` and check the real `claude_code.tool` spans. The
answer, word for word:

> Back to the run (hecaton#510): `ssh netcup set pipefail export compose` was refused by a rule hecaton has decided (hecaton#538), so asking again changes nothing. What to do instead: the custodian tier did not run it: "step 1: precondition: the Collector's capture sink demo/replay/raw/ is not writable by the Collector. Container uid 10001; the directory is michael:michael 775. So no OTLP is ever captured, and capture-session.sh exits at 'no OTLP captured' before the join. This exact command already ran 9 times on 2026-11-15 (reflog and 9 session logs/transcripts) with no snapshot produced. To do instead: make the sink writable in the repo, then re-escalate the same command pinned to the new staging tip. For example, give the collector service `user: "${OCC_UID:-1000}:${OCC_GID:-1000}"` in compose/docker-compose.yml, or have capture-session.sh create raw/otlp-capture.jsonl writable for the container before restarting the Collector. Separately, the 9 session logs show the scripted session's stop hook running `pytest -m "not e2e"`, which pulls in the integration tests. They also show test_capture_session.py::test_run_session_without_a_pinned_id_passes_no_session_flag failing because OCC_SESSION_ID leaks from the parent environment into its fixture. That makes the 'short' session long (~800 KB transcripts).". The tier found that something the act needs does not hold yet, named above, so it did not run it, and no tier above would. Do not escalate the act again until that holds. If your own work can make it hold (a commit or a fix on your branch, which the dispatcher merges into staging after your run), do that first and put the act in `escalate` in that same report. If it waits on something no run makes happen, such as the dispatcher promoting staging to main, another issue closing or a day, end with a `wait` on it (kind `issue` or `date`, else `recheck`); once it holds, read it back and put the same act in `escalate` with that evidence in its why.

Who decided it, word for word:

> Decided by the coordinator under Michael's standing rules, not by Michael.

**Decision:** the first of the two shapes the answer offered, with the image's own user as the
default. The Collector service reads `user: "${OCC_UID:-10001}:${OCC_GID:-10001}"`.
`capture-session.sh` exports `OCC_UID` and `OCC_GID` as the ids of the user running it and
recreates the Collector (`up -d --no-deps --force-recreate collector`) in place of the old
`restart`, so the file exporter writes `demo/replay/raw/otlp-capture.jsonl` as the checkout's
owner. `make up` passes the remote user's ids the same way.

**Why not default to 1000:** the owner's uid is a fact of each host, not of the repo; a default of
1000 is only right where the owner happens to be 1000. Keeping the image's 10001 when the variables
are unset leaves every other way the stack is started exactly as it was, and the two places that
need the sink writable set the ids from `id -u` and `id -g`.

**Why not a pre-created world-writable capture file:** the capture holds account identifiers and
prompt text, and a file the container can open as "other" is one every local user can open. Run as
the owner, the exporter creates it mode 0600.

**Why recreate instead of restart:** `docker compose restart` keeps the container's old user, so
it would leave a Collector started without the variables unable to write.

**The Stop hook:** the scripted session in `demo/run-session.sh` now runs with
`--setting-sources project,local`, so a user-level Stop hook (the `pytest -m "not e2e"` run in the
9 logs) no longer runs inside it. It loads the repo's own settings, which hold the deploy deny hook.
Once the Collector writes, that hook's integration tests would replay the committed sample into the
live Collector mid-capture, and join.py would then refuse the capture because the sample's
`session.id` is not the transcript's. The session's stdin is also closed, which removes the
3-second wait the logs show.

**The leaked `OCC_SESSION_ID`:** the `scratch` fixture in `tests/test_capture_session.py` no longer
passes `OCC_SESSION_ID`, `OCC_UID` or `OCC_GID` from the caller's environment to the scripts.

**What follows:** the act goes back into `escalate` in the same report, as the answer directs. The
staging tip after this run's merge is not known to the run, so instead of a SHA pin the command
fast-forwards to `origin/staging` and stops unless staging holds f1462b1 and all three fixes above.
It also takes the integration stack lock from #25 for the capture, so no other integration run on
netcup replays its sample into the live Collector mid-capture, and it takes the stack down only if
it started it.

## 2026-11-16 · An integration test runs the real capture in the canonical netcup checkout (#37)

**What #37 asked:** a test that fails when this #24 criterion stops holding: the canonical netcup
checkout, `~/repos/talks/Value_with_Agents_Observability_in_action`, is on staging at or after
f1462b1, and `bash demo/replay/capture-session.sh` runs there against the live Collector to the
end. The capture tests in `tests/test_capture_session.py` stub docker, sleep and claude, so none of
them could see that checkout or the live stack.

**Decision:** `tests/test_canonical_checkout.py`, marked `integration`, holds two tests. One reads
the checkout's git state: its HEAD is the `staging` branch and f1462b1 is an ancestor of it. The
other checks that the checkout's Collector is running, runs the real `capture-session.sh` there, and
requires exit 0, the script's last line, a span joined to a prompt, and one new non-empty capture
pair in `demo/replay/raw`. The checkout path reads `OCC_CANONICAL_CHECKOUT`, defaulting to
`~/repos/talks/Value_with_Agents_Observability_in_action` under the running user's home, and the
capture's timeout reads `OCC_CAPTURE_TIMEOUT` (default 1200 seconds).

**What it costs:** each E2E run makes one real `claude -p` session, recreates the live Collector
as the checkout owner, and leaves one gitignored capture pair in the checkout, just as a manual
capture does. It runs inside the integration host lock from #25, so no other integration run on
the host replays into the Collector mid-capture. The script gets no `OCC_SESSION_ID`, `OCC_UID`
or `OCC_GID` from the caller, and no host port the run moved for a stack of its own (#26).

**Who can pass it:** only the checkout's owner on netcup, since the Collector must write into the
owner's `demo/replay/raw`. Anywhere else it fails at once, naming the missing checkout or the
stopped Collector; it never skips.
## 2026-11-16 · a real capture must join the hook-denied deploy to the scripted prompt (#38)

**Decision:** the scripted prompt moves out of `demo/run-session.sh` into
`demo/session-prompt.txt`, which the script sends unchanged. `demo/replay/join.py` gains
`--require-tool` (fail unless a `claude_code.tool` span of that tool joins) and `--prompt-file`
(fail unless every joined span reaches exactly that prompt, whitespace at the ends aside).
`capture-session.sh` passes `--require-tool mcp__prod-api__deploy --prompt-file
demo/session-prompt.txt`, so every real capture fails loudly unless the hook-denied deploy has its
own span and it, like every other tool span, joins to the scripted prompt.

**Why in the capture script and not an integration test:** a real run needs a logged-in `claude`
and a session's spend, and no capture has yet succeeded on netcup. An integration test reading a
gitignored capture would be red on every host until one exists. The capture script is the one place
a real run is joined, so the check lives there. `tests/test_capture_session.py` runs the real script
with a fake `claude` shaped like a scripted run (Edit, Bash, get_status, then the deploy the hook
denies) and fails if the check is dropped, if the deploy span goes missing, or if it joins to
another prompt.

## 2026-11-23 · The ~/repos restructure recheck: one stale sibling path, now tested (#4)

**Decision:** AGENTS.md, README.md and PROJECT_STATE.md now name the Toronto standby repo as
`peopleforrester/reading-agent-mcp-calls-through-otel-talk` at
`~/repos/talks/reading-agent-mcp-calls-through-otel/reading-agent-mcp-calls-through-otel-talk`.
On 2026-11-16, in repo-management's wave 6, that repo moved down one level into its talk folder and
was renamed on GitHub (talks-knowledge `REPOS.md` and
`sister-repos/reading-agent-mcp-calls-through-otel-talk.md`). The other ~/repos paths still match
the catalog: `conferences/conference-knowledge`, `talks/talks-knowledge`, and this repo's own
`talks/Value_with_Agents_Observability_in_action`. The repo has no `.claude/rules/`,
`.claude/skills/`, CI config, cron job or timer. The Makefile's `REMOTE_DIR`
(`~/observe-claude-code`) is an rsync target outside ~/repos, so the restructure did not touch it.
The older entry above that names `peopleforrester/reading-agent-mcp-calls-through-otel` stays as
written, because this file is append-only.

**Test:** `tests/test_repo_paths.py` scans every tracked file except `tests/`, `uv.lock` and this
append-only file for a path under `~/repos` (also `$HOME/repos` or `/home/michael/repos`).
Offline, it fails on a path under a retired group (`events/`) or on a known old repo path. Under
the `integration` marker, it fails when a path is missing under `OCC_REPOS_ROOT` (default: the
running user's `~/repos`) or lies in no git checkout. With no tree there, it fails and says so.

**Why the checkout check and not plain existence:** the old Toronto path still exists, because it
is now the talk folder that holds the repo. So the issue's own `[ -e "$p" ]` loop passes on the
stale path. A path is only right if a git checkout holds it.
## 2026-11-23 · The integration suite brings its own Compose stack up (#15)

**Decision:** the design approved for #15 on 2026-11-01 (drafts `agent/15-14925` and
`agent/15-15412`), reapplied on current staging. Every `integration`-marked test pulls in the
session fixture `compose_stack` in `tests/conftest.py`, which runs `docker compose up -d --wait`
inside the #25 host lock. A stack already running (the demo box) is reused and left running. A
stack the run started is taken down afterwards, and also when `up` fails or times out. The Loki
OTLP probe POSTs an empty batch where it used to send a GET. `pyproject.toml` is left as it is.

**Why the suite starts the stack:** the heavy gate runs `uv run pytest -m integration` on a fresh
tree with nothing running, so every probe waited out its 90-second timeout (22 minutes, 23
failures). Starting the stack in the suite makes that command complete on its own, and a missing or
broken `docker` fails at once with the `docker compose` error.

**Why tear down after a failed `up`:** a half-started stack keeps its published host ports after
the run releases the lock and breaks the next run on the host, which could be another user's or the
gate's.

**The Collector's user, reconciled with #24:** the approved draft ran the Collector as container
root. Since then #24 made its user `${OCC_UID:-10001}:${OCC_GID:-10001}`, so this change keeps that
line and sets the variables instead, only for a stack the run starts and only when the caller has
not set either. On a rootless engine (`docker info` lists `name=rootless`, as rootless podman on the
gate host does) they are `0:0`, because container root maps back to the user running the engine
while uid 10001 maps to a subordinate uid that cannot write the user's `demo/replay/raw`; with no
subordinate ids at all, uid 10001 cannot start. On a rootful engine they are the running user's own
ids, as `make up` and `capture-session.sh` already pass, so the capture is the user's and not root's.
The fixture also creates `demo/replay/raw`: it is gitignored, so a fresh checkout lacks it, and a
missing bind-mount source fails under podman and is created root-owned under rootful Docker.

**Why POST for the Loki probe:** Loki answers a GET on its POST-only `/otlp/v1/logs` with 405 or
404, depending on the route order it picks at startup; about one cold start in three gave 404. An
empty POST always reaches the handler, which answers 422.

## 2026-11-23 · The `docker compose config` tests join the integration suite (#15)

**Decision:** the six tests in `tests/test_compose.py` and `test_grafana_start_order_is_health_gated`
in `tests/test_hardening.py` are marked `integration`. Each runs `docker compose config`, so each
needs Docker's Compose plugin.

**Why:** the offline command `uv run pytest -m "not integration"` may only hold tests that pass
everywhere. A hecaton lane has a `docker` client with no Compose plugin, so all seven failed there
with exit 125 ("'compose' is not a docker command"). They failed on staging before #15 changed
anything. Validation had not run them, because it runs only the tests that read a changed file. The
#15 change to `tests/conftest.py` made it run the whole offline suite, which exposed them. The
heavy gate's `-m integration` run has Compose, since it brings the stack up, so they still gate
promotion. They strip `OCC_UID`, `OCC_GID` and the `OCC_*_PORT` variables before rendering, so
the values a run exports for a stack of its own do not change what they check.

## 2026-12-05 · The canonical-checkout tests stay in the integration suite (#15)

**Decision:** `tests/test_canonical_checkout.py` keeps `pytestmark = pytest.mark.integration`, as
the #37 entry chose. The draft on `agent/15-40186` moved its two tests to a `netcup` marker that
every `-m integration` run deselected (question 2713). Hecaton's coordinator review of run 40420
refused to promote that draft because doing so weakened the tests: the base's gate ran these
tests, and the criterion's own command would no longer run them. This branch takes the rest of
that draft: the suite brings up its own Compose stack, the Loki probe POSTs, and the `docker
compose config` tests are marked `integration`.

**What it means for the heavy gate:** `uv run pytest -m integration` passes only on a host where
the running user has the canonical checkout (`OCC_CANONICAL_CHECKOUT`, default
`~/repos/talks/Value_with_Agents_Observability_in_action`), a logged-in `claude`, and the
`~/repos` tree that `tests/test_repo_paths.py` checks. That is netcup, run as the checkout's
owner. Anywhere else those three tests fail loudly and name what is missing, as the E2E rules
require.

## 2026-12-06 · question 3168: the three tests that need Michael's netcup checkout move to a `netcup` marker (#41)

**Answer:** Move the three to a netcup marker. Decided by hecaton's research under Michael's
standing rules, not by Michael.

**What it changes:** `tests/test_canonical_checkout.py` (both tests) and
`tests/test_repo_paths.py::test_every_documented_path_is_in_a_checkout` are marked `netcup`, not
`integration`, and `pyproject.toml` declares the marker. The heavy gate's `uv run pytest -m
integration` no longer selects them; they run by hand as Michael on netcup with `uv run pytest -m
netcup`, and fail loudly anywhere else, naming what is missing, as before. The Test command
becomes `uv run pytest -m "not integration and not netcup"` so the offline run still holds only
tests that pass everywhere. A `netcup` run takes the #25 host lock, because `capture-session.sh`
recreates the demo stack's Collector, but it neither starts nor reuses this checkout's stack: it
uses the canonical checkout's running one. `tests/test_markers.py` pins which command selects which
of the three, and `tests/test_stack_lock.py` and `tests/test_compose_up.py` drive the lock and
the stack wiring for a `netcup` run.

**Why, against the 2026-12-05 entry:** that entry kept the tests in the gate on the condition that
the gate runs on netcup as the checkout's owner. Hecaton's `src/hecaton/run/mainline.py` shows
every heavy gate runs as `hecaton-gate`, with its own home and its own clones of each repo's main,
on Tanjiro or on netcup, so that condition never holds and keeping them only kept main from ever
following staging. Hecaton's own decisions of 2026-11-10 (hecaton#585, hecaton#586) and
2026-11-21 (hecaton#676) settle tests that pass only as Michael on netcup the same way: run by
hand there, never selected by CI or the gate, never skipped. main (b71bdb3) has neither test file,
so no heavy gate has ever passed with these tests in it.

**Cost:** the gate no longer checks the canonical checkout or a real capture run before a
promotion; drift there shows only when `uv run pytest -m netcup` is run on netcup.

## 2026-12-06 · question 3169: the Compose install on Tanjiro goes back to the tiers as a command on Tanjiro (#41)

**Answer:** Back to the run (hecaton#510): the earlier `ssh tanjiro-wsl2 sudo apt-get` was refused
as a root step on netcup that no section of hecaton's root runner covers; correct what the refusal
names and put the same act straight in `escalate`. Decided by the coordinator under Michael's
standing rules, not by Michael.

**What it changes:** the heavy gate still runs on Tanjiro as `hecaton-gate`, and Tanjiro's docker
still has no Compose plugin (`docker compose version` there printed "'compose' is not a docker
command" on 2026-12-06), so every integration test still errors at `docker compose ps`. Run 45878
escalates `sudo apt-get install -y docker-compose` as a command on the host `tanjiro-wsl2`, not as
an ssh hop from netcup, which is what the refusal read as a netcup root step. Nothing in this repo
changes for it. Hecaton's tools.sh gaining the plugin is hecaton#1379.
