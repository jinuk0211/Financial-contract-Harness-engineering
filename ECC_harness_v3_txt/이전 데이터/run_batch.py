"""
보험 PDF 일괄 추출 + 전처리 스크립트
대상: 암보험 / 정기보험 / 종신보험 / 질병보험
출력:
  <카테고리>/extracted/<파일명>.txt
  <카테고리>/preprocessed/<파일명>.txt
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from extract_pdf import extract_pdf
from preprocess_pdf import preprocess_lines, normalize_whitespace

BASE_DIR = Path(__file__).parent
CATEGORIES = ["암보험", "정기보험", "종신보험", "질병보험"]


def process_pdf(pdf_path: Path, extracted_dir: Path, preprocessed_dir: Path) -> tuple[bool, str]:
    stem = pdf_path.stem
    extracted_path = extracted_dir / f"{stem}.txt"
    preprocessed_path = preprocessed_dir / f"{stem}.txt"

    try:
        extracted = extract_pdf(str(pdf_path))
        extracted_path.write_text(extracted, encoding="utf-8")

        preprocessed = normalize_whitespace(preprocess_lines(extracted))
        preprocessed_path.write_text(preprocessed, encoding="utf-8")

        orig = len(extracted)
        reduced = len(preprocessed)
        reduction = (1 - reduced / orig) * 100 if orig else 0
        return True, f"{orig:,}→{reduced:,}자 ({reduction:.0f}%↓)"
    except Exception as e:
        return False, str(e)


def main():
    total_ok = 0
    total_fail = 0
    grand_start = time.time()

    for category in CATEGORIES:
        src_dir = BASE_DIR / category
        if not src_dir.exists():
            print(f"[SKIP] {category} 폴더 없음")
            continue

        extracted_dir = src_dir / "extracted"
        preprocessed_dir = src_dir / "preprocessed"
        extracted_dir.mkdir(exist_ok=True)
        preprocessed_dir.mkdir(exist_ok=True)

        pdfs = sorted(src_dir.glob("*.pdf"))
        print(f"\n{'='*60}")
        print(f"  {category}  ({len(pdfs)}개 PDF)")
        print(f"  extracted   → {extracted_dir}")
        print(f"  preprocessed→ {preprocessed_dir}")
        print(f"{'='*60}")

        ok = fail = 0
        for i, pdf in enumerate(pdfs, 1):
            success, msg = process_pdf(pdf, extracted_dir, preprocessed_dir)
            status = "OK  " if success else "FAIL"
            print(f"  [{i:3d}/{len(pdfs)}] {status}  {pdf.name[:48]}  {msg}")
            if success:
                ok += 1
            else:
                fail += 1

        total_ok += ok
        total_fail += fail
        print(f"  → {category} 완료: 성공 {ok}, 실패 {fail}")

    elapsed = time.time() - grand_start
    print(f"\n{'='*60}")
    print(f"  전체 완료: 성공 {total_ok}, 실패 {total_fail}  ({elapsed:.0f}초)")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
