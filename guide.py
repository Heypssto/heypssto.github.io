"""The words of the first slides, of How to use Pssto, and of the small tips.

Keep them simple: many users are young, and English is not everybody's first language.
"""

# ---------- the first slides ----------

PSST_HELLO = {
    "picture": "psst_happy.png", "color": "yellow", "title": "Hi, I'm Psst!",
    "text": "I collect things you can apply to: scholarships, competitions, camps, internships, "
            "volunteering, universities and free courses. There are more than {count} in here "
            "right now. Tell me what you like and I'll show you the ones that fit."}
PRESTO_HELLO = {
    "picture": "presto.png", "color": "cream", "title": "I'm Presto.",
    "text": "Psst gets excited and forgets the date. I don't. Save something, and you get a list "
            "of small things to do, each with its own day. You also get a reminder before it "
            "closes. If you skip a step, I will notice."}
GOOD_TO_KNOW = [
    ("money", "Pssto is free", "You don't need an account to use it. An account only keeps your "
                               "plan safe if you lose your phone."),
    ("link", "You apply on their website", "We show you where to go and what to prepare. The "
                                           "form is always on the official page."),
    ("age", "Under 18? You're welcome here", "Put your age in Settings and we hide what you are "
     "too young for. Talk to a parent or an adult you trust before you pay, travel or send your "
     "papers to anyone."),
    ("check", "Check the date yourself too", "We read the official pages, but they can change "
                                             "after we looked."),
]

# The five parts of "The short version". Also one of the first slides.
PATH = [
    ("Find", "On Discover, pick a field you like or search for a word, like physics or Paris."),
    ("Check", "Open it. Read who can apply, what it costs and the colored labels."),
    ("Save", "Tap Save to my plan. It moves to My plan and gets a list of steps."),
    ("Prepare", "Do the steps one by one and tick them. Their dates are in Calendar too."),
    ("Apply", "Send it on the official page. Then come back and tap Sent, and we plan what comes "
              "next."),
]

# ---------- How to use Pssto ----------

# Every question: the words, the steps, and a button (label, where it goes) or None.
QUESTIONS = {
    "Finding things": [
        ("I don't know where to start",
         ["Open Me and pick one or two fields you like.",
          "Go to Discover. The yellow card at the top shows a few that fit you, and why.",
          "Open one. If you like it, tap Save to my plan. That's enough for the first day."],
         ("Pick my fields", "me")),
        ("I'm looking for something specific",
         ["On Discover, type a word in the search box. A city, a job or a subject all work.",
          "Or scroll down and pick a kind, like Scholarships or Volunteer.",
          "Too many? Tap Filters and choose a region, free ones only, or online ones."],
         ("Open Filters", "filters")),
        ("What do the colored labels mean?",
         ["Read them before you save something:"], None),  # the page draws the labels here
        ("Can I apply to this one?",
         ["Open the opening and tap Can I apply?",
          "The first time, we ask your age, where you live, what you study and your languages. "
          "Fill in only what you want. It stays on your phone.",
          "Then you see what fits, what doesn't, and what you need to check yourself. It is our "
          "guess. The official page decides."],
         ("Fill in About you", "about you")),
        ("I want to learn something for free",
         ["On Discover, scroll down to the kinds and tap Learn.",
          "Pick a course and choose your study days. They go to your calendar."],
         ("See the courses", "learn")),
    ],
    "Getting it done": [
        ("What happens when I save something?",
         ["It goes to My plan with a list of steps. The dates of the steps are our suggestion, "
          "not official.",
          "Tap the circle when a step is done. Tap the pencil to change its words or its day.",
          "Missing something? Add your own step under the list."],
         ("Open My plan", "plan")),
        ("I sent it. What now?",
         ["Open it and tap Sent. The old reminders stop.",
          "Tell us what is still left, like an interview or a language score. You get a route "
          "that shows whose turn it is.",
          "Tap a stop on the route when it is done. We can't see their website, so you do the "
          "ticking.",
          "When they answer, tap Got it or Not this time."],
         ("Open My plan", "plan")),
        ("How do the reminders work?",
         ["Turn on Notifications in Settings. You get one message a day at most, and only when "
          "there is something to say.",
          "You can pick the hour, and send yourself a test.",
          "Psst and Presto remind you of the same things. Only the way they talk is different."],
         ("Open Settings", "settings")),
    ],
    "Your time": [
        ("What is on the calendar?",
         ["Everything you saved: deadlines, steps, study days and your own dates.",
          "Each kind has a color. The names of the colors are under the month.",
          "Tap a day to see only that day. Add an exam or a birthday at the bottom."],
         ("Open Calendar", "calendar")),
        ("What is My free time?",
         ["Color the days when you are free, for example your summer holiday.",
          "Then an opening can tell you how many free days you have before it closes.",
          "You can also save it as a page and send it to a boss or a host."],
         ("Color my days", "free time")),
        ("What is Life admin?",
         ["For papers that run out, like a passport, a residence permit or a language test.",
          "Put in the date and we remind you early. These dates stay on your phone."],
         ("Open Life admin", "life admin")),
    ],
    "Your phone and your safety": [
        ("Do I need an account?",
         ["No. Without one, your plan is only on this phone.",
          "With one, you can sign in on a new phone and everything is there.",
          "You need to be 16 or older to make one."],
         ("Open my account", "account")),
        ("I didn't get the code",
         ["Look in your spam. The email is from Pssto.",
          "Wait a minute, then tap Send a new code. Only the last code works.",
          "Closed the app? Sign in with the same email and password, and we send a new one."],
         ("Open my account", "account")),
        ("I forgot my password",
         ["On the Sign in page, tap Forgot password? and type your email.",
          "We send you a code. Type it in Pssto and pick a new password.",
          "No email? Look in your spam. If you came in with Google, use that button."],
         ("Open my account", "account")),
        ("I'm under 18",
         ["Put your age in Settings. We hide openings you are too young or too old for.",
          "Tell a parent or an adult you trust when something costs money, is far away, or asks "
          "for your papers.",
          "Something feels strange? Don't answer them. Tap Report on the opening and tell us."],
         ("Read Stay safe", "safety")),
        ("Something is wrong or missing",
         ["For one opening: open it, scroll down and tap Report this opening.",
          "For everything else: write to us. A real person reads it."],
         ("Write to us", "contact")),
    ],
}

LABELS = [
    ("stop", "Red is a rule or a danger. Read this one first."),
    ("careful", "Yellow means be careful. It can be a fee, no pay, or hard to get in."),
    ("good", "Green is good news, like a free place or a paid trip."),
]

# ---------- small tips ----------

# The first time somebody opens a page. "Got it" puts them away for good.
TIPS = {
    "opening": ("How to read this page",
                "The colored labels are the important rules. Your steps are further down. Like "
                "it? Tap Save to my plan."),
    "calendar": ("This is your calendar",
                 "What you save lands here by itself. Tap a day to look closer. The colors are "
                 "explained under the month."),
    "plan": ("This is your to-do place",
             "Tap one to see its steps. When you have sent it, open it and tap Sent."),
}


def count_words(number):
    """2906 becomes "2,900". A round number stays true a little longer."""
    return f"{number // 100 * 100:,}"
