import pytest

from backend import accounts, database


def test_register_and_authenticate(client):
    accounts.init_accounts()
    user_id = accounts.register("A User", 21, "en", "User@Example.com", "a long test password")
    user = accounts.authenticate("user@example.com", "a long test password")
    assert user["id"] == user_id
    assert accounts.authenticate("user@example.com", "wrong password") is None
    with database.connection() as db:
        stored = db.execute("SELECT password_hash FROM users WHERE id = ?", (user_id,)).fetchone()[0]
    assert stored != "a long test password"
    with pytest.raises(ValueError):
        accounts.register("Another", 21, "en", "USER@example.com", "a long test password")


@pytest.mark.parametrize("name,age,language,email,password", [
    ("", 21, "en", "a@example.com", "a long test password"),
    ("A", True, "en", "a@example.com", "a long test password"),
    ("A", 21, [], "a@example.com", "a long test password"),
    ("A", 21, "en", "invalid", "a long test password"),
    ("A", 21, "en", "a@example.com", "short"),
])
def test_invalid_accounts(client, name, age, language, email, password):
    accounts.init_accounts()
    with pytest.raises(ValueError):
        accounts.register(name, age, language, email, password)


def test_activity_isolation_and_scoped_delete(client):
    accounts.init_accounts()
    first = accounts.register("First", 21, "en", "first@example.com", "a long test password")
    second = accounts.register("Second", 22, "kn", "second@example.com", "another test password")
    accounts.save_activity(first, "quiz", {"score": 4})
    accounts.save_activity(second, "quiz", {"score": 2})
    assert [row["payload"]["score"] for row in accounts.list_activity(first)] == [4]
    assert [row["payload"]["score"] for row in accounts.list_activity(second)] == [2]
    accounts.clear_activity(first)
    assert accounts.list_activity(first) == []
    assert accounts.list_activity(second)[0]["payload"]["score"] == 2
