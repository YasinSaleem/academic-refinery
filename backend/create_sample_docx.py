from docx import Document


def create_sample(path: str = "sample.docx"):
    doc = Document()
    doc.add_paragraph("Title: Sample Document")
    p = doc.add_paragraph()
    r = p.add_run("This is the first paragraph. ")
    r.bold = True
    p.add_run("This part is normal.")
    doc.add_paragraph("Second paragraph, italic.").runs[0].italic = True
    doc.save(path)


if __name__ == "__main__":
    create_sample()
    print("Created sample.docx in the backend directory")
