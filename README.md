# Pssto

Big opportunities in one place, with a checklist and dates that count back from the deadline.

## Run it

```
py -m pip install -r requirements.txt
py main.py
```

See it on an Android phone: install the **Flet** app, then run `flet run --android main.py`
and scan the QR code. The phone and the computer must be on the same Wi-Fi.

Run the tests: `py -m pytest`

## Files

| File | What it does |
|---|---|
| `main.py` | The app and most screens |
| `browse.py` | Discover: the library, lists, search and filters |
| `mytime.py` | The pages My free time and Life admin |
| `infopages.py` | About, Stay safe, Write to us and Report |
| `applypages.py` | Can I apply, Did you send it, Wrapped and How it works |
| `nextpages.py` | What's next? The page where Psst or Presto shows what it found |
| `guide.py` | The words of the first slides, of How to use Pssto and of the small tips |
| `guidepages.py` | Shows them |
| `signin.py` | Continue with Google |
| `picks.py` | How we pick those openings, and the reasons |
| `applications.py` | Preparing, Sent, Got it, Not this time, and when we ask |
| `route.py` | What is still left after Sent: the stages, whose turn it is, and what comes next |
| `routepages.py` | The flight path, What's still left?, Accept by a date and the three open ones |
| `fit.py` | Compares an opening with what the user told us. That stays on the phone |
| `wrapped.py` | Counts the good things of one month |
| `info.py` | The words of those pages |
| `contact.py` | Our email address and the ready-made emails |
| `freetime.py` | Coloring days, and the PDF |
| `papers.py` | Life admin: the kinds of papers and when we remind |
| `look.py` | Colors (light and dark), fonts and small parts |
| `planner.py` | Dates, checklists, sorting |
| `storage.py` | Saves the user's plan on their own device |
| `courses.py` | Free courses and their study sessions |
| `account.py` | Sign up, sign in, and the plan on the server |
| `confirm.py` | The code that opens a new account |
| `forgot.py` | Forgot my password: a code by email, then a new password |
| `privacy.py` | The words of the Privacy page |
| `supabase.sql` | Makes the table and its rules. Run it once in Supabase |
| `voices.py` | What Psst and Presto say in My plan |
| `notify.py` | Reminders: what to say, and sending it |
| `data/opportunities.json` | The list of opportunities |
| `data/countries.json` | The names of countries for the passport filter |
| `data/courses.json` | The list of free courses |
| `android_res/` | The small white icon of our reminders on Android |
| `tests/` | Automatic tests |

## Add an opportunity

Copy one block in `data/opportunities.json` and change it. Only use dates from the
official site, and put today's date in `checked`. The file is one long line, so open it in an
editor that can format JSON. Leave out what you don't know.

- `id`, `title`, `about`, `link`, `checked`, and `deadline` (`null` when there is none)
- `type`: one of `TYPES` in `planner.py`. `kind`: the small word on the row, like `Internship`
- `fields` and `topics`: `["Any field"]` is for things that fit everybody
- `where`: countries. `anywhere: true` keeps it on the list for every country
- `ages`: `[14, 25]`, or `[18, null]` for 18 and up. `group`: a few words when there is no age rule
- `notes`: colored labels. `level` is `danger`, `stop` (red), `careful` (yellow) or `good` (green)
- `closed: true` when it is not open now. `opens` is the day it opens, and `opens_sure: true`
  only when the official page says so. That day turns into a message for people who tapped the bell
- `flags`: `Free`, `Fully funded`, `Online`, `No degree or experience`
- `for`, `passport`, `learn`, `level`, `degrees`, `diet`, `animals`, `minors`: for the filters
- `steps`: our own checklist. Without it, the app uses the general one in `STEPS`
- `start` and `end`: a project that fits the user's free days goes first

## Add a field

Add the name to its group in `GROUPS` in `planner.py`, and an icon to `FIELD_ICONS` in `look.py`.

## Emails

Everything goes to one Gmail inbox. `+report`, `+opening`, `+ideas` and `+work` in the address let
Gmail put a label on each one.

## Add a course

Copy one block in `data/courses.json`. `reward` says what is really free, and
`certificate` is `free`, `paid` or `none`. `hours` is the whole
course, or `null` when nobody says how long it takes. `finish_by` is the last day for the
certificate, if there is one.

## The first slides

The words and pictures are in `INTRO` at the top of `main.py`. The last slide is always the one
where people pick a character.

## Psst and Presto

The user picks one on the first screen and can change it in Me. Psst is soft, Presto is strict.
Each one has its own pictures in `assets/`: `psst_calendar.png`, `presto_calendar.png` and so on.
When there is nothing to show, `_sorry` means we have not added anything yet, `_empty` means the
user has not saved anything, and `_none` means the field or region hides everything.
In My plan, Presto gives a score from 0 to 10 (`presto_score_7.png`). Psst runs a race: it starts
at #10 and gets to #1 when every step is done (`psst_place_7.png`).
Every step of the way has its own words in `voices.py`.

## Reminders

At most one a day, at the time the user picks in Me. Deadlines speak up 7, 3 and 1 days
before, and on the day. The user's own dates speak up the day before and on the day. Weekly ones
only speak up on the day. In Settings people can also turn on one message about their week, on
Sunday. It is off at first, and it never makes a second message on the same day.

- **Phone:** planned 60 days ahead (opening days and Life admin: a whole year), so they come while the app is closed. This needs the real
  app, see "The Android app" below.
- **Windows:** today's reminder shows when the app opens.

The sound is the normal one of the phone. For our own "pssto" sound, Android needs a sound file
inside the app. It cannot be changed after the first install, so add it before the launch.

## Continue with Google

The button only shows after Google is turned on in Supabase. Both of these must be in the list of
redirect URLs there: `com.heypssto.pssto.auth://oauth_callback` and
`http://127.0.0.1:8127/oauth_callback`.

## The Android app

GitHub can build it for us. Put this folder in a **private** repository, open **Actions**, pick
**Android app** and tap **Run workflow**. After about 15 minutes the file is under **Artifacts**.
It is signed with a test key, which is fine for friends. For Google Play there is a second one,
**Google Play**. It uses our own key. `make_key.py` makes that key once, on your own computer, and
GitHub gets it as two secrets: `UPLOAD_KEY` and `UPLOAD_KEY_PASSWORD`. The key never goes in the code.
Never upload `my_plan.json`, `session.json` or `last_email.txt`.

## Accounts

People can use Pssto without an account. After the first save we ask once. The plan is always
saved on the device first, then in the account, so the app works offline too. Signing in on a new
phone brings both plans together. `my_plan.json` and `session.json` are private: never share them.

The key in `account.py` is public on purpose. The rules in `supabase.sql` make sure that people
only see their own plan. **The secret key and the database password never go in the app.**

## Changing our steps later

When someone saves an opportunity, they get their own copy of the steps. New steps in
`data/opportunities.json` never touch their changes. They can bring our list back with a button.

## Not done yet

- A real message for openings without a known day. That needs a server.
- Local holidays, and more openings from Asia, Africa and Latin America.

## Fonts

Bricolage Grotesque and Figtree, both free under the SIL Open Font License
(`assets/fonts/LICENSES.txt`). They are renamed inside the app.

## AI assistance

This code was written with Claude.
