"""Pssto: the screens. Run it with:  py main.py"""

import asyncio
import calendar
import os
from datetime import date, datetime, timedelta
from functools import partial

import flet as ft

import account
import applications
import courses
import freetime
import notify
import papers
import planner
import privacy
import storage
import voices
from applypages import ApplyScreens
from browse import BrowseScreens
from confirm import ConfirmScreens
from forgot import ForgotScreens
from guidepages import LAST_SLIDE, GuideScreens
from infopages import InfoScreens
from look import DAY_COLORS, FONTS, LIGHT, PLUM, RED, Look
from mytime import TimeScreens
from nextpages import NextScreens
from routepages import RouteScreens
from signin import GoogleScreens

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "data", "opportunities.json")
COUNTRY_FILE = os.path.join(HERE, "data", "countries.json")
COURSE_FILE = os.path.join(HERE, "data", "courses.json")
# On a phone Flet gives the app its own private folder. On a computer we use ours.
PLAN_FILE = os.path.join(os.getenv("FLET_APP_STORAGE_DATA", HERE), "my_plan.json")

SESSION_FILE = os.path.join(os.path.dirname(PLAN_FILE), "session.json")

ENGLISH = ft.Locale("en", "GB")  # weeks start on Monday
DOTS = {"deadline": RED, "step": "#E08A00", "event": "#A05CB5",
        "stage": "#C2456B", "course": "#1F9A8A", "paper": "#3D7DD8", "opening": "#1F9A8A"}
KIND_NAMES = {"deadline": "Deadline", "step": "Step", "event": "Your date",
              "stage": "After Sent",              "course": "Course", "paper": "Life admin", "opening": "Opening"}
REPEAT_NAMES = {None: "Never", "week": "Weekly", "month": "Monthly", "year": "Yearly"}
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
HOURS_A_WEEK = [1, 2, 3, 5, 8, 12]
NOTIFY_HOURS = [7, 8, 9, 12, 15, 18, 20]


def nice_date(day):
    return f"{day.day} {day.strftime('%b')}"


def nice_period(period):
    start, end = planner.to_date(period["start"]), planner.to_date(period["end"])
    return nice_date(start) if start == end else f"{nice_date(start)} to {nice_date(end)}"


def picked_date(value):
    """The date pickers can answer with a date and time. We only want the date."""
    if isinstance(value, datetime):
        return value.astimezone().date() if value.tzinfo else value.date()
    return value


class PsstoApp(BrowseScreens, ApplyScreens, RouteScreens, NextScreens, TimeScreens,
               InfoScreens, GuideScreens, GoogleScreens, ForgotScreens,
               ConfirmScreens):
    def __init__(self, page):
        self.page = page
        self.opportunities = planner.load_opportunities(DATA_FILE)
        self.plan = storage.load_plan(PLAN_FILE, self.opportunities)
        self.courses = planner.load_opportunities(COURSE_FILE)
        self.look = Look(self.plan["dark"])
        self.notifier = notify.Notifier(page, self.open_from_notification)
        self.account = account.Account(SESSION_FILE)
        self.changes = 0  # counts the changes, so we only send the newest plan
        self.is_new, self.is_busy = True, False  # the sign up form
        self.form = self.empty_form()
        self.field, self.certificate = "All", "All"  # on the Learn page
        self.country_file = COUNTRY_FILE
        self.start_browsing()
        self.start_time()
        self.start_route()
        self.start_google()
        self.start_forgot()
        self.question = None  # the open one in How to use Pssto
        self.tab = 0
        today = date.today()
        self.year, self.month = today.year, today.month
        self.picked_day = None
        self.typed, self.repeat = "", None  # the "Add a date" form
        self.slide = 0  # where we are in the first slides
        self.screen = ""
        self.redraw = self.show_discover  # draws the current screen again
        self.go_back = self.show_tab      # where the back arrow leads

        page.title = "Pssto"
        page.fonts = FONTS
        page.padding = 0
        if not page.web:
            page.window.width, page.window.height = 420, 860  # phone shape on a computer
        page.navigation_bar = ft.NavigationBar(on_change=self.change_tab, destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.EXPLORE_OUTLINED, label="Discover",
                                        selected_icon=ft.Icons.EXPLORE),
            ft.NavigationBarDestination(icon=ft.Icons.CALENDAR_TODAY, label="Calendar"),
            ft.NavigationBarDestination(icon=ft.Icons.CHECKLIST, label="My plan"),
            ft.NavigationBarDestination(icon=ft.Icons.PERSON_OUTLINE, label="Me",
                                        selected_icon=ft.Icons.PERSON)])
        self.places, self.is_going_back = {}, False
        page.views[0].on_confirm_pop = self.phone_back
        self.body = ft.Column(spacing=0, scroll=ft.ScrollMode.AUTO, expand=True,
                              on_scroll=self.keep_place, scroll_interval=150,
                              horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self.paint()
        page.add(ft.SafeArea(ft.Container(self.body, expand=True), expand=True))
        if self.plan["met"]:
            self.move_missed_sessions(today)
            self.show_tab()
        else:
            self.redraw = self.show_welcome
            self.redraw()
        page.run_task(self.start_reminders)
        page.run_task(self.start_account)

    # ---------- helpers ----------

    def paint(self):
        """Give the page and the bottom bar the light or dark colors."""
        colors = self.look.colors
        self.page.bgcolor = colors["back"]
        self.page.theme_mode = ft.ThemeMode.DARK if self.look.is_dark else ft.ThemeMode.LIGHT
        # The date pickers are made by Flet. They get their colors from here.
        theme = ft.Theme(font_family="text", color_scheme_seed=RED, color_scheme=ft.ColorScheme(
            primary=colors["button"], on_primary=colors["on_button"], surface=colors["back"],
            on_surface=colors["ink"], on_surface_variant=colors["soft"],
            surface_container_high=colors["back"], secondary_container=colors["free"],
            on_secondary_container=colors["ink"]),
            date_picker_theme=ft.DatePickerTheme(
                bgcolor=colors["back"], range_picker_bgcolor=colors["back"],
                range_selection_bgcolor=colors["free"]))
        # The bar with the three phone buttons gets the color of the app too.
        icons = ft.Brightness.LIGHT if self.look.is_dark else ft.Brightness.DARK
        theme.system_overlay_style = ft.SystemOverlayStyle(
            system_navigation_bar_color=colors["back"],
            system_navigation_bar_divider_color=colors["back"],
            enforce_system_navigation_bar_contrast=False,
            system_navigation_bar_icon_brightness=icons, status_bar_icon_brightness=icons)
        self.page.theme = self.page.dark_theme = theme
        self.page.navigation_bar.bgcolor = colors["back"]
        self.page.navigation_bar.indicator_color = colors["tint"]

    def set_dark(self, is_dark):
        self.plan["dark"] = is_dark
        self.look = Look(is_dark)
        self.paint()
        self.save_and_redraw()

    def is_psst(self):
        return self.plan["teller"] == "Psst"

    def mascot(self, pose):
        """The picture of the character the user picked, like "psst_empty.png"."""
        return f"{self.plan['teller'].lower()}_{pose}.png"

    def empty_screen(self, pose, psst_words, presto_words, note):
        """The picked character says why there is nothing to see."""
        look = self.look
        return [
            ft.Container(ft.Image(src=self.mascot(pose), height=210, fit=ft.BoxFit.CONTAIN),
                         padding=ft.Padding.only(top=40), alignment=ft.Alignment.CENTER),
            self.inside(look.title(psst_words if self.is_psst() else presto_words, 24,
                                   text_align=ft.TextAlign.CENTER), top=16),
            self.inside(look.text(note, color="soft", text_align=ft.TextAlign.CENTER),
                        top=4, bottom=20)]

    def our_fault(self, name):
        """We have not added anything of this type yet."""
        return self.empty_screen("sorry", "Oops! That's on us.", "Not ready. Our fault.",
                                 f"{name} will show up here later.")

    def no_match(self):
        """There are things here, but the field or region hides them all."""
        return self.empty_screen("none", "Nothing here for you... yet!",
                                 "Nothing here for you.\nMove on.",
                                 "Try fewer filters or other words.") + [
            self.inside(self.look.main_button("Clear the filters",
                                              lambda event: self.clear_filters()))]

    def show(self, name, controls):
        """Put a screen on the page. A new screen starts at the top, unless we go back to it."""
        self.body.controls = controls
        # The back button of an Android phone closes the app only from the four big pages.
        self.page.views[0].can_pop = self.redraw in self.tab_screens() or not self.plan["met"]
        self.page.update()
        if name != self.screen:
            self.screen = name
            place = self.places.get(name, 0) if self.is_going_back else 0
            self.page.run_task(self.body.scroll_to, offset=place)
        self.is_going_back = False

    def keep_place(self, event):
        """Remember how far down the user is, for the back arrow."""
        self.places[self.screen] = event.pixels

    async def phone_back(self, event):
        """The back button or the back swipe of the phone does the same as our arrow."""
        self.press_back()
        await self.page.views[0].confirm_pop(False)

    def press_back(self):
        self.is_going_back = True
        self.go_back()

    def save_and_redraw(self):
        self.save()
        self.redraw()
        self.page.run_task(self.plan_reminders)

    def save(self):
        """Save on this device first. The account follows in the background."""
        storage.save_plan(PLAN_FILE, self.plan)
        if self.account.is_signed_in():
            self.account.set_unsaved(True)
            self.changes += 1
            self.page.run_task(self.send_plan, 1)

    def say(self, words):
        """A short message at the bottom of the screen."""
        self.page.show_dialog(ft.SnackBar(self.look.text(words, 15, color="back"),
                                          bgcolor=self.look.colors["ink"]))

    def change_tab(self, event):
        self.tab = event.control.selected_index
        self.show_tab()

    def show_tab(self):
        self.redraw = self.tab_screens()[self.tab]
        self.redraw()

    def tab_screens(self):
        return [self.show_discover, self.show_calendar, self.show_my_plan, self.show_me]

    def inside(self, control, top=0, bottom=0):
        """Keep the same space on the left and right of everything."""
        return ft.Container(control, padding=ft.Padding.only(
            left=20, right=20, top=top, bottom=bottom))

    def top_bar(self, title):
        return self.inside(ft.Row([self.look.title(title, 32, expand=True), self.help_button()]),
                           top=10, bottom=4)

    def back_button(self):
        return ft.Container(ft.Row([ft.IconButton(
            ft.Icons.ARROW_BACK, icon_color=self.look.colors["ink"], tooltip="Back",
            on_click=lambda event: self.press_back())]), padding=ft.Padding.only(left=8, top=8))

    def ask_date(self, on_pick):
        """Open a date picker, then call on_pick with the chosen date."""
        def picked(event):
            if event.control.value is not None:
                on_pick(picked_date(event.control.value))

        today = date.today()
        self.page.show_dialog(ft.DatePicker(
            first_date=today, last_date=date(today.year + 3, 12, 31), on_change=picked,
            locale=ENGLISH))

    def ask_days(self, title, on_pick):
        """Pick a first and a last day, like on a flight site."""
        def picked(event):
            start, end = event.control.start_value, event.control.end_value
            if start is not None and end is not None:
                on_pick(picked_date(start), picked_date(end))

        today = date.today()
        self.page.show_dialog(ft.DateRangePicker(
            first_date=today, last_date=date(today.year + 2, 12, 31), on_change=picked,
            help_text=title, save_text="Save", locale=ENGLISH))

    def ask_free_days(self):
        def paint(start, end):
            storage.paint_days(self.plan, start, end)
            self.save_and_redraw()

        self.ask_days("When are you free?", paint)

    def open_page(self, show):
        """Open a page with a back arrow that leads to where we are now."""
        last_screen, last_back = self.redraw, self.go_back

        def go_back():
            self.redraw, self.go_back = last_screen, last_back
            self.redraw()

        self.go_back = go_back
        self.redraw = show
        self.redraw()

    def open_window(self, title, controls, buttons, must_answer=False):
        """A small window on top of the screen. buttons: (label, action, is_strong)."""
        def close_and(action):
            def run(event):
                self.page.pop_dialog()
                if action is not None:
                    action()
            return run

        is_long = len(controls) > 7  # a long list scrolls inside the window
        self.page.show_dialog(ft.AlertDialog(
            modal=must_answer, title=self.look.title(title, 22), bgcolor=self.look.colors["card"],
            content=ft.Column(controls, tight=True, spacing=8, width=300,
                              height=460 if is_long else None,
                              scroll=ft.ScrollMode.AUTO if is_long else None),
            actions=[self.look.small_button(label, close_and(action), is_strong=is_strong)
                     for label, action, is_strong in buttons],
            actions_overflow_button_spacing=8))

    def pick_one(self, title, values, picked, to_words, on_pick):
        """A list to choose one thing from."""
        def pick(value):
            self.page.pop_dialog()
            on_pick(value)

        rows = []
        for value in values:
            is_picked = value == picked
            rows.append(ft.Container(
                ft.Row([self.look.text(to_words(value), 17, "bold" if is_picked else "text",
                                       expand=True),
                        ft.Icon(ft.Icons.CHECK, color=RED, visible=is_picked)]),
                height=48, on_click=lambda event, value=value: pick(value)))
        self.open_window(title, rows, [("Close", None, False)])

    def ask_choice(self, title, key, values, to_words):
        """Pick one value from a list and keep it in the plan under this key."""
        def keep(value):
            self.plan[key] = value
            self.save_and_redraw()

        self.pick_one(title, values, self.plan[key], to_words, keep)

    # ---------- First time ----------

    def show_welcome(self):
        """Five slides. The words are in guide.py."""
        look = self.look
        self.page.navigation_bar.visible = False
        is_last = self.slide == LAST_SLIDE
        label = f"Go with {self.plan['teller']}" if is_last else "Next"
        controls = self.slide_controls(self.slide)
        dots = [ft.Container(width=24 if number == self.slide else 8, height=8, border_radius=4,
                             bgcolor=RED if number == self.slide else look.colors["line"])
                for number in range(LAST_SLIDE + 1)]
        self.show(f"welcome {self.slide}", [self.welcome_top(is_last)] + controls + [
            ft.Container(ft.Row(dots, alignment=ft.MainAxisAlignment.CENTER, spacing=6),
                         padding=ft.Padding.only(top=24)),
            self.inside(look.main_button(label, lambda event: self.next_slide()),
                        top=20, bottom=24)])

    def welcome_top(self, is_last):
        """The back arrow and Skip. Skip jumps to picking a character."""
        look = self.look
        return ft.Container(ft.Row([
            ft.IconButton(ft.Icons.ARROW_BACK, icon_color=look.colors["ink"], tooltip="Back",
                          visible=self.slide > 0,
                          on_click=lambda event: self.go_to_slide(self.slide - 1)),
            ft.Container(expand=True),
            ft.Container(look.small_button("Skip", lambda event: self.go_to_slide(LAST_SLIDE)),
                         visible=not is_last)]),
            height=60, padding=ft.Padding.only(left=8, right=20, top=8))

    def go_to_slide(self, number):
        self.slide = number
        self.redraw()

    def next_slide(self):
        if self.slide == LAST_SLIDE:
            self.finish_welcome()
        else:
            self.go_to_slide(self.slide + 1)

    def finish_welcome(self):
        self.plan["met"] = True
        self.page.navigation_bar.visible = True
        self.go_to_tab(0)
        self.save_and_redraw()

    # ---------- News on Discover ----------

    def news_cards(self, today):
        """Ask "Any news?" for everything the user is still waiting for."""
        look = self.look
        picture = "psst_blanket.png" if self.is_psst() else "presto.png"
        cards = []
        for item in storage.news_about_watched(self.plan, self.opportunities, today):
            words = "Pssst, it's open!" if self.is_psst() else "It's open. Go."
            cards.append(self.inside(ft.Container(ft.Column([
                ft.Row([ft.Image(src=picture, width=56, height=64, fit=ft.BoxFit.CONTAIN),
                        ft.Column([look.title(words, 20), look.text(item["title"], 15)],
                                  spacing=0, expand=True)], spacing=14),
                ft.Row([look.small_button("Show me", lambda event, item=item: self.see_opened(item),
                                          is_strong=True),
                        look.small_button("OK", lambda event, item=item: self.got_news(item))],
                       spacing=8)], spacing=12),
                bgcolor=look.colors["study"], border_radius=24, padding=16), bottom=12))
        cards += self.question_cards(today)
        for one in planner.waiting_to_ask(self.plan, today):
            cards.append(self.inside(ft.Container(ft.Column([
                ft.Row([ft.Image(src=picture, width=56, height=64, fit=ft.BoxFit.CONTAIN),
                        ft.Column([look.title("Any news?", 20), look.text(one["title"], 15)],
                                  spacing=0, expand=True)], spacing=14),
                ft.Row([
                    look.small_button("I got a date", lambda event, one=one: self.got_date(one),
                                      is_strong=True),
                    look.small_button("Not yet", lambda event, one=one: self.not_yet(one)),
                    look.small_button("Stop", lambda event, one=one: self.stop_asking(one)),
                ], spacing=8, wrap=True)], spacing=12),
                bgcolor=look.colors["tint"], border_radius=24, padding=16), bottom=12))
        return cards

    def got_news(self, item):
        storage.stop_watching(self.plan, item)
        self.save_and_redraw()

    def see_opened(self, item):
        storage.stop_watching(self.plan, item)
        self.save()
        self.open_details(item)

    def got_date(self, one):
        def picked(day):
            storage.add_event(self.plan, one["title"], day)
            self.stop_asking(one)

        self.ask_date(picked)

    def not_yet(self, one):
        one["not_yet"] = one.get("not_yet", 0) + 1
        one["ask_on"] = (date.today() + timedelta(
            days=applications.snooze_days(one["not_yet"]))).isoformat()
        self.save_and_redraw()

    def stop_asking(self, one):
        self.plan["waiting"].remove(one)
        self.save_and_redraw()

    # ---------- Free days ----------

    def free_card(self):
        """Asks when the user is free and shows the way to the whole year."""
        look = self.look
        return ft.Container(ft.Column([
            look.title("When are you free?", 20),
            look.text("Color your year: free, can make free or busy. Then share it with a boss or "
                      "a host.", 14, color="soft"),
            self.free_list(),
            ft.Row([look.small_button("Open my year", lambda event: self.open_free_time(),
                                      ft.Icons.CALENDAR_VIEW_MONTH, True),
                    look.small_button("Add free days", lambda event: self.ask_free_days())],
                   spacing=8, wrap=True),
        ], spacing=8), bgcolor=look.colors["soft_cream"], border_radius=24, padding=18)

    def free_list(self):
        """The next few periods, in their own color."""
        look = self.look
        today = date.today().isoformat()
        chips = []
        for period in [one for one in self.plan["free"] if one["end"] >= today][:4]:
            chips.append(ft.Container(
                look.text(f"{nice_period(period)}: {freetime.KINDS[period['kind']].lower()}", 14,
                          "bold", LIGHT["ink"]),
                bgcolor=DAY_COLORS[period["kind"]], border_radius=18, height=36,
                alignment=ft.Alignment.CENTER_LEFT,
                padding=ft.Padding.symmetric(horizontal=13)))
        return ft.Row(chips, wrap=True, spacing=8, run_spacing=8, visible=len(chips) > 0)

    # ---------- One opportunity ----------

    def open_details(self, item):
        self.open_page(lambda: self.show_details(item))

    def show_details(self, item):
        today = date.today()
        look = self.look
        is_saved = item["id"] in self.plan["saved"]
        saved = self.plan["saved"].get(item["id"])
        if saved is None:
            saved = storage.new_saved(planner.make_steps(item))
        steps = saved["steps"]
        deadline = planner.get_deadline(item, saved)
        later = planner.is_later(item, today) and saved["deadline"] is None
        left = planner.later_text(item, today) if later else planner.days_left_text(deadline,
                                                                                    today)
        notes = self.notes_for_me(item)
        labels = [item["kind"]] + item.get("topics", [])[:3] + item.get("flags", [])

        top = ft.Row([
            look.leaf(planner.opening_day(item, today) if later else deadline, 84),
            ft.Column([
                look.title(left, 22 if later else 24),
                look.text(planner.where_text(item), 15, color="soft")],
                spacing=0, expand=True)], spacing=16)
        controls = [
            self.back_button(),
            self.inside(look.text(item.get("who", ", ".join(item["fields"][:2])), 15,
                                  color="soft"), top=4),
            self.inside(look.title(item["title"], 30), bottom=16),
            self.inside(top, bottom=14),
            *self.tip("opening"),
            self.inside(ft.Column(self.time_notes(item, saved, deadline, later, today),
                                  spacing=4)),
            self.inside(look.text(item.get("about", "Read more on the official page.")),
                        bottom=14),
            self.inside(ft.Row([ft.Container(look.text(label, 13, "bold"), border_radius=14,
                                             bgcolor=look.colors["tint"],
                                             padding=ft.Padding.symmetric(horizontal=11,
                                                                          vertical=6))
                                for label in dict.fromkeys(labels)], wrap=True, spacing=6,
                               run_spacing=6), bottom=14),
            self.inside(ft.Column([look.note(note, 15) for note in notes], spacing=6),
                        bottom=14 if notes else 0),
            self.inside(ft.Container(ft.Column([
                look.text("Who can apply", 14, "bold", "soft"),
                look.text(planner.who_text(item), 17, "bold"),
                look.text(item.get("who_can", ""), 15, visible="who_can" in item)], spacing=2),
                bgcolor=look.colors["soft_cream"], border_radius=20, padding=18), bottom=10),
            self.inside(self.fit_card(item), bottom=18)]

        if is_saved:
            controls.append(self.inside(self.status_card(item, saved), bottom=14))
            controls += self.after_sent(item, saved, today)
        if later:
            is_watched = item["id"] in self.plan["watch"]
            controls.append(self.inside(look.main_button(
                "Stop telling me" if is_watched else "Tell me when it opens",
                lambda event: self.toggle_watch(item), not is_watched), bottom=10))
        if not is_saved:
            controls.append(self.inside(look.main_button(
                "Save to my plan", lambda event: self.toggle_saved(item), not later)))
        elif item["deadline"] is None or saved["deadline"] is not None:
            controls.append(self.inside(look.main_button(
                "Change my date" if deadline else "Set my date",
                lambda event: self.ask_date(lambda day: self.set_deadline(saved, day)))))
        if "link" in item:
            controls.append(self.inside(look.main_button(
                "Open the official page", is_strong=False, url=item["link"]), top=10))

        done = len([step for step in steps if step["done"]])
        controls.append(self.inside(ft.Row([
            look.title("Your steps" if applications.is_active(saved) else "Before you sent it",
                       22, expand=True),
            look.text(f"{done} of {len(steps)}", 15, "bold", "soft")]), top=28))
        words = "Suggested dates, not official."
        if not applications.is_active(saved):
            words = "Your old checklist. What comes next is on your route."
            if saved["status"] != "sent":
                words = "Your old checklist."
        elif is_saved:
            words += " Tap the pencil to change one."
        controls.append(self.inside(look.text(words, 14, color="soft"), top=2, bottom=8))
        if is_saved:
            controls.append(self.inside(look.bar(planner.progress(steps)), bottom=10))
        if applications.is_active(saved):
            rows = planner.timeline(steps, deadline, today)
        else:  # it is sent, so the old suggested dates do not matter any more
            rows = [{**row, "late": False, "date": row["date"] if row["done"] else None}
                    for row in planner.timeline(steps, None, today)]
        for place, row in enumerate(rows):
            step = None if row["is_deadline"] else steps[row["number"]]
            controls.append(self.inside(self.step_row(
                item, saved, step, row, is_saved, place == 0, place == len(rows) - 1)))
        if is_saved and applications.is_active(saved):
            box = look.input_box("Add your own step", lambda event: self.add_step(saved, box))
            controls.append(self.inside(ft.Row([box, look.round_button(
                ft.Icons.ADD, "Add", lambda event: self.add_step(saved, box))]), top=10))

        checked = planner.to_date(item["checked"])
        controls.append(self.inside(ft.Container(ft.Column([
            look.text(f"Last checked on {nice_date(checked)} {checked.year}", 16, "bold"),
            look.text("Dates and rules can change. Always check the official page before you "
                      "apply. Never pay someone to get you in.", 14, color="soft"),
        ], spacing=2), bgcolor=look.colors["tint"], border_radius=20, padding=18), top=24))
        controls.append(self.inside(ft.Row([look.small_button(
            "Report this opening", lambda event: self.ask_report(item),
            ft.Icons.FLAG_OUTLINED)]), top=12))
        if is_saved:
            controls.append(self.inside(look.main_button(
                "Bring back the original steps",
                lambda event: self.ask_original(item, saved), False), top=16))
            controls.append(self.inside(look.main_button(
                "Remove from my plan", lambda event: self.toggle_saved(item), False), top=10))
        controls.append(ft.Container(height=24))
        self.show(item["id"], controls)

    def time_notes(self, item, saved, deadline, later, today):
        """Small lines under the date: the user's free days, and the hour we do not know."""
        look = self.look
        if later or deadline is None or deadline < today:
            return []
        lines = []
        if saved["deadline"] is None:
            lines.append((ft.Icons.SCHEDULE, "We only know the day. Check the hour and the time "
                                             "zone on their page, or send it a day early."))
        free = planner.free_days_text(deadline, self.plan["free"], today)
        if free is not None:
            lines.append((ft.Icons.EVENT_AVAILABLE, free))
        rows = [ft.Row([ft.Icon(icon, size=18, color=look.colors["soft"]),
                        look.text(words, 14, color="soft", expand=True)], spacing=8,
                       vertical_alignment=ft.CrossAxisAlignment.START) for icon, words in lines]
        return rows + [ft.Container(height=8)]

    def step_row(self, item, saved, step, row_data, is_saved, is_first, is_last):
        """One stop on the line that leads to the deadline."""
        look = self.look
        line = look.colors["line"]
        if row_data["is_deadline"]:
            mark = ft.Container(ft.Icon(ft.Icons.FLAG, size=16, color="#FFFFFF"), width=28,
                                height=28, border_radius=14, bgcolor=RED,
                                alignment=ft.Alignment.CENTER)
        else:
            mark = ft.Container(
                ft.Icon(ft.Icons.CHECK, size=18, color=look.colors["back"],
                        visible=row_data["done"]),
                width=28, height=28, border_radius=14, alignment=ft.Alignment.CENTER,
                bgcolor=look.colors["ink"] if row_data["done"] else look.colors["back"],
                border=ft.Border.all(2, look.colors["ink"] if is_saved else look.colors["soft"]))
        track = ft.Column([
            ft.Container(width=2, height=12, bgcolor="transparent" if is_first else line),
            mark,
            ft.Container(width=2, height=12, bgcolor="transparent" if is_last else line),
        ], spacing=0, horizontal_alignment=ft.CrossAxisAlignment.CENTER)

        if row_data["date"] is None:
            when = ""
        elif row_data["late"]:
            when = "Today"
        else:
            when = nice_date(row_data["date"])
        is_red = row_data["is_deadline"] or row_data["late"]
        parts = [
            track,
            look.text(row_data["text"], 16, "bold" if row_data["is_deadline"] else "text",
                      "soft" if row_data["done"] else "ink", expand=True),
            look.text(when, 14, "bold", "alert" if is_red else "soft")]
        can_change = is_saved and step is not None
        if can_change:
            parts.append(ft.IconButton(ft.Icons.EDIT_OUTLINED, icon_size=18, tooltip="Edit",
                                       icon_color=look.colors["soft"],
                                       on_click=lambda event: self.edit_step(saved, step)))
        return ft.Container(ft.Row(parts, spacing=10),
                            on_click=(lambda event: self.tick_step(item, saved, step))
                            if can_change else None)

    def edit_step(self, saved, step):
        """Change the words or the date of a step, or delete it."""
        box = self.look.input_box("Step")
        box.value = step["text"]
        box.expand = False

        def save_name():
            storage.rename_step(step, box.value)
            self.save_and_redraw()

        def change_date():
            save_name()
            self.ask_date(set_date)

        def set_date(day):
            step["date"] = day.isoformat()
            self.save_and_redraw()

        def delete():
            saved["steps"].remove(step)
            self.save_and_redraw()

        self.open_window("Edit this step", [box], [
            ("Delete", delete, False), ("New date", change_date, False), ("Save", save_name, True)])

    def ask_original(self, item, saved):
        def bring_back():
            moved = [stage["step"]["text"] for stage in saved["stages"] if "step" in stage]
            saved["steps"] = [step for step in planner.original_steps(item, saved["steps"])
                              if step["text"] not in moved]
            self.save_and_redraw()

        self.open_window("Start this list again?", [self.look.text(
            "Our steps and dates come back. Your own steps and ticks stay.", color="soft")],
            [("Cancel", None, False), ("Bring them back", bring_back, True)])

    def toggle_saved(self, item):
        def remove():
            storage.remove_opportunity(self.plan, item)
            self.save_and_redraw()

        saved = self.plan["saved"].get(item["id"])
        if saved is None:
            storage.save_opportunity(self.plan, item, date.today())
            self.save_and_redraw()
            self.ask_account()
        elif storage.is_untouched(saved, item):
            remove()
        else:  # there is work in it, so ask first
            self.open_window("Remove it?", [self.look.text(
                "Your ticks and changes for this one will be gone.", color="soft")],
                [("Keep it", None, False), ("Remove", remove, True)])

    def add_step(self, saved, box):
        if storage.add_step(saved, box.value):
            self.save_and_redraw()

    def set_deadline(self, saved, day):
        saved["deadline"], saved["ask_on"] = day.isoformat(), None
        self.save_and_redraw()

    # ---------- Calendar ----------

    def show_calendar(self):
        today = date.today()
        look = self.look
        entries = planner.calendar_entries(self.opportunities, self.courses, self.plan, today)
        this_month = planner.month_entries(entries, self.plan, self.year, self.month)

        month = [ft.Row([
            look.title(f"{calendar.month_name[self.month]} {self.year}", 20, expand=True),
            ft.IconButton(ft.Icons.CHEVRON_LEFT, icon_color=look.colors["ink"],
                          tooltip="Last month", on_click=lambda event: self.move_month(-1)),
            ft.IconButton(ft.Icons.CHEVRON_RIGHT, icon_color=look.colors["ink"],
                          tooltip="Next month", on_click=lambda event: self.move_month(1))])]
        month.append(ft.Row([ft.Container(look.text(name, 13, "bold", "soft"), expand=True,
                                          alignment=ft.Alignment.CENTER) for name in "MTWTFSS"],
                            spacing=0))
        for week in calendar.monthcalendar(self.year, self.month):
            month.append(ft.Row([self.day_box(number, this_month, today) for number in week],
                                spacing=0))

        if self.picked_day is None:
            title = "Coming up"
            shown = [entry for entry in entries
                     if entry["date"] >= today and not entry["done"]][:8]
        else:
            title = nice_date(self.picked_day)
            shown = [entry for entry in this_month if entry["date"] == self.picked_day]
        controls = [self.top_bar("Calendar"), *self.tip("calendar"), self.inside(self.month_card(month)),
                    self.inside(self.color_guide(), top=12)] + self.busy_note(today)
        period = courses.good_free_time(self.plan, today)
        if period is not None:
            controls += self.learn_tip(f"You are free {nice_period(period)}", today)
        controls.append(self.inside(look.title(title), top=22, bottom=6))
        controls += [self.inside(self.entry_row(entry)) for entry in shown]
        if len(shown) == 0:
            controls.append(self.inside(look.text(
                "Nothing here yet. Save an opening or add your own date.", color="soft"), top=4))

        box = look.input_box("Exam, interview, birthday...")
        box.value = self.typed
        box.on_change = lambda event: self.keep_typed(box)
        controls += [
            self.inside(look.title("Add a date"), top=26, bottom=10),
            self.inside(ft.Row([box])),
            self.inside(look.text("Repeat", 15, "bold"), top=14, bottom=8),
            self.inside(self.repeat_buttons()),
            self.inside(ft.Row([
                look.small_button("Pick a date", lambda event: self.add_event(),
                                  ft.Icons.EVENT, True),
                look.small_button("No date yet", lambda event: self.add_waiting())],
                spacing=8), top=16),
            self.inside(look.text("Waiting for an answer? Tap No date yet and we ask you again "
                                  "in 3 days.", 14, color="soft"), top=16),
            self.inside(self.free_card(), top=26),
            self.inside(self.papers_card(today), top=14, bottom=24)]
        self.show("calendar", controls)

    def papers_card(self, today):
        """The way to Life admin, with the next date on it."""
        look = self.look
        words = "Passport, residence permit, tax, language scores. We remind you early."
        coming = [one for one in self.plan["papers"] if one["date"] >= today.isoformat()]
        if len(coming) > 0:
            words = f"Next: {coming[0]['title']}. {papers.left_text(coming[0], today)}."
        return ft.Container(ft.Row([
            ft.Column([look.title("Life admin", 20), look.text(words, 14, color="soft")],
                      spacing=2, expand=True),
            ft.Icon(ft.Icons.CHEVRON_RIGHT, color=look.colors["ink"])], spacing=12),
            bgcolor=look.colors["tint"], border_radius=24, padding=18,
            on_click=lambda event: self.open_papers())

    def month_card(self, month):
        """The month on a white card, with the picked character behind it."""
        colors = self.look.colors
        card = ft.Container(ft.Column(month, spacing=4), bgcolor=colors["card"], border_radius=24,
                            padding=ft.Padding.only(left=12, right=12, top=12, bottom=6),
                            margin=ft.Margin.only(left=10, right=10, top=106, bottom=10))
        # In the picture the edge of the calendar is at 300 of 340.
        picture = ft.Image(src=self.mascot("calendar"), width=198, height=120.2)
        return ft.Container(ft.Stack([
            card, ft.Container(picture, left=0, right=0, top=0, alignment=ft.Alignment.CENTER)]),
            bgcolor=colors["cream"], border_radius=30)

    def color_guide(self):
        """Says what the colors on the calendar mean."""
        colors = self.look.colors
        names = [("Deadline", RED), ("Step", DOTS["step"]),
                 ("After Sent", DOTS["stage"]), ("Course", colors["study"]),
                 ("Your date", colors["soft_plum"]), ("Life admin", DOTS["paper"]),
                 ("Free", DAY_COLORS["free"])]
        return ft.Row([ft.Row([
            ft.Container(width=12, height=12, border_radius=6, bgcolor=color),
            self.look.text(name, 13, color="soft")], spacing=5, tight=True)
            for name, color in names], wrap=True, spacing=14, run_spacing=6)

    def day_box(self, number, entries, today):
        if number == 0:
            return ft.Container(expand=True, height=52)
        day = date(self.year, self.month, number)
        look = self.look
        kinds = []
        for entry in entries:
            if entry["date"] == day and entry["kind"] not in kinds:
                kinds.append(entry["kind"])
        color, back = "ink", None
        kind = freetime.kind_on(day, self.plan["free"])
        if kind in ("free", "maybe"):  # a busy day needs no color here
            color, back = LIGHT["ink"], DAY_COLORS[kind]
        # Big things fill the whole circle. Steps stay a small dot.
        if "event" in kinds:
            color = "ink"
            back = look.colors["soft_plum"]
        if "course" in kinds:
            color = "ink"
            back = look.colors["study"]
        if day == today:
            color, back = LIGHT["ink"], look.colors["yellow"]
        if "deadline" in kinds:
            color, back = "#FFFFFF", RED
        if day == self.picked_day:
            color, back = "back", look.colors["ink"]
        dots = ft.Row([ft.Container(width=6, height=6, border_radius=3, bgcolor=DOTS[kind])
                       for kind in kinds], alignment=ft.MainAxisAlignment.CENTER, spacing=2)
        return ft.Container(
            ft.Column([
                ft.Container(look.text(str(number), 16, "bold" if back else "text", color),
                             width=36, height=36, border_radius=18, bgcolor=back,
                             alignment=ft.Alignment.CENTER),
                ft.Container(dots, height=6)], spacing=3,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            expand=True, height=52, on_click=lambda event: self.pick_day(day))

    def entry_row(self, entry):
        look = self.look
        note = KIND_NAMES[entry["kind"]]
        if entry["event"] is not None and entry["event"]["repeat"] is not None:
            note = f"Every {entry['event']['repeat']}"
        row = [ft.Container(width=4, height=40, border_radius=2, bgcolor=DOTS[entry["kind"]]),
               ft.Column([look.text(entry["text"], 16, "bold"),
                          look.text(note, 13, color="soft")],
                         spacing=0, expand=True),
               look.text(nice_date(entry["date"]), 14, "bold", "soft")]
        if entry["event"] is not None:
            row.append(ft.IconButton(ft.Icons.CLOSE, icon_size=18, tooltip="Remove",
                                     icon_color=look.colors["soft"],
                                     on_click=lambda event: self.remove_event(entry)))
        return ft.Container(ft.Row(row, spacing=12), padding=ft.Padding.symmetric(vertical=7))

    def pick_day(self, day):
        self.picked_day = None if day == self.picked_day else day
        self.show_calendar()

    def move_month(self, step):
        self.month += step
        if self.month == 0:
            self.year, self.month = self.year - 1, 12
        if self.month == 13:
            self.year, self.month = self.year + 1, 1
        self.picked_day = None
        self.show_calendar()

    def switch(self, value, on_change):
        colors = self.look.colors
        return ft.Switch(value=value, on_change=lambda event: on_change(event.control.value),
                         active_track_color=RED, active_color="#FFFFFF",
                         inactive_track_color=colors["tint"], inactive_thumb_color=colors["soft"])

    def keep_typed(self, box):
        """Remember the words, so they stay when the screen is drawn again."""
        self.typed = box.value

    def repeat_buttons(self):
        return ft.Row([self.look.small_button(
            REPEAT_NAMES[repeat], lambda event, repeat=repeat: self.pick_repeat(repeat),
            is_strong=repeat == self.repeat) for repeat in planner.REPEATS],
            spacing=6, run_spacing=8, wrap=True)

    def pick_repeat(self, repeat):
        self.repeat = repeat
        self.redraw()

    def add_event(self):
        if self.typed.strip() == "":
            return

        def picked(day):
            storage.add_event(self.plan, self.typed, day, self.repeat)
            self.typed, self.repeat = "", None
            self.year, self.month = day.year, day.month
            self.picked_day = day
            self.save_and_redraw()

        self.ask_date(picked)

    def add_waiting(self):
        title = self.typed.strip()
        if storage.add_waiting(self.plan, title, date.today()):
            self.typed = ""
            self.save_and_redraw()
            self.say(f"OK. We ask about {title} in 3 days.")

    def remove_event(self, entry):
        def remove():
            self.plan["events"].remove(entry["event"])
            self.save_and_redraw()

        if entry["event"]["repeat"] is None:
            remove()
        else:
            self.open_window("Remove it?", [self.look.text(
                "This one repeats. Every time leaves your calendar.", color="soft")],
                [("Keep it", None, False), ("Remove", remove, True)])

    # ---------- My plan ----------

    def show_my_plan(self):
        today = date.today()
        look = self.look
        saved_items = [item for item in self.opportunities if item["id"] in self.plan["saved"]]
        saved_items.sort(key=lambda item: planner.get_deadline(
            item, self.plan["saved"][item["id"]]) or date.max)
        controls = [self.top_bar("My plan")]
        if len(saved_items) == 0 and len(self.plan["courses"]) == 0:
            controls += self.empty_screen("empty", "Nothing saved. Rude.", "Nothing. Really?",
                                          "Save an opening and the steps show up here.")
            controls.append(self.inside(look.main_button("Find something",
                                                         lambda event: self.go_discover())))
            controls += self.learn_tip("Nothing to do?", today)
            self.show("plan", controls + [ft.Container(height=24)])
            return

        controls += self.tip("plan")
        rows, sent_rows, old_rows = [], [], []
        first = None  # the most urgent step of all
        for item in saved_items:
            saved = self.plan["saved"][item["id"]]
            if not applications.is_active(saved):
                row = self.inside(self.sent_row(item, saved))
                (sent_rows if saved["status"] == "sent" else old_rows).append(row)
                continue
            deadline = planner.get_deadline(item, saved)
            rows_in_order = planner.timeline(saved["steps"], deadline, today)
            step = planner.next_step(rows_in_order)
            is_over = deadline is not None and deadline < today
            if step is not None and not is_over and (first is None or (step["date"] or date.max)
                                     < (first["date"] or date.max)):
                first = step
                open_first = partial(self.open_details, item)
            rows.append(self.inside(self.plan_row(item, saved["steps"], deadline, today)))

        course_rows = []
        for course in self.courses:
            course_plan = self.plan["courses"].get(course["id"])
            if course_plan is None:
                continue
            course_rows.append(self.inside(self.course_plan_row(course, course_plan)))
            session = courses.next_session(course_plan)
            if session is not None:
                day = planner.to_date(session["date"])
                if first is None or day < (first["date"] or date.max):
                    first = {"text": f"Study: {course['title']}", "date": day}
                    open_first = partial(self.open_course, course)

        done, total = planner.count_done(self.plan)
        texts = [look.title(voices.about_plan(self.plan), 21, LIGHT["ink"]),
                 look.text(f"{done} of {total} steps done", 14, color=PLUM)]
        # Psst runs a race from 10 to 1. Presto gives a score from 0 to 10.
        if self.is_psst():
            picture = f"psst_place_{planner.place(self.plan)}.png"
        else:
            picture = f"presto_score_{planner.score(self.plan)}.png"
        card = look.score_card(picture, 188, look.colors["cream"], texts)
        controls.append(self.inside(card))
        controls += self.busy_note(today)
        if first is not None:
            controls.append(self.inside(self.first_step_card(first, open_first, today), top=12))
        else:
            controls += self.learn_tip("Nothing left to do?", today)
        if self.plan["notify"] is None:
            controls.append(self.inside(self.notify_card(), top=16))
        if len(rows) > 0:
            controls.append(self.inside(look.title("Saved"), top=26, bottom=2))
        controls += rows
        if len(sent_rows) > 0:
            controls.append(self.inside(look.title("Sent"), top=26, bottom=2))
        if len(old_rows) > 0:
            sent_rows += [self.inside(look.title("Finished"), top=26, bottom=2)] + old_rows
        controls += sent_rows
        if len(course_rows) > 0:
            controls.append(self.inside(look.title("Courses"), top=26, bottom=2))
        self.show("plan", controls + course_rows + [ft.Container(height=24)])

    def busy_note(self, today):
        """A warning when a lot closes in the same week."""
        count = planner.deadlines_in_week(self.opportunities, self.plan, today)
        if count < planner.BUSY_WEEK:
            return []
        words = (f"{count} deadlines this week. Start with the first one." if self.is_psst()
                 else f"{count} deadlines this week. You did this. Start.")
        return [self.inside(self.look.note({"level": "careful", "text": words}, 15), top=12)]

    def set_weekly(self, value):
        self.plan["weekly"] = value
        self.save_and_redraw()

    def first_step_card(self, step, open_it, today):
        """The one thing to do first. A tap opens where it belongs."""
        look = self.look
        when = "Do this first"
        if step["date"] == today:
            when = "Do this today"
        elif step["date"] is not None:
            when = f"Next up, {nice_date(step['date'])}"
        return ft.Container(ft.Row([
            ft.Column([look.text(when, 14, color="soft"), look.text(step["text"], 17, "bold")],
                      spacing=2, expand=True),
            ft.Icon(ft.Icons.CHEVRON_RIGHT, color=look.colors["soft"])], spacing=12),
            bgcolor=look.colors["card" if look.is_dark else "tint"], border_radius=24, padding=18,
            on_click=lambda event: open_it())

    def sent_row(self, item, saved):
        """A sent or finished one: only what happened to it."""
        look = self.look
        icon = {"sent": ft.Icons.SEND_OUTLINED, "got": ft.Icons.CELEBRATION_OUTLINED}.get(
            saved["status"], ft.Icons.DONE)
        return look.row_card(ft.Row([
            ft.Container(ft.Icon(icon, size=24, color=look.colors["ink"]), width=48, height=48,
                         border_radius=24, alignment=ft.Alignment.CENTER, bgcolor=look.colors[
                             "study" if saved["status"] in ("sent", "got") else "tint"]),
            ft.Column([look.text(item["title"], 17, "bold"),
                       *self.sent_lines(saved)], spacing=2, expand=True),
            ft.Icon(ft.Icons.CHEVRON_RIGHT, color=look.colors["soft"])], spacing=14),
            lambda event: self.open_route(item, saved))

    def plan_row(self, item, steps, deadline, today):
        look = self.look
        done = len([one for one in steps if one["done"]])
        left = planner.days_left_text(deadline, today) if deadline else "Set your date"
        return look.row_card(ft.Row([
            look.leaf(deadline),
            ft.Column([
                look.text(item["title"], 17, "bold"),
                look.text(f"{left}, {done} of {len(steps)} steps done", 14, color="soft"),
                ft.Container(look.bar(planner.progress(steps)), padding=ft.Padding.only(top=6)),
            ], spacing=2, expand=True)],
            spacing=14, vertical_alignment=ft.CrossAxisAlignment.START),
            lambda event: self.open_details(item))

    def go_discover(self):
        self.go_to_tab(0)

    def go_to_tab(self, number):
        self.tab = number
        self.page.navigation_bar.selected_index = number
        self.show_tab()

    # ---------- Learn ----------

    def open_learn(self):
        self.go_back = self.show_tab
        self.redraw = self.show_learn
        self.redraw()

    def show_learn(self):
        look = self.look
        found = courses.find_courses(self.courses, self.field, self.certificate)
        controls = [self.back_button(), self.inside(look.title("Learn", 32), top=2),
                    self.inside(look.text("Free courses. No deadline. No excuse.", color="soft"),
                                top=2),
                    self.course_fields(),
                    self.inside(ft.Row([look.pick(
                        name, key == self.certificate,
                        lambda event, key=key: self.pick_certificate(key))
                        for key, name in courses.CERTIFICATES.items()],
                        wrap=True, spacing=8, run_spacing=8), top=8, bottom=4)]
        controls += [self.inside(self.course_row(course)) for course in found]
        if len(found) == 0:
            controls.append(self.inside(look.text(
                "No course like this yet. Try another button.", color="soft"), top=20))
        self.show("learn", controls + [ft.Container(height=24)])

    def pick_certificate(self, key):
        self.certificate = key
        self.redraw()

    def course_row(self, course):
        look = self.look
        is_planned = course["id"] in self.plan["courses"]
        return look.row_card(ft.Row([
            ft.Column([
                look.text(course["title"], 17, "bold"),
                look.text(course["who"], 14, color="soft"),
                look.text(f"{course['reward']}. {course['time']}.", 14, color="soft")],
                spacing=2, expand=True),
            ft.Icon(ft.Icons.EVENT_AVAILABLE if is_planned else ft.Icons.CHEVRON_RIGHT,
                    color=RED if is_planned else look.colors["soft"],
                    tooltip="In my plan" if is_planned else None)], spacing=14),
            lambda event: self.open_course(course))

    def learn_tip(self, words, today):
        """A tip that only shows when the user has time. "Not now" hides it for a while."""
        look = self.look
        course = courses.suggest(self.courses, self.plan)
        if course is None or courses.is_quiet(self.plan, today):
            return []
        return [self.inside(ft.Container(ft.Column([
            look.text(words, 14, "bold", "soft"),
            look.title(f"Try {course['title']}", 19),
            look.text(f"{course['who']}. {course['reward']}.", 14, color="soft"),
            ft.Row([look.small_button("Show me", lambda event: self.open_course(course),
                                      is_strong=True),
                    look.small_button("Not now", lambda event: self.hide_tips())], spacing=8),
        ], spacing=6), bgcolor=look.colors["card" if look.is_dark else "tint"],
            border_radius=24, padding=18), top=20)]

    def hide_tips(self):
        courses.be_quiet(self.plan, date.today())
        self.save_and_redraw()

    def open_course(self, course):
        last_screen, last_back = self.redraw, self.go_back

        def go_back():
            self.redraw, self.go_back = last_screen, last_back
            self.redraw()

        self.go_back = go_back
        old = self.plan["courses"].get(course["id"], {"weekdays": [], "hours_a_week": 2})
        self.study_days, self.study_hours = list(old["weekdays"]), old["hours_a_week"]
        self.is_choosing = course["id"] not in self.plan["courses"]
        self.redraw = lambda: self.show_course(course)
        self.redraw()

    def show_course(self, course):
        look = self.look
        controls = [
            self.back_button(),
            self.inside(look.text(course["who"], 15, color="soft"), top=4),
            self.inside(look.title(course["title"], 30), bottom=10),
            self.inside(look.text(course["reward"], 16, "bold")),
            self.inside(look.text(course["time"], 15, color="soft"), bottom=14),
            self.inside(look.text(course["about"]), bottom=20)]
        if planner.is_old_check(course, date.today()):
            controls.append(self.inside(look.note({"level": "careful", "text": (
                "We haven't checked this one for a while")}, 15), bottom=14))
        if self.is_choosing:
            controls += self.course_form(course)
        else:
            controls += self.course_progress(course)

        checked = nice_date(planner.to_date(course["checked"]))
        controls.append(self.inside(ft.Container(ft.Column([
            look.text("Courses change", 16, "bold"),
            look.text(f"Check what is free before you sign up. We last looked on {checked}.", 14,
                      color="soft"),
            ft.Container(ft.Row([look.text("Open the course", 15, "bold"),
                                 ft.Icon(ft.Icons.ARROW_OUTWARD, size=18,
                                         color=look.colors["ink"])],
                                spacing=4), url=course["link"], padding=ft.Padding.only(top=6)),
        ], spacing=2), bgcolor=look.colors["tint"], border_radius=20, padding=18), top=24,
            bottom=24))
        self.show(course["id"], controls)

    def course_form(self, course):
        """Which days, how many hours, and when that means you finish."""
        look = self.look
        days = [look.choice(name[:2], number in self.study_days,
                            lambda event, number=number: self.pick_study_day(number), name)
                for number, name in enumerate(WEEKDAYS)]
        hours = [look.choice(str(number), number == self.study_hours,
                             lambda event, number=number: self.pick_study_hours(number),
                             f"{number} hours a week") for number in HOURS_A_WEEK]
        controls = [self.inside(look.title("Which days?", 20), bottom=10),
                    self.inside(ft.Row(days, spacing=0,
                                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN)),
                    self.inside(look.title("How many hours a week?", 20), top=22, bottom=10),
                    self.inside(ft.Row(hours, spacing=0,
                                       alignment=ft.MainAxisAlignment.SPACE_BETWEEN))]
        if len(self.study_days) == 0:
            controls.append(self.inside(look.text("Pick at least one day.", 15, color="soft"),
                                        top=20))
            return controls

        new_plan = courses.make_course_plan(course, self.study_days, self.study_hours,
                                            date.today())
        old = self.plan["courses"].get(course["id"])
        if old is not None:  # finished sessions stay finished
            new_plan = courses.keep_progress(old, new_plan)
        end = courses.last_day(new_plan)
        left = len([one for one in new_plan["sessions"] if not one["done"]])
        words = f"{left} sessions, {courses.session_length(new_plan)} each."
        if course["hours"] is None:
            words += f" We plan the first {courses.WEEKS_WITHOUT_LENGTH} weeks."
        else:
            words += f" You finish around {nice_date(end)} {end.year}."
        controls.append(self.inside(look.text(words, 16, "bold"), top=20))
        if courses.is_too_long(self.study_days, self.study_hours):
            length = courses.session_length(new_plan)
            controls.append(self.inside(ft.Container(ft.Row([
                look.text(f"That's {length} in one day. Add more days?", 14, expand=True),
                look.small_button("Spread it out", lambda event: self.spread_study_days(),
                                  is_strong=True)], spacing=12),
                bgcolor=look.colors["soft_yellow"], border_radius=20, padding=14), top=12))
        finish_by = planner.to_date(course["finish_by"])
        if finish_by is not None and end > finish_by:
            controls.append(self.inside(look.text(
                f"Too slow for the certificate. The last day is {nice_date(finish_by)} "
                f"{finish_by.year}, so pick more hours.", 14, color="alert"), top=6))
        controls.append(self.inside(look.main_button(
            "Put it in my calendar", lambda event: self.save_course(course, new_plan)), top=16))
        return controls

    def course_progress(self, course):
        look = self.look
        course_plan = self.plan["courses"][course["id"]]
        sessions = course_plan["sessions"]
        done = len([one for one in sessions if one["done"]])
        # Show the last one done, so a wrong tick can be taken back.
        first = max(0, min([number for number, one in enumerate(sessions) if not one["done"]],
                           default=len(sessions)) - 1)
        controls = [
            self.inside(ft.Row([look.title("Your sessions", 22, expand=True),
                                look.text(f"{done} of {len(sessions)}", 15, "bold", "soft")]),
                        bottom=8),
            self.inside(look.bar(done / len(sessions)), bottom=10)]
        length = courses.session_length(course_plan)
        for session in sessions[first:first + 6]:
            controls.append(self.inside(self.session_row(session, length)))
        controls += [
            self.inside(look.main_button("Change my days",
                                         lambda event: self.change_course(), False), top=18),
            self.inside(look.main_button("Remove from my plan",
                                         lambda event: self.ask_remove_course(course), False),
                        top=10)]
        return controls

    def session_row(self, session, length):
        look = self.look
        day = planner.to_date(session["date"])
        name = "Today" if day == date.today() else WEEKDAYS[day.weekday()]
        is_done = session["done"]
        return ft.Container(ft.Row([
            look.tick_circle(is_done), look.text(f"{name}, {nice_date(day)}", 16,
                                                 color="soft" if is_done else "ink", expand=True),
            look.text(length, 14, "bold", "soft")], spacing=12), height=48,
            on_click=lambda event: self.tick(session))

    def pick_study_day(self, number):
        if number in self.study_days:
            self.study_days.remove(number)
        else:
            self.study_days.append(number)
        self.redraw()

    def spread_study_days(self):
        self.study_days = courses.spread_days(self.study_days, self.study_hours)
        self.redraw()

    def pick_study_hours(self, number):
        self.study_hours = number
        self.redraw()

    def change_course(self):
        self.is_choosing = True
        self.redraw()

    def save_course(self, course, new_plan):
        self.plan["courses"][course["id"]] = new_plan
        self.is_choosing = False
        self.save_and_redraw()
        self.say("It's in your calendar.")
        self.ask_account()

    def ask_remove_course(self, course):
        def remove():
            del self.plan["courses"][course["id"]]
            self.is_choosing = True
            self.save_and_redraw()

        self.open_window("Remove it?", [self.look.text(
            "Its sessions leave your calendar.", color="soft")],
            [("Keep it", None, False), ("Remove", remove, True)])

    def course_plan_row(self, course, course_plan):
        look = self.look
        sessions = course_plan["sessions"]
        done = len([one for one in sessions if one["done"]])
        session = courses.next_session(course_plan)
        day = None if session is None else planner.to_date(session["date"])
        words = f"{done} of {len(sessions)} sessions done"
        if day is not None:
            words = f"Next on {WEEKDAYS[day.weekday()]}, {words}"
        return look.row_card(ft.Row([
            look.leaf(day or courses.last_day(course_plan)),
            ft.Column([
                look.text(course["title"], 17, "bold"),
                look.text(words, 14, color="soft"),
                ft.Container(look.bar(done / len(sessions)), padding=ft.Padding.only(top=6)),
            ], spacing=2, expand=True)],
            spacing=14, vertical_alignment=ft.CrossAxisAlignment.START),
            lambda event: self.open_course(course))

    def move_missed_sessions(self, today):
        moved = [one for one in self.plan["courses"].values() if courses.move_missed(one, today)]
        if len(moved) > 0:
            self.save()
            day = planner.to_date(courses.next_session(moved[0])["date"])
            name = "today" if day == today else WEEKDAYS[day.weekday()]
            if self.is_psst():
                self.say(f"It's okay! We moved your session to {name}.")
            else:
                self.say(f"You skipped a session. It's {name} now. No excuses.")

    # ---------- Notifications ----------

    def open_from_notification(self):
        """Tapping a notification opens the calendar on today."""
        today = date.today()
        self.year, self.month, self.picked_day = today.year, today.month, today
        self.go_to_tab(1)

    def notify_card(self):
        look = self.look
        return ft.Container(ft.Column([
            look.title("Want a reminder?", 20),
            look.text("One notification a day at most, only when something is coming up.", 14,
                      color="soft"),
            ft.Row([look.small_button("Turn on", lambda event: self.turn_on_notify(),
                                      ft.Icons.NOTIFICATIONS_OUTLINED, True),
                    look.small_button("No thanks", lambda event: self.set_notify(False))],
                   spacing=8)], spacing=8),
            bgcolor=look.colors["card" if look.is_dark else "tint"], border_radius=24, padding=18)

    def set_notify(self, value):
        if value:
            self.turn_on_notify()
        else:
            self.plan["notify"] = False
            self.save_and_redraw()

    def turn_on_notify(self):
        async def ask():
            self.plan["notify"] = await self.notifier.ask_permission()
            self.save_and_redraw()
            if not self.plan["notify"]:
                self.say("Your device said no. Allow notifications for Pssto in its settings.")

        self.page.run_task(ask)

    def send_test(self):
        async def send():
            is_psst = self.plan["teller"] == "Psst"
            title = "Psst! It works" if is_psst else "It works. Obviously."
            if not await self.notifier.show(notify.TEST_ID, title, "This is how we remind you."):
                self.say("Notifications do not work here yet.")

        self.page.run_task(send)

    async def plan_reminders(self):
        """Give the phone the reminders for the coming weeks."""
        messages = []
        if self.plan["notify"]:
            messages = notify.make_messages(self.opportunities, self.courses, self.plan,
                                            date.today())
        await self.notifier.plan(messages, self.plan["notify_hour"])

    async def start_reminders(self):
        """Runs when the app opens. A computer shows today's reminder now."""
        await self.plan_reminders()
        today = date.today()
        is_new_day = self.plan["last_shown"] != today.isoformat()
        if self.plan["notify"] and is_new_day and not self.notifier.plans_ahead():
            found = notify.reminders_for(today, self.opportunities, self.courses, self.plan, today)
            weekly = notify.weekly_message(today, self.opportunities, self.plan)
            if len(found) > 0 or weekly is not None:
                message = notify.make_message(today, found, weekly)
                if await self.notifier.show(message["id"], message["title"], message["body"]):
                    self.plan["last_shown"] = today.isoformat()
                    storage.save_plan(PLAN_FILE, self.plan)

    # ---------- Account ----------

    async def start_account(self):
        """Runs when the app opens. Get the newest plan, or send ours first."""
        if not self.account.is_signed_in():
            return
        if self.account.is_unsaved():
            await self.send_plan()
            return
        try:
            server_plan = await self.account.load_plan()
        except account.AccountError as error:
            self.say_if_signed_out(error)
            return
        # Did the user already change something while we were waiting? Then ours is newer.
        if server_plan is not None and not self.account.is_unsaved():
            new_plan = storage.from_account(server_plan, self.plan, self.opportunities)
            if new_plan != self.plan:
                self.use_plan(new_plan)

    def use_plan(self, new_plan):
        self.plan = new_plan
        storage.save_plan(PLAN_FILE, self.plan)
        self.look = Look(self.plan["dark"])
        self.paint()
        self.redraw()
        self.page.run_task(self.plan_reminders)

    async def send_plan(self, wait=0):
        """Send the plan to the account. Quick taps are sent together."""
        mine = self.changes
        await asyncio.sleep(wait)
        if mine != self.changes or not self.account.is_signed_in():
            return
        try:
            await self.account.save_plan(storage.for_account(self.plan))
            if mine == self.changes:
                self.account.set_unsaved(False)
        except account.AccountError as error:  # no internet: we try again later
            self.say_if_signed_out(error)

    def say_if_signed_out(self, error):
        if isinstance(error, account.SignedOut):
            self.say(str(error))
            self.redraw()

    def ask_account(self):
        """After the first save we ask once. Saying no is fine."""
        if self.account.is_signed_in() or self.plan["asked_account"]:
            return
        self.plan["asked_account"] = True
        self.save()
        self.open_window("Keep your plan safe?", [self.look.text(
            "Make a free account and your plan stays with you, even on a new phone.",
            color="soft")], [("Not now", None, False),
                             ("Sign up", lambda: self.open_account(True), True)])

    def account_card(self):
        look = self.look
        if self.account.is_signed_in():
            parts = [look.text("Your account", 16, "bold"),
                     look.text(self.account.email(), 15),
                     look.text("Your plan is saved in your account.", 14, color="soft")]
        else:
            parts = [look.text("Keep your plan safe", 16, "bold"),
                     look.text("Now it is only on this device. With a free account it stays "
                               "with you, even on a new phone.", 14, color="soft"),
                     ft.Container(ft.Row([
                         look.small_button("Sign up", lambda event: self.open_account(True),
                                           is_strong=True),
                         ft.Container(look.text("Sign in", 15, "bold"), padding=12,
                                      on_click=lambda event: self.open_account(False))],
                         spacing=4), padding=ft.Padding.only(top=8))]
        return ft.Container(ft.Column(parts, spacing=2), bgcolor=look.colors["tint"],
                            border_radius=20, padding=18)

    def open_account(self, is_new):
        last_screen, last_back = self.redraw, self.go_back

        def go_back():
            self.redraw, self.go_back = last_screen, last_back
            self.form["password"], self.form["problem"] = "", None
            self.redraw()

        self.is_new = is_new
        self.go_back = go_back
        self.redraw = self.show_account
        self.redraw()
        self.page.run_task(self.check_google)

    def show_account(self):
        look = self.look
        if self.is_new:
            title, label = "Make your account", "Create my account"
            words = "I'll keep your plan safe." if self.is_psst() else "Sign up. I'll wait."
            other = "I already have an account"
        else:
            title, label = "Welcome back", "Sign in"
            words = "I missed you!" if self.is_psst() else "You're late."
            other = "I'm new here"
        controls = [
            self.back_button(),
            self.inside(ft.Row([
                ft.Image(src=self.mascot("pick"), width=88, height=88),
                ft.Column([look.title(title, 26), look.text(words, 15, color="soft")],
                          spacing=2, expand=True)], spacing=16), top=4, bottom=20),
            *self.google_part(),
            # In one group, so the password manager of the phone can fill in both.
            self.inside(ft.AutofillGroup(ft.Column([
                ft.Row([self.form_box("email", "Email")]),
                ft.Row([self.form_box("password", "Password")])], spacing=10)))]
        if self.is_new:
            controls += [
                self.inside(look.text(f"At least {account.MIN_PASSWORD} characters.", 13,
                                      color="soft"), top=6),
                self.inside(ft.Container(ft.Row([
                    look.tick_circle(self.form["old_enough"]),
                    look.text(f"I'm {account.MIN_AGE} or older", 16)], spacing=12),
                    height=48, on_click=lambda event: self.tick_age()), top=8)]
            controls.append(self.inside(look.text(
                "We only use your email for your account. No ads, no spam.", 14, color="soft"),
                top=6))
            controls.append(self.inside(self.privacy_link()))
        else:
            controls.append(self.inside(ft.Row([ft.Container(
                look.text("Forgot password?", 15, "bold"), height=44,
                alignment=ft.Alignment.CENTER_LEFT,
                on_click=lambda event: self.open_forgot())]), top=4))
        controls.append(self.inside(ft.Container(ft.Row([
            look.tick_circle(self.form["remember"]),
            ft.Column([look.text("Remember my email", 16),
                       look.text("You stay signed in until you sign out.", 13, color="soft")],
                      spacing=0, expand=True)], spacing=12),
            on_click=lambda event: self.tick_remember()), top=12))
        if self.form["problem"] is not None:
            controls.append(self.inside(look.text(self.form["problem"], 15, "bold", "alert"),
                                        top=12))
        controls += [
            self.inside(look.main_button("One moment..." if self.is_busy else label,
                                         lambda event: self.send_form()), top=18),
            self.inside(look.main_button(other, lambda event: self.other_form(), False),
                        top=10, bottom=24)]
        self.show("account", controls)

    def privacy_link(self):
        look = self.look
        return ft.Row([ft.Container(ft.Row([
            look.text("Privacy", 15, "bold"),
            ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18, color=look.colors["ink"])],
            spacing=2, tight=True), height=44, on_click=lambda event: self.open_privacy())])

    def open_privacy(self):
        last_screen, last_back = self.redraw, self.go_back

        def go_back():
            self.redraw, self.go_back = last_screen, last_back
            self.redraw()

        self.go_back = go_back
        self.redraw = self.show_privacy
        self.redraw()

    def show_privacy(self):
        look = self.look
        controls = [self.back_button(), self.inside(look.title("Privacy", 32), top=2),
                    self.inside(look.text(f"Last changed on {privacy.UPDATED}.", 14,
                                          color="soft"), top=2)]
        for title, words in privacy.PARTS:
            controls.append(self.inside(look.title(title, 20), top=22))
            controls.append(self.inside(look.text(words), top=4))
        self.show("privacy", controls + [ft.Container(height=30)])

    def form_box(self, name, hint):
        """A text box that remembers its words when the screen is drawn again."""
        def keep(event):
            self.form[name] = event.control.value

        is_password = name == "password"
        box = self.look.input_box(hint, lambda event: self.send_form())
        box.value = self.form[name]
        box.on_change = keep
        box.password = box.can_reveal_password = is_password
        box.autocorrect = box.enable_suggestions = False
        if not is_password:
            box.keyboard_type = ft.KeyboardType.EMAIL
            box.autofill_hints = ft.AutofillHint.EMAIL
        elif self.is_new:
            box.autofill_hints = ft.AutofillHint.NEW_PASSWORD
        else:
            box.autofill_hints = ft.AutofillHint.PASSWORD
        return box

    def empty_form(self):
        """The email of last time is already there."""
        return {"email": self.account.last_email(), "password": "", "code": "", "old_enough": False,
                "remember": True, "problem": None}

    def tick_remember(self):
        self.form["remember"] = not self.form["remember"]
        self.redraw()

    def tick_age(self):
        self.form["old_enough"] = not self.form["old_enough"]
        self.form["problem"] = None
        self.redraw()

    def other_form(self):
        self.is_new = not self.is_new
        self.form["problem"] = None
        self.redraw()

    def send_form(self):
        if self.is_busy:
            return
        form = self.form
        form["problem"] = account.check_form(form["email"], form["password"],
                                             form["old_enough"], self.is_new)
        self.is_busy = form["problem"] is None
        self.redraw()
        if self.is_busy:
            self.page.run_task(self.enter_account)

    async def enter_account(self):
        """Sign up or sign in, then bring the two plans together."""
        form = self.form
        try:
            if self.is_new:
                await self.account.sign_up(form["email"], form["password"])
            else:
                await self.account.sign_in(form["email"], form["password"])
                await self.bring_plan()
        except account.NeedsCode:
            await self.ask_confirm_code()
            return
        except account.AccountError as error:
            self.is_busy = False
            form["problem"] = str(error)
            self.redraw()
            return
        self.finish_entering()

    async def ask_confirm_code(self):
        """A new account already got its code. Someone who comes back later needs a new one."""
        problem = None
        if not self.is_new:
            try:
                await self.account.send_confirm_code(self.form["email"].strip())
            except account.AccountError as error:
                problem = str(error)
        self.is_busy = False
        self.open_confirm(problem)

    async def bring_plan(self):
        """Put the plan of the account and the one of this phone together. False when there is
        nothing in the account yet."""
        try:
            server_plan = await self.account.load_plan()
        except account.AccountError:
            self.account.forget()  # without the old plan we could overwrite it
            raise
        if server_plan is None:
            return False
        server_plan = storage.from_account(server_plan, self.plan, self.opportunities)
        self.plan = storage.merge(server_plan, self.plan)
        return True

    def finish_entering(self):
        self.is_busy = False
        self.account.keep_email(self.account.email() if self.form["remember"] else None)
        self.form = self.empty_form()
        self.use_plan(self.plan)
        self.go_back()
        self.save()
        self.say("Your plan is safe now." if self.is_psst() else "Good. Now do the work.")

    def sign_out(self):
        async def leave():
            if self.account.is_unsaved():
                await self.send_plan()
                if not self.account.is_signed_in():
                    return  # the server forgot us, so the plan stays here
            if self.account.is_unsaved():
                self.say("You're offline. Sign out later, so nothing gets lost.")
                return
            await self.account.sign_out()
            teller, tips = self.plan["teller"], self.plan["tips"]
            # Life admin and filters live only on this phone, so they stay here.
            private = {name: self.plan[name] for name in storage.PRIVATE_PARTS}
            self.plan = storage.empty_plan()
            self.plan.update(private, teller=teller, tips=tips, met=True, asked_account=True,
                             dark=self.look.is_dark)
            self.save()
            self.go_to_tab(3)
            self.say("Signed out. Your plan is in your account.")
            await self.plan_reminders()

        self.page.run_task(leave)

    def ask_delete_account(self):
        def delete():
            self.page.run_task(self.delete_account)

        self.open_window("Delete your account?", [self.look.text(
            "Your account and your whole plan will be gone for good, on every device.",
            color="soft")], [("Keep it", None, False), ("Delete", delete, True)])

    async def delete_account(self):
        try:
            await self.account.delete()
        except account.AccountError as error:
            self.say(str(error))
            return
        self.start_over()
        self.say("Your account is gone.")

    # ---------- Me ----------

    def show_me(self):
        look = self.look
        controls = [
            self.inside(ft.Row([
                look.title("Me", 32, expand=True),
                self.help_button(),
                ft.IconButton(ft.Icons.SETTINGS_OUTLINED, icon_color=look.colors["ink"],
                              icon_size=28, tooltip="Settings",
                              on_click=lambda event: self.open_settings())]), top=10, bottom=4),
            self.inside(look.title("Your fields"), top=8),
            self.inside(look.text("The ones you pick go first in Discover.", 14, color="soft")),
            *self.favorite_buttons(),
            self.inside(look.title("Who sends your reminders?"), top=28),
            self.inside(look.text("The same reminders, in a different voice.", 14, color="soft"),
                        top=2, bottom=12),
            self.inside(self.teller_cards()),
            self.inside(self.account_card(), top=28),
            self.inside(ft.Column([
                self.me_row("How to use Pssto", ft.Icons.HELP_OUTLINE, self.open_guide),
                self.me_row("Wrapped", ft.Icons.AUTO_AWESOME_OUTLINED,
                            lambda: self.open_wrapped(date.today().year, date.today().month)),
                self.me_row("About you", ft.Icons.PERSON_SEARCH_OUTLINED,
                            lambda: self.open_page(self.show_about_me)),
                self.me_row("My free time", ft.Icons.CALENDAR_VIEW_MONTH, self.open_free_time),
                self.me_row("Life admin", ft.Icons.DESCRIPTION_OUTLINED, self.open_papers),
                self.me_row("Stay safe and get help", ft.Icons.HEALTH_AND_SAFETY_OUTLINED,
                            lambda: self.open_page(self.show_safety)),
                self.me_row("Write to us", ft.Icons.MAIL_OUTLINE,
                            lambda: self.open_page(self.show_contact)),
                self.me_row("About Pssto", ft.Icons.INFO_OUTLINE,
                            lambda: self.open_page(self.show_about))], spacing=0),
                top=18, bottom=24)]
        self.show("me", controls)

    def me_row(self, label, icon, action):
        look = self.look
        return ft.Container(ft.Row([
            ft.Icon(icon, size=24, color=look.colors["ink"]),
            look.text(label, 17, "bold", expand=True),
            ft.Icon(ft.Icons.CHEVRON_RIGHT, color=look.colors["soft"])], spacing=14),
            height=54, on_click=lambda event: action())

    def open_settings(self):
        self.go_back = self.show_tab
        self.redraw = self.show_settings
        self.redraw()

    def show_settings(self):
        look = self.look
        controls = [
            self.back_button(), self.inside(look.title("Settings", 32), top=2, bottom=12),
            self.inside(ft.Row([look.text("Region", 16, expand=True), self.region_button()],
                               height=56)),
            self.inside(ft.Row([look.text("Your age", 16, expand=True), self.age_button()],
                               height=56)),
            self.inside(ft.Row([look.text("Dark mode", 16, expand=True),
                                self.switch(look.is_dark, self.set_dark)], height=56)),
            self.inside(ft.Row([look.text(f"{self.plan['teller']} finds things for me", 16,
                                          expand=True),
                                self.switch(self.plan["picks"]["on"], self.set_picks)],
                               height=56)),
            self.inside(ft.Row([look.text("Notifications", 16, expand=True),
                                self.switch(self.plan["notify"] is True, self.set_notify)],
                               height=56)),
            self.inside(ft.Row([
                look.small_button(f"Every day at {self.plan['notify_hour']}:00",
                                  lambda event: self.ask_notify_hour(), ft.Icons.SCHEDULE),
                look.small_button("Send a test", lambda event: self.send_test())],
                spacing=8, visible=self.plan["notify"] is True), bottom=8),
            self.inside(ft.Row([
                ft.Column([look.text("One message about my week", 16),
                           look.text("Every Sunday, only if there is something to say.", 14,
                                     color="soft")], spacing=0, expand=True),
                self.switch(self.plan["weekly"], self.set_weekly)],
                visible=self.plan["notify"] is True), bottom=8),
            self.inside(self.privacy_link(), top=4)]
        if self.account.is_signed_in():
            controls += [
                self.inside(look.main_button("Sign out", lambda event: self.sign_out(), False),
                            top=10),
                self.inside(look.main_button("Delete my account",
                                             lambda event: self.ask_delete_account(), False),
                            top=10, bottom=24)]
        else:
            controls.append(self.inside(look.main_button(
                "Delete my data", lambda event: self.ask_delete(), False), top=10, bottom=24))
        self.show("settings", controls)

    def ask_notify_hour(self):
        self.ask_choice("What time?", "notify_hour", NOTIFY_HOURS, lambda hour: f"{hour}:00")

    def pick_favorite(self, name):
        if name in self.plan["favorites"]:
            self.plan["favorites"].remove(name)
        else:
            self.plan["favorites"].append(name)
        self.save_and_redraw()

    def teller_cards(self):
        return ft.Row([
            self.teller_card("Psst", "Kind and excited about everything",
                             "It's okay! Let's do it on Thursday."),
            self.teller_card("Presto", "Strict, but wants you to win",
                             "You skipped it. Thursday, then. I wrote it down.")],
            spacing=10)

    def teller_card(self, name, question, sample):
        """A character to pick, with an example of how it talks."""
        look = self.look
        is_picked = self.plan["teller"] == name
        return ft.Container(ft.Column([
            ft.Image(src=f"{name.lower()}_pick.png", width=118, height=118),
            look.title(name, 22),
            ft.Container(look.text(question, 14, "bold", text_align=ft.TextAlign.CENTER),
                         height=42, alignment=ft.Alignment.CENTER),
            ft.Container(look.text(f"\"{sample}\"", 13, text_align=ft.TextAlign.CENTER),
                         bgcolor=look.colors["back"], border_radius=14, height=78, padding=8,
                         alignment=ft.Alignment.CENTER)],
            spacing=6, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            expand=True, padding=12, border_radius=24, bgcolor=look.colors["soft_cream"],
            border=ft.Border.all(4, RED if is_picked else look.colors["soft_cream"]),
            on_click=lambda event: self.pick_teller(name))

    def pick_teller(self, name):
        self.plan["teller"] = name
        self.save_and_redraw()

    def ask_delete(self):
        self.open_window("Delete everything?", [self.look.text(
            "Your saved openings, steps and dates will be gone for good.", color="soft")],
            [("Keep it", None, False), ("Delete", self.start_over, True)])

    def start_over(self):
        """Back to an empty plan and the very first slide."""
        self.plan = storage.empty_plan()
        self.field = "All"
        self.group, self.view = None, self.new_view()
        self.go_to_tab(0)
        self.slide = 0
        self.redraw = self.show_welcome
        self.set_dark(False)


if __name__ == "__main__":
    ft.run(PsstoApp, assets_dir="assets")
