# The chat page of the preview on a new app database: what guests and users see, the account
# settings, the feedback, the export, deleting an account and answers in safe Markdown

import json
import re
import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from mrag import api, auth, db, service, ui
from mrag.translations import TEXT

PASSWORD = "correct horse battery staple"


@pytest.fixture
def client(database):
    return TestClient(app=api.app)


def page_config(html):
    found = re.search(r'<script type="application/json" id="page-config">(.*?)</script>', html)
    assert found
    return json.loads(found.group(1))


def log_in(client, email="ada@example.org", name="Ada Lovelace", role="member"):
    # Logs in through the login page and the API, as a browser does
    with db.get_sessionmaker()() as s:
        auth.create_user(s, email, name, PASSWORD, role)
        s.commit()
    csrf = page_config(client.get("/login").text)["csrf"]
    body = {"email": email, "password": PASSWORD}
    assert client.post("/v1/auth/login", json=body, headers={auth.CSRF_HEADER: csrf}).is_success
    client.headers[auth.CSRF_HEADER] = page_config(client.get("/").text)["csrf"]


def the_user():
    with db.get_sessionmaker()() as s:
        return s.scalars(select(db.User)).one()


# What the page shows


def test_a_guest_gets_the_chat_page_of_the_preview(client):
    html = client.get("/").text
    for part in (
        'id="sidebar"',
        'id="history"',
        'id="composer"',
        'id="attachBtn"',
        'id="guestBar"',
        'id="authModal"',
        'href="/login"',
        'href="/signup"',
    ):
        assert part in html, part
    assert 'id="settingsModal"' not in html and 'id="accountMenu"' not in html
    config = page_config(html)
    assert (config["user"], config["guest_left"], config["guest_limit"]) == (None, 5, 5)
    assert config["t"] == TEXT["en"] and config["max_message_length"] == 4000
    # The size limit of uploads, for the text of a refused upload
    assert config["max_upload_mb"] == 50
    assert config["max_pages"] == 1000


def test_a_user_gets_the_account_menu_and_settings(client):
    log_in(client)
    html = client.get("/").text
    for part in (
        'id="accountMenu"',
        'id="settingsModal"',
        'id="feedbackModal"',
        'id="aboutModal"',
        '<span class="account-avatar" id="accountInitials">AL</span>',
        "How can I help you, Ada?",
    ):
        assert part in html, part
    assert 'id="authModal"' not in html and 'id="guestBar"' not in html
    assert page_config(html)["user"] == {
        "name": "Ada Lovelace",
        "email": "ada@example.org",
        "role": "member",
    }


def test_only_admins_see_the_admin_panel_item(client):
    log_in(client, role="admin")
    assert 'href="/admin"' in client.get("/").text
    client.cookies.clear()
    log_in(client, email="grace@example.org")
    assert 'href="/admin"' not in client.get("/").text


def test_the_top_bar_shows_the_model_of_this_profile(client):
    main = next(m for m in service.models().models if m.role == "main")
    label = ui.model_label(main.name, main.source)
    html = client.get("/").text
    assert f'<span class="model-name">{label}</span>' in html
    assert '<span class="pill">Local</span>' in html


def test_texts_that_promise_file_reading_stay_hidden(client):
    # The guest window is on the guest page, the help window on the page of a user
    guest_page = client.get("/").text
    assert 'id="authModal"' in guest_page
    assert f">{TEXT['en']['gm_uploads']}</li>" not in guest_page
    assert f">{TEXT['en']['gm_no_uploads']}</li>" not in guest_page
    log_in(client)
    user_page = client.get("/").text
    assert f"<summary>{TEXT['en']['faq3_q']}</summary>" in user_page
    assert f"<summary>{TEXT['en']['faq2_q']}</summary>" not in user_page


def test_the_hidden_sidebar_is_kept(client):
    assert 'class="sb-collapsed"' not in client.get("/").text
    client.cookies.set("sidebar", "collapsed")
    assert '<html lang="en" data-theme="dark" class="sb-collapsed">' in client.get("/").text
    client.cookies.delete("sidebar")
    log_in(client)
    client.patch("/v1/me/preferences", json={"sidebar_collapsed": True})
    assert 'class="sb-collapsed"' in client.get("/").text


def test_a_guest_sees_the_messages_left(client):
    client.get("/")
    with db.get_sessionmaker()() as s:
        s.scalars(select(db.BrowserSession)).one().guest_messages = 3
        s.commit()
    assert page_config(client.get("/").text)["guest_left"] == 2


def test_a_message_is_at_most_4000_characters(client):
    log_in(client)
    response = client.post("/v1/chat", json={"message": "x" * 4001})
    assert response.status_code == 422


# Account settings


def test_change_the_name(client):
    log_in(client)
    assert client.patch("/v1/me", json={"name": "  Grace Hopper "}).json() == {
        "name": "Grace Hopper",
        "initials": "GH",
    }
    assert the_user().name == "Grace Hopper"
    response = client.patch("/v1/me", json={"name": "x" * 61})
    assert (response.status_code, response.json()) == (400, {"detail": "name_invalid"})


def test_settings_are_saved_and_kept_in_cookies(client):
    log_in(client)
    saved = client.patch("/v1/me/preferences", json={"theme": "light", "language": "sv"}).json()
    assert saved == {**ui.DEFAULT_SETTINGS, "theme": "light", "language": "sv"}
    assert the_user().settings == saved
    assert client.cookies["lang"] == "sv" and client.cookies["theme"] == "light"
    assert '<html lang="sv" data-theme="light"' in client.get("/").text
    assert client.patch("/v1/me/preferences", json={"theme": "pink"}).status_code == 422


def test_change_the_password(client):
    log_in(client)
    with db.get_sessionmaker()() as s:
        auth.start_session(s, s.scalars(select(db.User)).one())
        s.commit()
    body = {
        "current_password": "wrong one entirely",
        "new_password": "a brand new passphrase",
        "confirm_password": "a brand new passphrase",
    }
    assert client.post("/v1/me/password", json=body).json() == {"detail": "password_wrong"}
    body["current_password"] = PASSWORD
    body["confirm_password"] = "something else"
    assert client.post("/v1/me/password", json=body).json() == {"detail": "password_match"}
    body["confirm_password"] = body["new_password"]
    old_cookie = client.cookies[auth.COOKIE]
    assert client.post("/v1/me/password", json=body).json() == {"changed": True}
    # This browser has a new session. The other login ended
    assert client.cookies[auth.COOKIE] != old_cookie
    with db.get_sessionmaker()() as s:
        assert len(s.scalars(select(db.BrowserSession)).all()) == 1
        assert auth.check_login(s, "ada@example.org", "a brand new passphrase")


def test_export_gives_only_the_own_chats_as_a_file(client, monkeypatch):
    log_in(client)
    with db.get_sessionmaker()() as s:
        ada = s.scalars(select(db.User)).one()
        grace = auth.create_user(s, "grace@example.org", "Grace", PASSWORD)
        for owner, title in ((ada, "Ada's chat"), (grace, "Grace's chat")):
            chat = db.Chat(user_id=owner.id, title=title)
            s.add(chat)
            s.flush()
            s.add(db.Message(chat_id=chat.id, role="user", content="Hello"))
        s.commit()
    response = client.get("/v1/me/export")
    assert response.headers["content-disposition"].startswith('attachment; filename="mdu-ai-lab-')
    data = response.json()
    assert data["user"] == {"name": "Ada Lovelace", "email": "ada@example.org"}
    assert [chat["title"] for chat in data["chats"]] == ["Ada's chat"]
    assert data["chats"][0]["messages"][0]["text"] == "Hello"


def test_delete_the_own_account(client):
    log_in(client)
    response = client.post("/v1/me/delete", json={"password": "not my password"})
    assert response.json() == {"detail": "password_wrong"}
    assert client.post("/v1/me/delete", json={"password": PASSWORD}).json() == {"deleted": True}
    with db.get_sessionmaker()() as s:
        assert s.scalars(select(db.User)).all() == []
        assert s.scalars(select(db.BrowserSession)).all() == []


def test_the_last_admin_cannot_delete_the_account(client):
    log_in(client, role="admin")
    response = client.post("/v1/me/delete", json={"password": PASSWORD})
    assert (response.status_code, response.json()) == (400, {"detail": "last_admin"})


def test_feedback(client):
    log_in(client)
    response = client.post("/v1/feedback", json={"kind": "idea", "message": "   "})
    assert response.json() == {"detail": "feedback_empty"}
    assert client.post("/v1/feedback", json={"kind": "praise", "message": "x"}).status_code == 422
    assert client.post("/v1/feedback", json={"kind": "idea", "message": " Dark mode "}).json() == {
        "sent": True
    }
    with db.get_sessionmaker()() as s:
        entry = s.scalars(select(db.Feedback)).one()
        assert (entry.kind, entry.message) == ("idea", "Dark mode")


def test_account_settings_need_a_login_and_the_token(client):
    client.get("/")
    for method, path, body in (
        ("patch", "/v1/me", {"name": "x"}),
        ("patch", "/v1/me/preferences", {"theme": "dark"}),
        ("post", "/v1/feedback", {"kind": "idea", "message": "x"}),
    ):
        response = getattr(client, method)(path, json=body)
        assert response.json() == {"detail": "forged_request"}, path
    assert client.get("/v1/me/export").json() == {"detail": "login_required"}
    log_in(client)
    del client.headers[auth.CSRF_HEADER]
    assert client.patch("/v1/me", json={"name": "x"}).json() == {"detail": "forged_request"}


# Answers in Markdown


@pytest.mark.parametrize(
    ("answer", "present", "absent"),
    [
        ("**bold** and a list:\n\n- one\n- two", ["<strong>bold</strong>", "<li>one</li>"], []),
        ("<script>alert(1)</script>", ["&lt;script&gt;"], ["<script>"]),
        ("[x](javascript:alert(1))", [], ["<a "]),
        ("![p](https://example.org/p.png)", [], ["<img"]),
        ("[site](https://example.org)", ['rel="noopener noreferrer"', 'target="_blank"'], []),
        ("| a | b |\n|---|---|\n| 1 | 2 |", ["<table>", "<td>1</td>"], []),
    ],
)
def test_answers_are_shown_as_safe_markdown(answer, present, absent):
    html = ui.answer_html(answer)
    for part in present:
        assert part in html
    for part in absent:
        assert part not in html


def test_a_saved_answer_comes_with_its_html(client):
    log_in(client)
    with db.get_sessionmaker()() as s:
        chat = db.Chat(user_id=s.scalars(select(db.User.id)).one(), title="Chat")
        s.add(chat)
        s.flush()
        s.add(db.Message(chat_id=chat.id, role="user", content="**not formatted**"))
        s.add(db.Message(chat_id=chat.id, role="assistant", content="**bold**"))
        s.commit()
        chat_id = chat.id
    user_turn, answer = client.get(f"/v1/chats/{chat_id}").json()["messages"]
    assert user_turn["html"] is None
    assert answer["html"] == "<p><strong>bold</strong></p>\n"


# Texts and scripts


def test_every_error_code_has_a_text_in_both_languages():
    sources = [(ui.HERE / name).read_text() for name in ("api.py", "auth.py", "service.py")]
    codes = set()
    for text in sources:
        codes |= set(re.findall(r'HTTPException\(\d+, "(\w+)"\)', text))
        codes |= set(re.findall(r'AccountError\("(\w+)"\)', text))
    loop = (ui.HERE / "harness" / "loop.py").read_text()
    codes |= set(re.findall(r'\(\w+Error, "(\w+)"\)', loop))
    assert {"chat_not_found", "guest_limit", "model_unavailable", "time_limit"} <= codes
    for lang in TEXT:
        missing = {code for code in codes if f"err_{code}" not in TEXT[lang]}
        assert missing == {"role_invalid"} or not missing, (lang, missing)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_the_page_scripts_are_valid_javascript():
    for path in ui.STATIC.glob("*.js"):
        subprocess.run(["node", "--check", str(path)], check=True)


# Runs the real app.js in Node with a minimal fake page. A message is sent in the start chat and
# its answer keeps streaming until the case's action has run, as when a user clicks during an
# answer. Prints where the next message would go and which chats the list shows
STREAM_SWITCH_JS = r"""
const fs = require("fs");
const vm = require("vm");
const [appPath, caseJson] = process.argv.slice(2);
const test = JSON.parse(caseJson);

// Any page element: every property and every call gives another such element
function element() {
  return new Proxy(function () {}, {
    get(target, prop) {
      if (prop === Symbol.iterator) return function* () {};
      if (prop === Symbol.toPrimitive) return () => "";
      if (prop === "then" || typeof prop === "symbol") return undefined;
      if (!(prop in target)) target[prop] = element();
      return target[prop];
    },
    set(target, prop, value) {
      target[prop] = value;
      return true;
    },
    apply: () => element(),
  });
}

async function main() {
  const config = { user: test.guest ? null : { name: "U" }, prefs: {}, t: {}, guest_left: 5 };
  const document = element();
  document.getElementById = (id) => {
    if (id === "page-config") return { textContent: JSON.stringify(config) };
    const node = element();
    node.value = "";
    node.disabled = false;
    return node;
  };
  const page = { document, console, setTimeout, clearTimeout, TextDecoder, window: element() };
  page.fetch = async () => ({ ok: true, json: async () => [] });
  vm.createContext(page);
  vm.runInContext(fs.readFileSync(appPath, "utf8"), page);
  const run = (code) => vm.runInContext(code, page);
  // The page loads its chat list at the start. The test sets its own state after that
  await new Promise((resolve) => setTimeout(resolve, 10));
  run('chats = [{id: "A", title: "A", messages: []}, {id: "B", title: "B", messages: []}]');
  run("currentId = " + JSON.stringify(test.start));
  // The server's chat list has no chat that was deleted. Requests after the answer are recorded
  let ended = false;
  const loaded = [];
  page.api = async (path) => {
    if (ended) loaded.push(path);
    return path === "/v1/chats"
      ? test.server.map((id) => ({ id, title: id, updated_at: "2026-12-04T10:00:00Z" }))
      : { messages: [] };
  };
  let finish;
  const streaming = new Promise((resolve) => (finish = resolve));
  page.streamChat = async (body, onEvent) => {
    onEvent("chat", { chat_id: test.opened, title: test.opened });
    onEvent("delta", { text: "first part" });
    await streaming;
    onEvent("delta", { text: " last part" });
  };
  // Counts how often the last part is drawn: never after the user has left the chat
  let drawn = 0;
  const messageNode = page.messageNode;
  page.messageNode = (message) => {
    if (message.role === "assistant" && message.text.endsWith("last part")) drawn += 1;
    return messageNode(message);
  };
  run('el.input.value = "hello"');
  const sending = run("sendMessage()");
  await run("(async () => {" + test.action + "})()");
  ended = true;
  finish();
  await sending;
  console.log(JSON.stringify({
    next: run("currentId"),
    list: run("chats.map((c) => c.id).sort()"),
    loaded,
    drawn: drawn > 0,
    busy: run("busy"),
  }));
}

main();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
@pytest.mark.parametrize(
    ("guest", "start", "opened", "action", "server", "next_chat", "listed", "loaded"),
    [
        # The user stays: the answer's chat stays open (with the saved answer), a new chat gets
        # its id
        (False, "A", "A", "", ["A", "B"], "A", ["A", "B"], ["/v1/chats/A"]),
        (False, None, "N", "", ["A", "B", "N"], "N", ["A", "B", "N"], ["/v1/chats/N"]),
        # The user leaves during the answer: the next message goes where the user is. A user's
        # list comes from the server again
        (False, "A", "A", 'await openChat("B");', ["A", "B"], "B", ["A", "B"], ["/v1/chats"]),
        (False, "A", "A", "startNewChat();", ["A", "B"], None, ["A", "B"], ["/v1/chats"]),
        (True, "A", "A", 'openChat("B");', ["A", "B"], "B", ["A", "B"], []),
        # A chat deleted during its answer does not come back to the list
        (False, "A", "A", 'await deleteChat("A");', ["B"], None, ["B"], ["/v1/chats"]),
        (False, "A", "A", "clearAllChats();", [], None, [], ["/v1/chats"]),
        (True, "A", "A", 'await deleteChat("A");', ["A", "B"], None, ["B"], []),
        # Back in the answer's chat before it ends: that chat opens again with the saved answer
        (
            False,
            "A",
            "A",
            'await openChat("B"); await openChat("A");',
            ["A", "B"],
            "A",
            ["A", "B"],
            ["/v1/chats", "/v1/chats/A"],
        ),
    ],
)
def test_a_streaming_answer_never_moves_the_page_to_another_chat(
    guest, start, opened, action, server, next_chat, listed, loaded
):
    case = {"guest": guest, "start": start, "opened": opened, "action": action, "server": server}
    found = subprocess.run(
        ["node", "-", str(ui.STATIC / "app.js"), json.dumps(case)],
        input=STREAM_SWITCH_JS,
        capture_output=True,
        text=True,
        check=True,
    )
    result = json.loads(found.stdout.strip().splitlines()[-1])
    # The end of the answer is drawn only when the user stayed in its chat
    stayed = action == ""
    expected = {"next": next_chat, "list": listed, "loaded": loaded, "drawn": stayed, "busy": False}
    assert result == expected
