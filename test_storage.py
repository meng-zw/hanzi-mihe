from storage import Storage


def test_create_and_get_session(tmp_path):
    storage = Storage(tmp_path)
    session = storage.create_session()
    assert session["id"]
    assert session["messages"] == []
    fetched = storage.get_session(session["id"])
    assert fetched["id"] == session["id"]


def test_append_message(tmp_path):
    storage = Storage(tmp_path)
    session = storage.create_session()
    storage.append_message(session["id"], "user", "你好")
    fetched = storage.get_session(session["id"])
    assert fetched["messages"] == [{"role": "user", "content": "你好"}]


def test_list_sessions(tmp_path):
    storage = Storage(tmp_path)
    a = storage.create_session()
    b = storage.create_session()
    listed = storage.list_sessions()
    ids = {s["id"] for s in listed}
    assert ids == {a["id"], b["id"]}
    assert all("messages" not in s for s in listed)


def test_delete_session(tmp_path):
    storage = Storage(tmp_path)
    session = storage.create_session()
    assert storage.delete_session(session["id"]) is True
    assert storage.get_session(session["id"]) is None
    assert storage.delete_session("nope") is False
