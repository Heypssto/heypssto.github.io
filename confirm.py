"""Check your email. A new account opens with a code from our email, without leaving the app."""

import flet as ft

import account


class ConfirmScreens:
    """The page for the code of a new account in PsstoApp."""

    def open_confirm(self, problem=None):
        last_back = self.go_back

        def go_back():
            if self.is_busy:
                return
            self.redraw, self.go_back = self.show_account, last_back
            self.form.update(code="", problem=None)
            self.redraw()

        self.form.update(email=self.form["email"].strip(), code="", problem=problem)
        self.go_back = go_back
        self.redraw = self.show_confirm
        self.redraw()

    def show_confirm(self):
        look = self.look
        words = "So close! One code and you're in." if self.is_psst() else "One code. Then work."
        controls = [
            self.back_button(),
            self.inside(ft.Row([
                ft.Image(src=self.mascot("pick"), width=88, height=88),
                ft.Column([look.title("Check your email", 26), look.text(words, 15, color="soft")],
                          spacing=2, expand=True)], spacing=16), top=4, bottom=20),
            self.inside(look.text(f"We sent a code to {self.form['email']}. Look in your spam "
                                  "too.", 15), bottom=12),
            self.inside(ft.Row([self.forgot_box("code", "Code from the email",
                                                self.send_confirm)]))]
        if self.form["problem"] is not None:
            controls.append(self.inside(look.text(self.form["problem"], 15, "bold", "alert"),
                                        top=12))
        controls += [
            self.inside(look.main_button("One moment..." if self.is_busy else "Open my account",
                                         lambda event: self.send_confirm()), top=18),
            self.inside(look.main_button(
                "Send a new code", lambda event: self.try_forgot(None, self.new_confirm_code),
                False), top=10),
            self.inside(look.text("Wrong email? Go back and change it.", 14, color="soft"),
                        top=14, bottom=24)]
        self.show("confirm", controls)

    def send_confirm(self):
        self.try_forgot(account.check_code(self.form["code"]), self.confirm_email)

    async def new_confirm_code(self):
        await self.account.send_confirm_code(self.form["email"])
        self.form["code"] = ""
        self.say("A new code is on its way.")

    async def confirm_email(self):
        form = self.form
        await self.account.confirm(form["email"], form["code"],
                                   form["password"] if self.is_new else None)
        problem = None
        try:
            await self.bring_plan()
        except account.AccountError:
            problem = "Your account is ready. Sign in now."
        self.is_busy = False
        self.go_back()  # to the sign in page
        if problem is None:
            self.finish_entering()
        else:
            self.is_new = False
            self.form["problem"] = problem
