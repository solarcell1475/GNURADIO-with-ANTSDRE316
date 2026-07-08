#!/usr/bin/env python3
"""
Extract text from PDFs in the manual directory and save to rag_corpus/docs
"""

import os
from pathlib import Path
import pypdf

def extract_text_from_pdf(pdf_path):
    print(f"Extracting from {pdf_path}...")
    try:
        reader = pypdf.PdfReader(pdf_path)
        text = []
        for page in reader.pages:
            text.append(page.extract_text())
        return "\n".join(text)
    except Exception as e:
        print(f"Error extracting {pdf_path}: {e}")
        return ""

def main():
    project_root = Path(__file__).resolve().parent.parent
    manual_dir = Path(
        os.environ.get("ANTSDR_MANUAL_DIR", project_root.parent / "开发手册")
    )
    output_dir = project_root / "rag_corpus" / "docs"
    output_dir.mkdir(parents=True, exist_ok=True)

    for pdf_file in manual_dir.glob("**/*.pdf"):
        print(f"Processing {pdf_file.name}...")
        text = extract_text_from_pdf(pdf_file)
        if text:
            # Create a safe filename
            safe_name = pdf_file.stem.replace(" ", "_").replace("-", "_") + ".txt"
            output_path = output_dir / safe_name
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(f"Source: {pdf_file.name}\n\n")
                f.write(text)
            print(f"Saved to {output_path}")

    # Also handle the GPS text file
    gps_txt = manual_dir / "GPS/GPS说明.txt"
    if gps_txt.exists():
        try:
            with open(gps_txt, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            out_path = output_dir / "GPS_Description.txt"
            with open(out_path, 'w', encoding='utf-8') as f:
                f.write(f"Source: GPS说明.txt\n\n{content}")
            print(f"Copied GPS txt to {out_path}")
        except Exception as e:
            print(f"Error reading GPS txt: {e}")

if __name__ == "__main__":
    main()


