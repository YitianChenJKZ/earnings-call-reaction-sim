from core.document import extract_document, topic_chunks


def test_txt_extract():
    blob = ("Prepared remarks. " * 20 + "Revenue was $39 billion this quarter.").encode()
    text = extract_document("remarks.txt", blob)
    assert "39 billion" in text


def test_topic_chunks_merge():
    blob = "\n\n".join([f"Paragraph {i} " + ("word " * 40) for i in range(6)])
    chunks = topic_chunks(blob, target=200, max_chunks=12)
    assert 2 <= len(chunks) <= 6
    assert "Paragraph 0" in chunks[0]
