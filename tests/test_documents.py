import io

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from backend.app.ingestion import extract
from test_day2 import client


def text_pdf():
    writer = PdfWriter()
    page = writer.add_blank_page(300,300)
    font = DictionaryObject({NameObject("/Type"):NameObject("/Font"),NameObject("/Subtype"):NameObject("/Type1"),
                             NameObject("/BaseFont"):NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"):DictionaryObject({NameObject("/F1"):font})})
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 10 100 Td (Blue observatory) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    target = io.BytesIO()
    writer.write(target)
    return target.getvalue()


@pytest.mark.parametrize("name,data,title,page", [
    ("Guide.md",b"# Arrival\nBlue observatory", "Arrival",None),
    ("Guide.txt",b"Blue observatory","Guide",None),
    ("Guide.pdf",text_pdf(),"Guide",1),
])
def test_extract_stable(name,data,title,page):
    key, chunks = extract(name,data)
    assert (key,chunks) == extract(name,data)
    assert chunks[0].document_id == key and chunks[0].page == page
    assert chunks[0].title == title and chunks[0].text == "Blue observatory"


@pytest.mark.parametrize("name,data", [("empty.txt",b" "),("file.exe",b"text"),("../file.txt",b"text"),
    ("bad.pdf",b"%PDF-invalid%%EOF"),("binary.md",b"\x00text"),("bad.txt",b"\xff")])
def test_reject_invalid(name,data):
    with pytest.raises(ValueError):
        extract(name,data)


def test_split_long_text():
    _, chunks = extract("long.txt",b"blue observatory "*180)
    assert len(chunks)>1 and max(len(c.text) for c in chunks)<=800
    assert len({c.section_id for c in chunks})==len(chunks)


def test_upload_remove_and_limit(client,monkeypatch):
    route = "/documents?filename=sample.txt"
    headers = {"Content-Type":"application/octet-stream"}
    monkeypatch.setattr(client.app.state,"upload_limit",20)
    assert client.post(route,content=b"x"*21,headers=headers).status_code==413
    assert client.post(route,content=b"").status_code==415
    for _ in range(2):
        response = client.post(route,content=b"blue observatory",headers=headers)
        assert response.status_code==201
    docs = client.get("/documents").json()["documents"]
    assert len(docs)==1 and docs[0]["chunk_count"]==1
    assert client.delete("/documents/"+docs[0]["document_id"]).status_code==200
    assert client.get("/documents").json()["documents"]==[]

@pytest.mark.parametrize("encrypted", [True,False])
def test_encrypted_or_blank_pdf_rejected(encrypted):
    writer = PdfWriter()
    writer.add_blank_page(200,200)
    if encrypted:
        writer.encrypt("example")
    data = io.BytesIO()
    writer.write(data)
    with pytest.raises(ValueError):
        extract("empty.pdf",data.getvalue())
