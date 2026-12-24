# Project 1: Waitlists 🐻

> _"A section is full. A student wants in. What happens next is your job."_

Welcome to CSM Tech! In this project you'll rebuild the **section waitlist** feature of
[Scheduler](https://scheduler.csmentors.org), the app CSM uses for section sign-ups and
attendance. Waitlists touch every layer of the stack, so by the end you'll have worked with:

- **Django models** and the ORM (`csm_web/scheduler/models.py`)
- **Django REST Framework** API endpoints (`csm_web/scheduler/views/`)
- **React + TypeScript** with **React Query** (`csm_web/frontend/src/`)
- **Git & GitHub** the way the team actually uses them: branches, commits, pushes, PRs

This is the real `csm_web` codebase, not a toy. A handful of functions have been hollowed out;
everything around them is production code. Reading the code _around_ your problems is half the
point, so take your time.

---

## Table of Contents

- [Logistics](#logistics)
- [Phase 0: Setup](#phase-0-setup)
- [Background: How Waitlists Work](#background-how-waitlists-work)
- [Phase 1: Models](#phase-1-models)
- [Phase 2: API](#phase-2-api)
- [Phase 3: Frontend](#phase-3-frontend)
- [Phase 4: Ship It](#phase-4-ship-it)
- [Appendix: Codebase Tour](#appendix-codebase-tour)
- [Appendix: Git Cheat Sheet](#appendix-git-cheat-sheet)
- [Appendix: Troubleshooting](#appendix-troubleshooting)

---

## Logistics

|                |                                                                                        |
| -------------- | -------------------------------------------------------------------------------------- |
| **Points**     | 21 total (shown next to each problem)                                                  |
| **Submission** | A pull request in **your private copy** of this repo (see [Phase 4](#phase-4-ship-it)) |
| **Help**       | Ask in the tech channel or ping your onboarding lead. Asking early is encouraged!      |

### The autograder

Every problem can be checked with one command from the repo root:

```bash
python3 grader            # grade everything
python3 grader -q 3       # grade only Problem 3
python3 grader -q 4 -q 5  # grade Problems 4 and 5
python3 grader -v         # print the full output of every failing test
python3 grader --list     # list problems, points, and which file each one is in
```

Backend tests run inside the `django` Docker container (start it with `docker compose up -d`).
If you'd rather use your local virtualenv and Postgres, add `--local`. Frontend tests run with
Jest on your machine, so you need `npm ci` (which `setup.sh` already runs).

The tests the grader runs are in the repo, and you should read them:

| Problems | Tests                                                                   |
| -------- | ----------------------------------------------------------------------- |
| 1–3      | `csm_web/scheduler/tests/onboarding/test_models_onboarding.py`          |
| 4–7      | `csm_web/scheduler/tests/models/test_waitlisted_student.py`             |
| 8        | `csm_web/scheduler/tests/models/test_capacity_increase_waitlist_add.py` |
| 9–10     | `csm_web/frontend/src/tests/onboarding/`                                |

> **Do not edit the tests.** If you think a test is wrong, ask. You might be right!

### Where to write code

Each problem's code goes between markers like these:

```python
# BEGIN PROBLEM 3
"*** YOUR CODE HERE ***"
# END PROBLEM 3
```

```tsx
// BEGIN PROBLEM 9
throw new Error("Problem 9 not implemented ...");
// END PROBLEM 9
```

Replace the placeholder with your implementation. You're allowed to add helper functions, but
**don't change function signatures or reformat the code around your problem.** Part of the
exercise is fitting into code that already exists, and reviewers want small, focused diffs.

### Problems build on each other

Later problems call code you wrote in earlier ones. For example, Problem 6 relies on Problems 1
and 3. Work through them **in order**. If a later problem fails, re-run the earlier ones first.

---

## Phase 0: Setup

### Problem 0: Git, set up your branch (1 pt)

1. **Make your own private copy of this repo.** This repo is a GitHub _template_: you don't
   push to it, you copy it.

   1. On the [project repo](https://github.com/csmberkeley/csm-tech-onboarding-proj1), click
      **Use this template → Create a new repository**.
   2. Set the owner to **your own GitHub account**, name it `csm-tech-onboarding-proj1`, and
      choose **Private**. Please keep it private so future members can't see your solutions.
   3. In your new repo, go to **Settings → Collaborators** and invite your onboarding lead. They
      review your PR, so they need access.
   4. Clone **your** copy (not the csmberkeley one):

      ```bash
      git clone https://github.com/<your-github-username>/csm-tech-onboarding-proj1.git
      cd csm-tech-onboarding-proj1
      ```

2. Follow the **Installing** section of the [README](../README.md) to install the requirements
   and run `./setup.sh`.

3. Make sure git knows who you are (use the email tied to your GitHub account):

   ```bash
   git config --global user.name "Oski Bear"
   git config --global user.email "oski@berkeley.edu"
   ```

4. **Never work directly on `main`**, even in your own repo. On the team, `main` is what's
   deployed, and every change goes through a branch and a PR. Get in the habit now:

   ```bash
   git switch -c onboarding/<your-name>     # e.g. onboarding/oski
   ```

5. Start the app and check that it runs:

   ```bash
   docker compose up -d
   docker compose exec django python3 csm_web/manage.py createtestdata
   ```

   Open <http://localhost:8000/admin/>, log in as `demo_user` / `pass`, then go to
   <http://localhost:8000>. Click around. Find a course, open its sections, and look at
   the **Enrolled** and **Waitlisted** counts on the cards.

   > The app is **partially broken** right now because the waitlist code is missing. That's
   > expected. You're about to fix it.

6. Check your setup:

   ```bash
   python3 grader -q 0
   ```

---

## Background: How Waitlists Work

Read this section before you write any code.

Every **Course** has many **Sections**. Each section has a mentor (`Section.mentor`), one or more
meeting times (`Spacetime`s), and two capacities:

- `capacity`: how many students can enroll
- `waitlist_capacity`: how many students can wait in line

```
             ┌──────────── Section (capacity=2, waitlist_capacity=3) ───────────┐
 enrolled →  │  Student(alice, active)   Student(bob, active)                   │
 waitlist →  │  WaitlistedStudent(carol, position=1)                            │
             │  WaitlistedStudent(dan,   position=3)   ← positions can have gaps│
             └──────────────────────────────────────────────────────────────────┘
```

Some details to keep in mind:

- **Profiles.** `Student`, `Mentor`, `Coordinator`, and `WaitlistedStudent` are all _profiles_
  (see the abstract `Profile` model). A profile links a `User` to a `Course`. A user gets a new
  `Student` profile for each section they enroll in.
- **We never delete history.** Dropping a student or waitlisted student sets `active=False`
  instead of deleting the row. **Most queries should filter on `active=True`.**
- **Positions.** A waitlisted student's `position` is assigned when they join (max + 1) and is
  never compacted. Their _rank_, meaning "you are #2 in line", is computed when someone asks
  for it.
- **Swapping.** A student enrolled in one section can join _another_ section's waitlist. When
  they get promoted, they're automatically dropped from their old section, and **that** section
  now has an open seat, so _its_ waitlist should be promoted too (a cascade!).
- **Coordinators** run a course. They can drop anyone, add anyone, and change capacities.

These helpers already exist. You'll use them a lot:

| Helper                             | Where              | What it does                                                                         |
| ---------------------------------- | ------------------ | ------------------------------------------------------------------------------------ |
| `get_object_or_error(qs, **kw)`    | `views/utils.py`   | Like `qs.get(**kw)`, but raises 403/404 properly                                     |
| `add_student(section, user)`       | `views/section.py` | Enrolls a user in a section (checks capacity, etc.)                                  |
| `swap_into_section(section, user)` | `views/section.py` | Moves an enrolled student to a new section; returns the old section's id (or `None`) |
| `logger.info(...)`                 | `views/utils.py`   | Logging, so we can debug production issues                                           |

---

## Phase 1: Models

Everything in this phase is in **`csm_web/scheduler/models.py`**.

> **Before you start:** skim [Django's "Making queries"](https://docs.djangoproject.com/en/5.0/topics/db/queries/)
> docs, especially `filter`, `exclude`, `count`, `exists`, and the "lookups that span
> relationships" section (`section__mentor__course=...`).

### Problem 1: Section capacity properties (1 pt)

Implement three properties on `Section`:

- `current_waitlist_count`: the number of **active** waitlisted students in this section
- `is_waitlist_full`: `True` when the waitlist has reached `waitlist_capacity`
- `is_section_full`: `True` when the active students have reached `capacity`

`current_student_count`, just above them, is a complete example of the first one.

```bash
python3 grader -q 1
```

### Problem 2: Waitlist positions (1 pt)

Fill in the start of `WaitlistedStudent.save`. When an **active** waitlisted student with no
position is saved, give it a position one greater than the largest position among the **other**
active waitlisted students **in the same section**, or `1` if there are none.

A few edge cases:

- If a position was set explicitly (`position=7`), keep it.
- Saving an existing waitlisted student again must **not** change its position.
- Positions are per section.

> **Hint:** `.order_by("-position").values_list("position", flat=True).first()` returns
> the largest position, or `None` if there aren't any.
> Why `.exclude(pk=self.pk)`? Think about what happens when you re-save a row.

```bash
python3 grader -q 2
```

### Problem 3: Waitlist eligibility (2 pts)

Implement two methods on `User`:

**(a) `can_waitlist_in_course(course, bypass_enrollment_time=False)`.** Apply these rules in order:

1. Restricted course and the user isn't whitelisted → `False`
2. `bypass_enrollment_time` is set (coordinators adding students) → `True`
3. The user has `priority_enrollment` → is _now_ strictly between `priority_enrollment` and
   `course.enrollment_end`?
4. Otherwise → is the course open (`course.is_open()`)?

**(b) `can_enroll_in_waitlist(course)`.** A user can be on at most `course.max_waitlist_enroll`
active waitlists per course. Return whether they're under that limit.

> **Hint:** `can_enroll_in_course` right above is nearly the same as (a). Read it carefully.
> For "now", use `timezone.now()` (Django's timezone-aware clock), never `datetime.now()`.

```bash
python3 grader -q 3
```

> ✅ **Git checkpoint.** Commit your Phase 1 work. Make small, focused commits with
> clear messages:
>
> ```bash
> git add -p        # review each change before staging it!
> git commit -m "Implement waitlist model logic (Problems 1-3)"
> ```

---

## Phase 2: API

Now you'll write the endpoints the frontend calls. Look at `csm_web/scheduler/urls.py` to see how
URLs map to view functions; every `waitlist/...` route is there.

> **Before you start:** read the `view`, `add`, and `count_waitlist` functions in
> `views/waitlistedStudent.py`. They're complete and show the conventions you'll follow:
> `@api_view`, `get_object_or_error`, raising `PermissionDenied`/`NotFound`, and returning a
> `Response` with an explicit status code.

### Problem 4: Drop from waitlist endpoint (2 pts)

**`PATCH /api/waitlist/<pk>/drop/`** in `views/waitlistedStudent.py`, function `drop`.

`pk` is the **WaitlistedStudent's** id, not a section id.

| Situation                                                         | Result                                                               |
| ----------------------------------------------------------------- | -------------------------------------------------------------------- |
| No WaitlistedStudent with that id                                 | `404`, `NotFound("Student is not on the waitlist for this section")` |
| Requester is neither that student nor a coordinator of the course | `403`, `PermissionDenied`                                            |
| Otherwise                                                         | mark inactive, save, log it, `204 No Content`                        |

Remember: **don't delete the row.** Test `test_drop_preserves_position` checks this.

```bash
python3 grader -q 4
```

### Problem 5: Waitlist position endpoint (2 pts)

**`GET /api/waitlist/<pk>/position/`** in `waitlistedStudent.py`, function `position`
(`pk` is a section id).

Return `{"position": rank}`, where `rank` is the user's 1-indexed place in line among **active**
waitlisted students. Because positions have gaps (Problem 2), the stored `position` field is
_not_ the answer. If the user isn't actively waitlisted, raise
`NotFound("You are not on the waitlist for this section.")`.

> **Question to think about:** if positions are `[1, 3, 4]` and you're `4`, what's your rank?

```bash
python3 grader -q 5
```

### Problem 6: Join a section or its waitlist (3 pts)

`_add_to_waitlist_or_section(section, user, *, bypass_enrollment_time=False)` in
`waitlistedStudent.py`. Both the student-facing `add` endpoint and the coordinator-facing
`add_by_coord` endpoint call it, so read both callers first.

The comment inside the function lists seven checks **in order**, with the exact error messages. The tests
compare messages exactly, so copy them carefully. The key decision:

```
section has an open seat?
├── yes → enroll now (swap if they're already in another section)  → return a Response
└── no  → validate & create a WaitlistedStudent                    → return None
```

Run the checks in the order listed. For example, a mentor trying to waitlist in their own
course should get the _mentor_ error, even if the waitlist is also full.

```bash
python3 grader -q 6
```

### Problem 7: Promote students off the waitlist (3 pts)

`add_from_waitlist(pk)` in **`views/section.py`**. This runs whenever a seat might have opened:
a student drops (`StudentViewSet.drop` in `views/student.py`), a coordinator removes someone,
or a student swaps out.

This is the hardest problem. Its comment walks through the algorithm. Two concepts are new:

1. **`transaction.atomic()` + `select_for_update()`.** Two students could drop at the same moment,
   and we must never promote the same person twice or overfill a section. `select_for_update()`
   locks the rows until the transaction ends. Read the comment in `SectionViewSet.students`
   (same file) for how the existing code uses this pattern.
2. **The cascade.** If promoting Carol pulled her out of Section B, Section B now has a free seat,
   so call `add_from_waitlist` on Section B. Do this _after_ the `with transaction.atomic():`
   block ends, so you aren't holding a lock on Section A while working on Section B.

> **Hint:** promote **at most one** student per call. A student who can no longer enroll
> (`swap_into_section` raises `PermissionDenied`) should be marked inactive and skipped, so the
> next person in line gets a chance.

```bash
python3 grader -q 7
```

### Problem 8: Capacity increase fills from the waitlist (1 pt)

In `SectionViewSet.partial_update` (`views/section.py`), when a coordinator **raises** a section's
capacity, fill the new seats from the waitlist. Keep calling `add_from_waitlist` until the section
is full or a call doesn't return `201 Created`. Decreasing capacity must **not** drop anyone.

```bash
python3 grader -q 8
```

> ✅ **Git checkpoint.** Commit Phase 2. Then try the feature for real: run `createtestdata`
> again, log in as a student, fill a section, and join its waitlist from the UI. The
> Django admin (<http://localhost:8000/admin/>) has a **Waitlisted students** page where you
> can inspect what happened.

---

## Phase 3: Frontend

> **Before you start:**
>
> - Skim the [React Query v4 docs](https://tanstack.com/query/v4/docs/react/overview) on
>   **queries**, **mutations**, and **query invalidation**.
> - Read `csm_web/frontend/src/utils/api.tsx`. `fetchNormalized` and `fetchWithMethod` wrap
>   `fetch` and add the `/api/` prefix, trailing slash, and CSRF token for you.
> - Note how the backend's `snake_case` becomes `camelCase` in TypeScript (`waitlist_capacity` →
>   `waitlistCapacity`). The `djangorestframework-camel-case` package handles this.

### Problem 9: Waitlist query hooks (2 pts)

In `csm_web/frontend/src/utils/queries/sections.tsx`:

- **(a) `useWaitlistPosition(sectionId)`**: a `useQuery` hook that fetches the endpoint from
  Problem 5. Use the query key `["waitlist", sectionId, "position"]`.
- **(b) `useDropWaitlistMutation(waitlistedStudentId)`**: a `useMutation` hook that calls the
  endpoint from Problem 4, then invalidates `["sections"]`, `["waitlist"]`, and `["profiles"]`
  so every screen showing that data refetches.

Both have a complete example in the same file (`useSection` and
`useEnrollStudentToWaitlistMutation`). Follow the conventions you see there:
`handlePermissionsError`, `ServerError`, `handleRetry`, and `handleError`.

> **Why invalidate?** React Query caches responses. After you drop off a waitlist, the cached
> "you are #2 in line" is stale. Invalidating tells React Query to refetch.

```bash
python3 grader -q 9
```

### Problem 10: Section card enroll button (2 pts)

In `csm_web/frontend/src/components/course/SectionCard.tsx`, fill in the three
`PROBLEM 10` regions:

1. `isEnrolledFull` and `isFull`
2. `shouldUseWaitlist` inside `enroll()`
3. the button label

| Section seats | Waitlist | Button                                      |
| ------------- | -------- | ------------------------------------------- |
| open          | (any)    | **ENROLL** → `PUT sections/<id>/students`   |
| full          | open     | **JOIN WAITLIST** → `PUT waitlist/<id>/add` |
| full          | full     | **FULL** (disabled)                         |

```bash
python3 grader -q 10
```

Then **see it in the browser**: open a course page (<http://localhost:8000>), find full and
non-full sections, and click through. Webpack in the `node` container rebuilds on save, but
you'll need a hard refresh (`Cmd/Ctrl + Shift + R`).

> ✅ **Git checkpoint.** Commit Phase 3.

---

## Phase 4: Ship It

### Problem 11: Git, ship it (1 pt)

Real work at CSM Tech goes through pull requests. Let's do one.

1. Make sure everything passes: `python3 grader`.
2. Look over your own diff the way a reviewer would:
   ```bash
   git diff main...HEAD
   ```
   Remove stray `print`s and `console.log`s. Make sure you only changed code inside the
   `BEGIN/END PROBLEM` blocks (plus any helpers you added).
3. Push your branch:
   ```bash
   git push -u origin HEAD
   ```
4. Open a pull request from your branch into **your own repo's** `main` (`gh pr create` or on
   github.com). In the description:
   - A one-paragraph summary of how the waitlist works, in your own words
   - The trickiest bug you hit and how you found it
   - One thing in the codebase you found confusing or would improve
5. Request a review from your onboarding lead (you invited them as a collaborator in
   Problem 0) and post the PR link in the tech channel.
6. Run the final check **while the PR is still open**:
   ```bash
   python3 grader -q 11
   ```
7. Address your lead's comments by pushing more commits to the same branch. The PR updates
   on its own. **Don't merge until your lead approves.** After that, merging into your own
   `main` is up to you.

You need at least **3 commits** on your branch, a clean working tree, and everything pushed. If
the [GitHub CLI](https://cli.github.com) (`gh`) is installed and logged in, the grader also
checks that your PR exists.

### Extra (ungraded)

- **Merge conflict drill.** Ask your lead to push a small change to **your repo's** `main` that
  touches a file you edited. As a collaborator, they can. (Or do it yourself: edit that file
  on `main` with GitHub's web editor.) Then run `git fetch && git rebase origin/main`, resolve
  the conflict, and `git push --force-with-lease`. You'll do this a lot.
- **Write a test.** Add a test to `test_waitlisted_student.py` for a case nobody covered.
  For example: what happens when a coordinator lowers `waitlist_capacity` below the current
  waitlist size?
- **Run the linters** the same way pre-commit does: `pre-commit run --all-files`.

---

## Appendix: Codebase Tour

```
csm_web/                         ← Django project root (manage.py lives here)
├── csm_web/settings.py          ← Django settings (DB, installed apps, auth)
├── scheduler/                   ← the main Django app
│   ├── models.py                ← ★ database tables (Phase 1)
│   ├── serializers.py           ← model ⇄ JSON conversion for the API
│   ├── urls.py                  ← URL → view routing
│   ├── views/                   ← ★ API endpoints (Phase 2)
│   │   ├── section.py           ←   sections, enrollment, add_from_waitlist
│   │   ├── waitlistedStudent.py ←   /api/waitlist/...
│   │   ├── student.py           ←   dropping students, attendance
│   │   └── utils.py             ←   logging & lookup helpers
│   ├── admin.py                 ← the /admin site coordinators use
│   ├── factories.py             ← fake data for tests & createtestdata
│   ├── management/commands/     ← `manage.py <command>` scripts
│   └── tests/                   ← pytest tests
└── frontend/
    ├── src/
    │   ├── components/          ← ★ React components (Phase 3)
    │   ├── utils/api.tsx        ← fetch wrappers
    │   ├── utils/queries/       ← ★ React Query hooks, one file per resource
    │   ├── utils/types.tsx      ← TypeScript types for API responses
    │   ├── css/                 ← SCSS styles
    │   └── tests/               ← Jest tests
    └── templates/               ← the HTML shell Django serves
grader                           ← the autograder you've been running
onboarding/                      ← this spec + autograder source
```

**How a click becomes a database row:**
`SectionCard.tsx` button → `useEnrollStudentToWaitlistMutation` (`queries/sections.tsx`) →
`fetchWithMethod("waitlist/5/add", PUT)` (`api.tsx`) → `urls.py` → `waitlistedStudent.add` →
`_add_to_waitlist_or_section` → `WaitlistedStudent.objects.create(...)` → `WaitlistedStudent.save`
→ Postgres.

---

## Appendix: Git Cheat Sheet

| I want to…                      | Command                                             |
| ------------------------------- | --------------------------------------------------- |
| see what changed                | `git status`, `git diff`                            |
| stage changes chunk-by-chunk    | `git add -p`                                        |
| commit                          | `git commit -m "Short, imperative summary"`         |
| see history                     | `git log --oneline --graph`                         |
| undo unstaged changes to a file | `git restore <file>`                                |
| unstage a file                  | `git restore --staged <file>`                       |
| switch / create branches        | `git switch <branch>`, `git switch -c <new-branch>` |
| get the latest `main`           | `git fetch origin && git rebase origin/main`        |
| push a new branch               | `git push -u origin HEAD`                           |
| fix the last commit message     | `git commit --amend` (only before pushing!)         |

**Commit message style:** imperative mood, ≤ 72 chars: _"Add waitlist position endpoint"_,
not _"added stuff"_ or _"fixes"_.

---

## Appendix: Troubleshooting

**`Could not find a way to run the backend tests.`**
Start Docker Desktop and run `docker compose up -d`. Check `docker compose ps` shows `django` as
running.

**`Test took longer than 10s. Do you have an infinite loop?`**
Some tests do `while not section.is_section_full: <enroll someone>`. If `is_section_full`
never becomes `True` (Problem 1) or enrolling never succeeds, the loop spins forever, so the
grader kills it.

**`Expected a Response ... but received a <class 'NoneType'>`**
Your view returned nothing. Every path through a DRF view must `return Response(...)` or raise.

**My change isn't showing up in the browser.**
Hard refresh (`Cmd/Ctrl + Shift + R`). Check `docker compose logs -f node` for webpack errors.

**I want to poke at the database.**
`docker compose exec django python3 csm_web/manage.py shell_plus` opens an interactive shell
with every model already imported. Try `Section.objects.first().waitlist_set.all()`.

**Pre-commit failed when I committed.**
The hooks auto-format your code (black, prettier, etc.). Run `git add -p` to stage the fixes,
then commit again.

For setup issues, see the README's [Troubleshooting](../README.md#troubleshooting) section.
