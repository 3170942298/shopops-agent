from pathlib import Path
import argparse

import pdfplumber


def inspect_pdf(pdf_path: Path) -> None:
    with pdfplumber.open(pdf_path)as pdf:
    # TODO: 用 with 和 pdfplumber.open() 打开 PDF。
        for page in pdf.pages:
            print(f"\n第{page.page_number}页")

            text = page.extract_text()
            if not text:
                print ("本页未识别到文字")
            else:
                print(text)
            tables = page.extract_tables()
            if not tables:
                print("本页未识别到表格")
            for table_number,table in enumerate(tables,start=1):
                print(f"表{table_number}")
                for row in table:
                    print(row)

                


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf_path",type=Path)
    pdf_path = parser.parse_args().pdf_path

    
    if not pdf_path.is_file():
        parser.error(f"路径未指向有效文件:{pdf_path}")

    inspect_pdf(pdf_path)


if __name__ == "__main__":
    main()
