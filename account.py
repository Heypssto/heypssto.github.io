"""Accounts: sign up, sign in and keep the plan on the server (Supabase)."""

import asyncio
import json
import os
import time
from datetime import datetime, timezone

import httpx

URL = "https://itjwobtaamurqisglizg.supabase.co"
# This key is made to be public. The rules in supabase.sql protect the data.
# The secret key must never be in the app.
PUBLIC_KEY = "sb_publishable_c0hqDPZmHZwV2aswXNBmwg_2EIPgjsH"

MIN_PASSWORD = 8
MIN_AGE = 16
# What the server calls a problem, and what we say about it.
PROBLEMS = {
    "invalid_credentials": "That email and password don't match.",
    "user_already_exists": "This email already has an account. Sign in instead.",
    "email_exists": "This email already has an account. Sign in instead.",
    "weak_password": "That password is too easy to guess. Try a longer one.",
    "email_address_invalid": "That email doesn't look right.",
    "validation_failed": "That email doesn't look right.",
    "email_not_confirmed": "Type the code from our email first.",
    "otp_expired": "That code is wrong or too old. Check it, or get a new one.",
    "same_password": "That is your old password. Pick a new one.",
    "email_address_not_authorized": "We can't send emails right now. Write to heypssto@gmail.com.",
    "over_request_rate_limit": "Too many tries. Wait a few minutes.",
}


class AccountError(Exception):
    """Something went wrong. The message is for the user."""


class Offline(AccountError):
    """We could not reach the server. Trying again later can help."""


class SignedOut(AccountError):
    """The server does not know this sign in any more."""


def check_email(email):
    """Return what is wrong with it, or None when it is fine. The next ones do the same."""
    name, _, place = email.strip().partition("@")
    return "Type your email first." if name == "" or "." not in place else None


def check_new_password(password):
    if len(password) < MIN_PASSWORD:
        return f"Your password needs at least {MIN_PASSWORD} characters."
    return None


def clean_code(code):
    """People copy a code with spaces around or inside it."""
    return "".join(code.split())


def check_code(code):
    code = clean_code(code)
    if not (code.isascii() and code.isdigit() and 6 <= len(code) <= 10):
        return "Type the code from our email. It has only numbers."
    return None


def check_form(email, password, is_old_enough, is_new):
    problem = check_email(email) or (check_new_password(password) if is_new else None)
    if problem is not None:
        return problem
    if password == "":
        return "Type your password."
    if is_new and not is_old_enough:
        return f"You need to be {MIN_AGE} or older to make an account."
    return None


class NeedsCode(AccountError):
    """The account is there, but the user has to type the code from our email first."""


class Account:
    """Remembers who is signed in, in a small file next to the plan."""

    def __init__(self, path):
        self.path = path
        self.email_path = os.path.join(os.path.dirname(path), "last_email.txt")
        self.lock = asyncio.Lock()
        self.session = None
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as file:
                    self.session = json.load(file)
                self.session["refresh_token"], self.session["user_id"]
            except (ValueError, KeyError, TypeError):
                self.session = None

    def is_signed_in(self):
        return self.session is not None

    def email(self):
        return self.session["email"]

    def is_unsaved(self):
        """Are there changes the server has not seen yet?"""
        return self.session is not None and self.session["unsaved"]

    def set_unsaved(self, value):
        if self.session is not None and self.session["unsaved"] != value:
            self.session["unsaved"] = value
            self.write()

    def write(self):
        with open(self.path + ".tmp", "w", encoding="utf-8") as file:
            json.dump(self.session, file)
        os.replace(self.path + ".tmp", self.path)

    def last_email(self):
        """The email to fill in for the user next time, or an empty text."""
        if not os.path.exists(self.email_path):
            return ""
        with open(self.email_path, encoding="utf-8") as file:
            return file.read().strip()

    def keep_email(self, email):
        """None means that we don't remember it."""
        if email is not None:
            with open(self.email_path, "w", encoding="utf-8") as file:
                file.write(email.strip())
        elif os.path.exists(self.email_path):
            os.remove(self.email_path)

    def forget(self):
        self.session = None
        if os.path.exists(self.path):
            os.remove(self.path)

    def remember(self, answer, unsaved):
        self.session = {
            "access_token": answer["access_token"], "refresh_token": answer["refresh_token"],
            "ends_at": time.time() + answer["expires_in"],
            "email": answer["user"]["email"], "user_id": answer["user"]["id"],
            "unsaved": unsaved}
        self.write()

    # ---------- talking to the server ----------

    async def send(self, method, path, body=None, token=None, headers=None):
        all_headers = {"apikey": PUBLIC_KEY, **(headers or {})}
        if token is not None:
            all_headers["Authorization"] = f"Bearer {token}"
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                answer = await client.request(method, URL + path, json=body, headers=all_headers)
        except httpx.HTTPError:
            raise Offline("We can't reach Pssto. Are you online?") from None
        try:
            data = answer.json()
        except ValueError:  # an empty answer is normal for some requests
            data = None
        if answer.status_code >= 500:
            raise Offline("Our server is not answering. Try again in a bit.")
        if answer.status_code >= 400:
            code = data.get("error_code") or data.get("code") if isinstance(data, dict) else None
            if answer.status_code == 429:
                code = "over_request_rate_limit"
            print("The server said no:", answer.status_code, code)
            error = AccountError(PROBLEMS.get(code, "That didn't work. Try again."))
            error.status, error.code = answer.status_code, code
            raise error
        return data

    async def get_token(self):
        """The key for this user. It lasts an hour, then we ask for a new one."""
        async with self.lock:  # an old refresh token only works once
            if self.session is None:
                raise SignedOut("Sign in again to keep saving.")
            if self.session["ends_at"] - time.time() < 60:
                try:
                    answer = await self.send("POST", "/auth/v1/token?grant_type=refresh_token",
                                             {"refresh_token": self.session["refresh_token"]})
                except Offline:
                    raise
                except AccountError as error:
                    if error.status == 429:
                        raise
                    self.forget()
                    raise SignedOut("Sign in again to keep saving.") from None
                self.remember(answer, self.session["unsaved"])
            return self.session["access_token"]

    async def sign_up(self, email, password):
        answer = await self.send("POST", "/auth/v1/signup",
                                 {"email": email.strip(), "password": password})
        if "access_token" not in answer:  # the server wants to check the email first
            if answer.get("identities") == []:  # this is how it says that the email is taken
                raise AccountError(PROBLEMS["email_exists"])
            raise NeedsCode(PROBLEMS["email_not_confirmed"])
        self.remember(answer, True)

    async def sign_in(self, email, password):
        try:
            answer = await self.send("POST", "/auth/v1/token?grant_type=password",
                                     {"email": email.strip(), "password": password})
        except AccountError as error:
            if getattr(error, "code", None) == "email_not_confirmed":
                raise NeedsCode(str(error)) from None
            raise
        self.remember(answer, True)

    async def send_confirm_code(self, email):
        """A new code for an account that is not open yet."""
        await self.send("POST", "/auth/v1/resend", {"type": "signup", "email": email})

    async def confirm(self, email, code, password=None):
        """The code opens the new account. Someone who signed up twice may have typed two
        passwords, and the server keeps the first one. So we save the last one again."""
        answer = await self.send("POST", "/auth/v1/verify", {
            "type": "email", "email": email, "token": clean_code(code)})
        if password is not None:
            try:
                await self.send("PUT", "/auth/v1/user", {"password": password},
                                answer["access_token"])
            except AccountError:
                pass  # most of the time it is the same password, and the server says so
        self.remember(answer, True)

    async def send_code(self, email):
        """Ask for an email with a code. The server never says if the email has an account."""
        await self.send("POST", "/auth/v1/recover", {"email": email})

    async def use_code(self, email, code):
        """Trade the code for a sign in. We only remember it after the new password is saved."""
        return await self.send("POST", "/auth/v1/verify", {
            "type": "recovery", "email": email, "token": clean_code(code)})

    async def set_password(self, answer, password):
        await self.send("PUT", "/auth/v1/user", {"password": password}, answer["access_token"])
        self.remember(answer, True)

    async def is_google_on(self):
        """Google only works after it is turned on in Supabase."""
        answer = await self.send("GET", "/auth/v1/settings")
        return bool(answer.get("external", {}).get("google"))

    async def sign_in_google(self, code, secret):
        """The browser came back with a code. Together with our secret it opens the account."""
        answer = await self.send("POST", "/auth/v1/token?grant_type=pkce",
                                 {"auth_code": code, "code_verifier": secret})
        self.remember(answer, True)

    async def sign_out(self):
        """Tell the server too. If that fails, this device still forgets."""
        try:
            await self.send("POST", "/auth/v1/logout?scope=local", token=await self.get_token())
        except AccountError:
            pass
        self.forget()

    async def load_plan(self):
        """The plan on the server, or None for a new account."""
        rows = await self.send("GET", "/rest/v1/plans?select=data", token=await self.get_token())
        return rows[0]["data"] if len(rows) > 0 else None

    async def save_plan(self, plan):
        token = await self.get_token()
        now = datetime.now(timezone.utc).isoformat()
        await self.send("POST", "/rest/v1/plans?on_conflict=user_id",
                        {"user_id": self.session["user_id"], "data": plan, "updated_at": now},
                        token, {"Prefer": "resolution=merge-duplicates,return=minimal"})

    async def delete(self):
        await self.send("POST", "/rest/v1/rpc/delete_my_account", {}, await self.get_token())
        self.keep_email(None)
        self.forget()
