import pytest

from app.storage.local import LocalStorage
from tests.integration.helpers import claim_payload, create_claim

CLAIMS = "/api/v1/claims"
PDF = b"%PDF-1.4 test"


@pytest.fixture
def setup(client, login, seeded):
    headers = login()
    claim = create_claim(client, headers, claim_payload(seeded))

    def upload(data=PDF, mime="application/pdf", name="invoice.pdf", doc_type="REPAIR_INVOICE", auth=headers):
        return client.post(
            f"{CLAIMS}/{claim['id']}/documents",
            data={"doc_type": doc_type},
            files={"file": (name, data, mime)},
            headers=auth,
        )

    return headers, claim, upload


def test_upload_and_authorised_download(client, login, setup):
    headers, _, upload = setup
    response = upload(name="..\\..\\evil/my bill.pdf")
    assert response.status_code == 201, response.text
    document = response.json()
    assert document["original_filename"] == "my bill.pdf"
    assert "storage_key" not in document and "sha256" not in document
    url = f"/api/v1/documents/{document['id']}/file"

    for auth in (headers, login("arjun@demo.in")):
        file = client.get(url, headers=auth)
        assert file.content == PDF
        assert file.headers["content-type"] == "application/pdf"
        assert file.headers["x-content-type-options"] == "nosniff"

    other = client.get(url, headers=login("rahul@demo.in"))
    assert other.status_code == 404 and other.json()["error"]["code"] == "DOCUMENT_NOT_FOUND"
    assert client.get(url).status_code == 401
    assert client.get("/api/v1/documents/999/file", headers=headers).status_code == 404


@pytest.mark.parametrize(
    ("data", "mime"),
    [(b"hello", "text/plain"), (b"<script>", "application/pdf"), (PDF, "image/png")],
)
def test_rejects_wrong_types(setup, data, mime):
    response = setup[2](data=data, mime=mime)
    assert response.status_code == 415
    assert response.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


@pytest.mark.parametrize(
    ("data", "mime"),
    [(b"\xff\xd8\xff\xe0 jpeg", "image/jpeg"), (b"\x89PNG\r\n\x1a\n png", "image/png")],
)
def test_accepts_images(setup, data, mime):
    assert setup[2](data=data, mime=mime).status_code == 201


def test_rejects_oversize(setup):
    response = setup[2](data=PDF + b"0" * (1024 * 1024))
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_upload_rules(client, login, setup):
    headers, claim, upload = setup
    assert upload(auth=login("rahul@demo.in")).status_code == 404
    assert upload(auth=login("arjun@demo.in")).status_code == 403
    assert upload(doc_type="SELFIE").status_code == 422
    for _ in range(20):
        assert upload().status_code == 201
    assert upload().status_code == 422


def test_no_uploads_once_under_review(client, setup):
    headers, claim, upload = setup
    upload()
    upload(doc_type="DRIVING_LICENCE")
    client.post(f"{CLAIMS}/{claim['id']}/submit", headers=headers)
    assert upload().json()["error"]["code"] == "CLAIM_NOT_EDITABLE"


def test_storage_keys_cannot_escape(tmp_path):
    with pytest.raises(ValueError):
        LocalStorage(tmp_path).load("../.env")
