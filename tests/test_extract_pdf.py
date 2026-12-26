"""PDF text extraction. Run with: python -m pytest"""
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from finderapp.extract import MAX_CHARS, extract_text


def make_pdf(path, pages, **encrypt):
    writer = PdfWriter()
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    for text in pages:
        page = writer.add_blank_page(width=600, height=800)
        if not text:
            continue
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
        )
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    if encrypt:
        writer.encrypt(**encrypt)
    writer.write(path)
    return path


def test_reads_every_page_in_order(tmp_path):
    text = extract_text(make_pdf(tmp_path / "a.pdf", ["invoice march", "total due"]))
    assert text.index("invoice march") < text.index("total due")


def test_pdf_without_text_gives_empty_string(tmp_path):
    assert extract_text(make_pdf(tmp_path / "scan.pdf", ["", ""])) == ""


def test_reads_aes_pdf_that_opens_without_a_password(tmp_path):
    path = make_pdf(tmp_path / "e.pdf", ["bank statement"], user_password="",
                    owner_password="owner", algorithm="AES-256")
    assert "bank statement" in extract_text(path)


def test_locked_and_broken_pdfs_give_empty_string(tmp_path):
    locked = make_pdf(tmp_path / "l.pdf", ["secret"], user_password="pw", algorithm="AES-256")
    broken = tmp_path / "b.pdf"
    broken.write_bytes(b"not a pdf")
    assert extract_text(locked) == ""
    assert extract_text(broken) == ""


def test_long_pdf_is_capped(tmp_path):
    assert len(extract_text(make_pdf(tmp_path / "x.pdf", ["word " * 900] * 4))) == MAX_CHARS
