from sqlalchemy.orm import Session

from app.models import Document, User, UserRole
from app.services.agent_tools import ToolContext, execute_tool, tool_definitions
from tests.fakes import FakeEmbedder
from tests.helpers import add_document, make_user


def ctx(db: Session, user: User, embedder: FakeEmbedder) -> ToolContext:
    return ToolContext(db=db, user=user, embedder=embedder)


def names(user: User) -> set[str]:
    return {tool["name"] for tool in tool_definitions(user)}


def test_regular_users_are_not_offered_admin_tools(db: Session):
    admin = make_user(db, "admin@example.com", UserRole.ADMIN)
    user = make_user(db, "ana@example.com")

    assert names(user) == {"search_documents", "list_documents"}
    assert names(admin) == {"search_documents", "list_documents", "delete_document"}


def test_tool_definitions_have_name_description_and_schema(db: Session):
    for tool in tool_definitions(make_user(db, "a@example.com", UserRole.ADMIN)):
        assert tool["description"]
        assert tool["input_schema"]["type"] == "object"
        assert tool["input_schema"]["additionalProperties"] is False


def test_search_documents_only_returns_the_users_own_documents(
    db: Session, fake_embedder: FakeEmbedder, user: User
):
    other = make_user(db, "otra@example.com")
    add_document(db, fake_embedder, other, "ajeno.txt", ["la clave secreta es 1234"])
    add_document(db, fake_embedder, user, "mio.txt", ["receta de paella valenciana"])

    result = execute_tool(
        "search_documents", {"query": "la clave secreta es 1234"}, ctx(db, user, fake_embedder)
    )

    assert result.ok
    assert "mio.txt" in result.content
    assert "ajeno.txt" not in result.content
    assert "1234" not in result.content


def test_list_documents_only_lists_own_documents(
    db: Session, fake_embedder: FakeEmbedder, user: User
):
    other = make_user(db, "otra@example.com")
    add_document(db, fake_embedder, other, "ajeno.txt", ["x"])
    add_document(db, fake_embedder, user, "mio.txt", ["y"])

    result = execute_tool("list_documents", {}, ctx(db, user, fake_embedder))

    assert "mio.txt" in result.content
    assert "ajeno.txt" not in result.content


def test_delete_document_is_denied_for_regular_users_even_if_the_model_asks(
    db: Session, fake_embedder: FakeEmbedder, user: User
):
    victim = add_document(db, fake_embedder, user, "importante.txt", ["datos"])

    result = execute_tool(
        "delete_document", {"document_id": victim.id}, ctx(db, user, fake_embedder)
    )

    assert not result.ok
    assert "permiso" in result.content.lower()
    assert db.get(Document, victim.id) is not None


def test_admin_can_delete_any_document(db: Session, fake_embedder: FakeEmbedder):
    admin = make_user(db, "admin@example.com", UserRole.ADMIN)
    other = make_user(db, "otra@example.com")
    victim = add_document(db, fake_embedder, other, "ajeno.txt", ["datos"])
    victim_id = victim.id

    result = execute_tool(
        "delete_document", {"document_id": victim_id}, ctx(db, admin, fake_embedder)
    )

    assert result.ok
    db.expire_all()
    assert db.get(Document, victim_id) is None


def test_delete_unknown_document_is_a_tool_error_not_a_crash(
    db: Session, fake_embedder: FakeEmbedder
):
    admin = make_user(db, "admin@example.com", UserRole.ADMIN)

    result = execute_tool("delete_document", {"document_id": 999999}, ctx(db, admin, fake_embedder))

    assert not result.ok


def test_unknown_tool_and_invalid_arguments_return_errors(
    db: Session, fake_embedder: FakeEmbedder, user: User
):
    context = ctx(db, user, fake_embedder)

    assert not execute_tool("formatear_disco", {}, context).ok
    assert not execute_tool("search_documents", {"query": ""}, context).ok
    assert not execute_tool("search_documents", {"query": "x", "k": 999}, context).ok
    assert not execute_tool(
        "search_documents", {"query": "x", "user_id": 1}, context
    ).ok  # campo extra
    assert not execute_tool("list_documents", {"owner": "otro"}, context).ok
