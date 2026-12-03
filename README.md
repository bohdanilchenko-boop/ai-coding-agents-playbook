# AI Coding Agents Playbook

**House rules for AI coding assistants** like Codex, Claude Code and Cursor, so they work fast on small things, slow down on dangerous ones, and never touch what they must not.

You install it once. After that your assistant knows how to behave in every project.

[Читати українською](README.uk.md)

## The problem

An AI assistant writes code well. It is bad at knowing when to stop.

Without rules you get one of two things:

- **Too slow.** It writes a ten-page plan to fix a typo.
- **Too brave.** It changes your live database, because "the tests passed".

And every new chat starts from zero: it does not remember what you agreed yesterday.

## What you get

- **The assistant matches effort to risk.** A typo is fixed in a minute. Anything that touches money, real users' data or your live site waits for your "yes".
- **It cannot reach your secrets.** A built-in guard stops it from opening passwords and keys, even if it tries.
- **It cannot publish its own unchecked work.** A change goes live only after a second assistant has checked it.
- **A new chat continues where the last one stopped.** Each project keeps one short note with "where we are and what is next".
- **You get short reports.** Three parts: what is done, what is in progress, what is needed from you.

## How a day looks

You open the assistant in your project and type two words:

> **You:** go on
>
> **Assistant:** The next step is the sign-up form. It is a normal-size task. Here is a short plan: (10 lines). Ok?
>
> **You:** ok
>
> **Assistant:** Done. A second assistant checked the change and the tests pass. It is live on the test site: (link). Nothing is needed from you.

Later it reaches something risky:

> **Assistant:** The next step deletes old customer records. This cannot be undone, so I need your "yes" for exactly this change: (link).
>
> **You:** yes

That is the whole interface. Four phrases:

| You say | What happens |
|---|---|
| **go on** | The assistant takes the next step from the project note |
| **ok** | You approve a plan |
| **yes** | You allow one risky action. Each risky action needs its own "yes" |
| **status** | It tells you where things stand and starts nothing |

## Three speeds

The risk decides how careful the assistant is. The size of the task does not.

| Speed | Example | What the assistant does |
|---|---|---|
| **Fast** | A typo, a small bug, a text change | Fixes it, runs the tests, done |
| **Normal** | A new feature, page or screen | Shows a short plan → builds it → a second assistant checks it |
| **Careful** | Real users' data, logins, money, your website address, a launch | Full plan → build → check → all tests → **waits for your "yes"** |

## Who it is for

| You are | What you use it for |
|---|---|
| **A founder or product manager who builds with AI and does not code** | You say what you want and approve plans. The rules make sure nothing risky happens without your "yes", and reports come in plain language |
| **A solo developer with several assistants running at once** | They stop stepping on each other: each one works in its own copy, sees what the others have open, and hands work over through the project note |
| **A freelancer or small agency with client projects** | Client data folders can be marked "read only". Nothing reaches the client's live site without your approval of that exact version |
| **A small team that is starting to use AI assistants** | One shared page of rules instead of every person inventing their own prompt. The same safety guard on every computer |
| **Anyone tired of re-explaining the project in every new chat** | The project note keeps focus, steps and what is next. A new chat reads it and continues |

**Typical situations it handles**

- "Fix this small thing" → done in one go, with no ceremony.
- "Build this feature" → a short plan you approve, then code, then a check by a second assistant.
- "We are launching" or "this touches payments" → the assistant prepares everything and stops for your decision.
- A big project that does not fit one chat → cut into small steps listed in the project note; each chat takes the next one.
- A bug slipped through → the assistant fixes the bug and also the check that should have caught it.

**It is probably not for you if**

- you use an AI assistant only to ask questions and never let it change files;
- your company already has a strict review and release process that you cannot change. Then take just the guard and the project note;
- you work on Windows without WSL. The scripts need bash.

## How solid is it

Honest answers, so you can decide for yourself.

- **It grew out of real work.** Several months of daily use on live products, with several assistants in parallel. Most rules exist because something went wrong once.
- **The safety parts are tested.** The guard, the merge gate, the installers and the checks have their own automatic tests: 10 test sets, one command (`bash scripts/test.sh`), all passing. The published copy was downloaded fresh and tested again.
- **It was read by an outsider before release.** A separate reviewer with no context went through every file looking for mistakes, broken links and unclear instructions; the problems found were fixed.
- **It is small.** About 50 files. You can read all of it in an evening and know exactly what runs on your computer.
- **What is less proven.** The process was shaped by one person, not a large team. The connection to each assistant depends on that assistant's version and may need a small fix after its updates. The guard reduces accidents; it does not replace backups or access control.

## Start in 5 minutes

You need a Mac or Linux computer with `git` and `python3`, and at least one assistant installed (Codex, Claude Code or Cursor).

**1. Download it**

```bash
git clone https://github.com/bohdanilchenko-boop/ai-coding-agents-playbook.git ~/work/harness
```

**2. See what the installer would change** (it changes nothing yet)

```bash
bash ~/work/harness/scripts/bootstrap.sh --dry-run
```

**3. Install**

```bash
bash ~/work/harness/scripts/bootstrap.sh
```

**4. Connect your first project.** Copy the file [`templates/NEXT.md`](templates/NEXT.md) into your project folder and write one line in it: what you are working on now. Open your assistant in that folder and type `go on`.

The installer keeps a backup copy of every settings file it edits. Exactly what it changes, how to set up checking by a second assistant, and how to remove everything: **[Setup and reference](docs/SETUP.md)**.

## What is in the box

| What | In plain words | File |
|---|---|---|
| The rules page | One page every assistant reads first | [`AGENTS.md`](AGENTS.md) |
| The process | When to plan, when to check, when to ask you | [`rules/workflow.md`](rules/workflow.md) |
| Four roles | Researcher finds facts. Planner writes the plan. Executor builds. Reviewer checks. Nobody checks their own work | [`agents/`](agents) |
| Skills | Ready-made instructions: how to plan a feature, design a screen, hand work over to the next chat, report status | [`skills/`](skills) |
| The guard | Blocks reading secrets, changing protected folders and publishing straight to the main version | [`scripts/hooks/`](scripts/hooks) |
| The merge gate | Lets a change in only when tests pass and another assistant approved exactly this version | [`scripts/merge-pr.sh`](scripts/merge-pr.sh) |
| The project note | One file per project: focus, steps, what is next | [`templates/NEXT.md`](templates/NEXT.md) |

There is no server, no account and no subscription. It is text files and a few small scripts. Everything stays on your computer.

## Questions

**Do I need to be a programmer?**
To install it you run three commands in the terminal. After that you talk to the assistant in normal words. Setting up the automatic checking of changes on GitHub is more technical; the [setup guide](docs/SETUP.md) walks through it.

**Which assistants does it work with?**
Codex, Claude Code and Cursor are set up automatically. Any other assistant that reads a file called `AGENTS.md` can use the rules too.

**Will it break my current setup?**
The installer shows what it will change before it does anything, backs up the settings files it edits, and never replaces a skill you already have. One thing to know: the guard then works in **all** your projects on this computer, not only the ones you connect.

**Can I change the rules?**
Yes, and you should. The whole process is two text files: `AGENTS.md` and `rules/workflow.md`. Make your own copy (a "fork" on GitHub) and edit them.

**Is the guard real protection?**
It is a seat belt, not a vault. It stops the usual ways an assistant gets to secrets or publishes unchecked work. It is not protection against a deliberate attack, so keep truly sensitive passwords out of the assistant's reach.

**In what language can I talk to it?**
Any. The rules are written in English and the four command words are English, but you can add your own words to `AGENTS.md`.

## Where it comes from

I built this for my own daily work with several AI assistants running at once, and tuned it every time something went wrong. It is opinionated. Take what helps and change the rest.

One habit is worth keeping: a rule that protects something you cannot undo (money, people's data, a live site) should be a script that says "no", not a sentence the assistant may forget.

## Credits

- `skills/verification-before-completion` comes from [obra/superpowers](https://github.com/obra/superpowers) (MIT, Copyright (c) 2025 Jesse Vincent).
- The checks in `scripts/floor-guard.py` are based on [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) (MIT, Copyright (c) 2025 Addy Osmani).

Their license notices are in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## License

[MIT](LICENSE). This is a gift to the community: use it, change it, share it.
