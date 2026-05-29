import fitz  # PyMuPDF
import os
import argparse

def batch_pdf_to_txt(target_dir):
    # 1. 대상 디렉토리 유효성 확인
    if not os.path.isdir(target_dir):
        print(f"오류: '{target_dir}'은(는) 유효한 디렉토리가 아닙니다.")
        return

    # 2. 결과물을 저장할 'txt' 폴더 생성
    output_dir = os.path.join(target_dir, "txt")
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        print(f"알림: 저장 폴더 생성 완료 -> {output_dir}")

    # 3. 폴더 내 파일 탐색
    files = [f for f in os.listdir(target_dir) if f.lower().endswith('.pdf')]
    
    if not files:
        print("알림: 해당 폴더에 PDF 파일이 없습니다.")
        return

    print(f"총 {len(files)}개의 PDF 파일을 찾았습니다. 변환을 시작합니다.")

    for filename in files:
        pdf_path = os.path.join(target_dir, filename)
        # 확장자를 제외한 파일명 추출
        base_name = os.path.splitext(filename)[0]
        txt_path = os.path.join(output_dir, f"{base_name}.txt")

        try:
            # PDF 열기
            doc = fitz.open(pdf_path)
            full_text = ""

            # 모든 페이지의 텍스트 추출
            for page in doc:
                full_text += page.get_text()

            # 텍스트 파일로 저장
            with open(txt_path, "w", encoding="utf-8") as f:
                f.write(full_text)
            
            doc.close()
            print(f"성공: {filename} -> txt/{base_name}.txt")
        
        except Exception as e:
            print(f"실패: {filename} (오류 사유: {e})")

if __name__ == "__main__":
    # 커맨드라인 인자 설정
    parser = argparse.ArgumentParser(description="폴더 내 PDF 파일을 TXT로 일괄 변환합니다.")
    parser.add_argument('--dir', type=str, required=True, help="PDF 파일들이 있는 폴더 경로")

    args = parser.parse_args()

    # 실행
    batch_pdf_to_txt(args.dir)