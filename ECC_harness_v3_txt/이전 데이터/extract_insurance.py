"""
보험 상품요약서 TXT 전처리 스크립트
- 노이즈 제거 (특수문자, 빈 줄, 중복 법적 고지 등)
- 취약점 분석에 필요한 핵심 섹션만 추출
- 출력: {원본파일명}_clean.txt
"""

import re
import sys
from pathlib import Path

# ──────────────────────────────────────────
# 1. 취약점 분석에 필요한 섹션 (KEEP)
# ──────────────────────────────────────────
KEEP_SECTIONS = [
    "보장개시일",
    "보험금 지급사유",
    "지급제한",
    "부지급",
    "면책",
    "보장제한",
    "삭감",
    "감액",
    "계약 전 알릴 의무",
    "알릴 의무",
    "계약의 무효",
    "취소",
    "해지",
    "사기",
    "고의",
    "보험금을 드리지 않",
    "보험금을 지급하지 않",
    "보험금이 지급되지 않",
    "암 보장개시",
    "보장개시",
    "갱신",
    "보험료 납입면제",
    "납입면제",
    "특이사항",
    "해약환급금",
    "보험금 삭감",
    "감액 지급",
    "1년 미만",
    "90일",
    "30일",
    "경과기간",
    "제외",
    "보장하지 않",
    "인수특약",
    "보장제한부",
]

# ──────────────────────────────────────────
# 2. 제거할 섹션 키워드 (SKIP)
# ──────────────────────────────────────────
SKIP_SECTIONS = [
    "보험료 산출기초",
    "적용이율",
    "적용위험률",
    "계약체결비용",
    "계약관리비용",
    "계약자 배당",
    "보험가격지수",
    "보장범위지수",
    "예금자보호",
    "건강등급",        # 할인 메커니즘 상세 설명 (길고 취약점 무관)
    "자동송금서비스",
    "자동증액서비스",
    "분쟁조정",
    "민원",
]

# 섹션 헤더 패턴 (◆, ◈, ■, 숫자+점 등)
SECTION_HEADER = re.compile(
    r'^[\s]*(◆|◈|■|▶|□|※|[Ⅰ-Ⅹ]|[IVX]+\.|\d+[\.\)】])\s*.+',
    re.MULTILINE
)


def clean_line(line: str) -> str:
    """줄 단위 노이즈 제거"""
    # \x01 (Word separator) → 공백으로 먼저 치환 후 제어문자 제거
    line = line.replace('\x01', ' ')
    line = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', ' ', line)
    # 연속 공백 정리
    line = re.sub(r'[ \t]{2,}', ' ', line)
    # 앞뒤 공백
    return line.strip()


def should_skip_section(header_text: str) -> bool:
    return any(kw in header_text for kw in SKIP_SECTIONS)


def is_noise_line(line: str) -> bool:
    """단독으로는 의미없는 노이즈 줄"""
    stripped = line.strip()
    if not stripped:
        return True
    # 페이지 번호 (단독 숫자)
    if re.fullmatch(r'[-–—]?\s*\d+\s*[-–—]?', stripped):
        return True
    # "약관을 참조하시기 바랍니다" 류 반복 면책문구
    if re.search(r'약관(을)?\s*(반드시\s*)?참조', stripped) and len(stripped) < 60:
        return True
    # 표 헤더만 있는 줄 (구분, 가입한도, 보험기간 등)
    if re.fullmatch(r'(구분|가입한도|보험기간|납입기간|납입주기|납입주기|경과기간|납입보험료|해약환급금|환급률)', stripped):
        return True
    return False


def extract_core(text: str) -> str:
    """핵심 섹션 추출 + 노이즈 제거"""
    lines = text.splitlines()
    result = []
    
    # 상태 머신: 현재 섹션이 KEEP인지 SKIP인지
    current_keep = True   # 섹션 헤더 전까지는 일단 포함
    buffer = []
    
    def flush_buffer():
        nonlocal buffer
        cleaned = [clean_line(l) for l in buffer]
        cleaned = [l for l in cleaned if not is_noise_line(l)]
        # 연속 빈 줄 최대 1개
        deduped = []
        prev_empty = False
        for l in cleaned:
            if l == '':
                if not prev_empty:
                    deduped.append('')
                prev_empty = True
            else:
                deduped.append(l)
                prev_empty = False
        if deduped:
            result.extend(deduped)
        buffer = []
    
    for line in lines:
        cl = clean_line(line)
        
        # 섹션 헤더 감지
        if SECTION_HEADER.match(cl):
            flush_buffer()
            if should_skip_section(cl):
                current_keep = False
            else:
                current_keep = True
        
        if current_keep:
            buffer.append(line)
    
    flush_buffer()
    
    # 후처리: 연속된 동일 줄 제거
    final = []
    prev = None
    for l in result:
        if l != prev or l == '':
            final.append(l)
        prev = l
    
    return '\n'.join(final)


def preprocess_raw(text: str) -> str:
    """파일 레벨 전처리: \u0001로 인한 줄 쪼개짐 복원"""
    text = text.replace('\u0001', ' ')
    text = re.sub(r'[ \t]{3,}', ' ', text)
    return text


def process_file(src: Path, dst_dir: Path):
    raw = src.read_text(encoding='utf-8', errors='replace')
    raw = preprocess_raw(raw)
    cleaned = extract_core(raw)
    
    out_path = dst_dir / (src.stem + '_clean.txt')
    out_path.write_text(cleaned, encoding='utf-8')
    
    orig_lines = len(raw.splitlines())
    clean_lines = len(cleaned.splitlines())
    reduction = (1 - clean_lines / orig_lines) * 100 if orig_lines else 0
    
    print(f"[OK] {src.name}")
    print(f"     {orig_lines}줄 → {clean_lines}줄  ({reduction:.1f}% 감소)")
    print(f"     저장: {out_path}")
    return out_path


if __name__ == '__main__':
    src_paths = sys.argv[1:] if len(sys.argv) > 1 else []
    
    if not src_paths:
        # 기본: uploads 폴더의 txt 파일 전부
        src_paths = list(Path('/mnt/user-data/uploads').glob('*.txt'))
    else:
        src_paths = [Path(p) for p in src_paths]
    
    dst_dir = Path('/mnt/user-data/outputs')
    dst_dir.mkdir(exist_ok=True)
    
    outputs = []
    for p in src_paths:
        try:
            out = process_file(p, dst_dir)
            outputs.append(out)
        except Exception as e:
            print(f"[ERR] {p.name}: {e}")
    
    print(f"\n완료: {len(outputs)}개 파일 처리됨")
