# Paper Collector Skill

학회 논문을 자동으로 수집하고 키워드로 필터링하여 분석 리포트를 생성하는 Claude Skill입니다.

## 주요 기능

- 📚 **자동 논문 수집**: DBLP 및 USENIX 웹사이트에서 학회 논문 자동 수집
- 📝 **초록 자동 수집**: Semantic Scholar, arXiv, Crossref, USENIX를 통한 초록 자동 획득
- 🔍 **스마트 필터링**: 제목과 초록 기반 키워드 매칭 + 초록 없는 논문도 제목으로 분석
- 📊 **양/영문 리포트**: 영문 분석 리포트 및 한글 번역본 자동 생성
- 💾 **개별 파일 저장**: 각 논문을 JSON 파일로 저장하여 재사용 가능
- ⚡ **병렬 처리**: 멀티스레드를 통한 빠른 초록 수집
- 🎯 **높은 커버리지**: 초록이 없는 논문도 제목 기반으로 분석하여 누락 최소화

## 사용 방법

Claude에게 다음과 같이 요청하세요:

```
"SIGMOD 2024에서 transaction과 NVRAM 관련 논문을 찾아줘"
"VLDB 2023 논문 중에서 query optimization 관련된 걸 요약해줘"
"OSDI 2023에서 vector db, graph index 관련 논문 찾아줘"
"FAST 2024에서 FPGA 관련 논문 있어?"
```

Claude가 자동으로:
1. 해당 학회의 모든 논문을 수집합니다
2. 초록을 여러 소스에서 가져옵니다 (USENIX 학회의 경우 98-100% 커버리지)
3. 키워드와 관련된 논문을 필터링합니다
4. 각 논문의 관련성을 분석합니다
5. 영문 및 한글 Markdown 리포트를 생성합니다

## 설치

### 필수 패키지

```bash
pip install -r requirements.txt
```

또는 개별 설치:

```bash
pip install requests beautifulsoup4
```

### Python 버전
- Python 3.6 이상 필요

## 지원 학회

### 데이터베이스
- **SIGMOD** - ACM SIGMOD Conference
- **VLDB** - Very Large Data Bases
- **ICDE** - IEEE International Conference on Data Engineering

### 스토리지 & 시스템 (USENIX)
- **OSDI** - Operating Systems Design & Implementation
- **FAST** - File and Storage Technologies
- **NSDI** - Networked Systems Design & Implementation
- **ATC** - USENIX Annual Technical Conference

### HPC & 슈퍼컴퓨팅
- **SC** - Supercomputing Conference
- **ISC** - International Supercomputing Conference

### 기타 시스템
- **SOSP** - Symposium on Operating Systems Principles (ACM)
- **EuroSys** - European Conference on Computer Systems
- **ASPLOS** - Architectural Support for Programming Languages and Operating Systems

### 아키텍처
- **MICRO** - IEEE/ACM International Symposium on Microarchitecture

### 저널 (Journals)
- **TOS** - ACM Transactions on Storage
- **TPDS** - IEEE Transactions on Parallel and Distributed Systems

> **Note**: USENIX 학회(OSDI, FAST, NSDI, ATC)는 USENIX 웹사이트에서 직접 논문과 초록을 가져와 100% 초록 커버리지를 제공합니다.

## 출력 파일 구조

```
<conference>_<year>/
├── papers.json                          # 전체 논문 리스트 (재사용 가능)
└── YYYYMMDD_HHMMSS/                     # 타임스탬프 기반 세션 디렉토리
    ├── papers/                          # 초록이 있는 논문들
    │   ├── 001_paper_title.json
    │   ├── 002_paper_title.json
    │   └── ...
    ├── papers_wo_abstract/              # 초록이 없는 논문들
    │   └── ...
    ├── filtered_papers/                 # 키워드 필터링된 논문들
    │   └── ...
    ├── filtered_results.json            # 필터링 결과 요약
    ├── report.md                        # 영문 분석 리포트
    └── report_ko.md                     # 한글 분석 리포트
```

## 스크립트 사용법

### 1. 논문 수집 (`fetch_papers.py`)

```bash
# 기본 사용 (JSON 출력)
python3 fetch_papers.py <conference> <year>

# 파일로 저장
python3 fetch_papers.py <conference> <year> --save-files

# 스레드 개수 지정 (기본: 8)
python3 fetch_papers.py sigmod 2024 --save-files --threads 16
```

**예시**:
```bash
# VLDB 2023 논문 수집 (8 스레드)
python3 fetch_papers.py vldb 2023 --save-files

# OSDI 2023 논문 수집 (USENIX 웹사이트에서 직접)
python3 fetch_papers.py osdi 2023 --save-files --threads 16
```

**출력**:
```
OSDI is a USENIX conference - fetching papers from USENIX website...
Found 56 paper articles
Fetched 56 papers from USENIX website
USENIX website: 55/56 abstracts found

Final: 55/56 papers with abstracts (98%)

✓ Session directory: ./osdi_2023/20251120_143907
✓ Papers directory: ./osdi_2023/20251120_143907/papers
```

### 2. 논문 필터링 (`filter_papers.py`)

```bash
# 자동으로 최신 세션 사용
python3 filter_papers.py <conference> <year> <keyword1> [keyword2] ...

# 특정 세션 디렉토리 지정
python3 filter_papers.py <conference> <year> <keyword1> --session <session_dir>
```

**예시**:
```bash
# VLDB 2023에서 "vector db", "graph index" 관련 논문 필터링
python3 filter_papers.py vldb 2023 "vector db" "graph index" "vector quantization"

# 특정 세션 지정
python3 filter_papers.py vldb 2023 "transaction" --session vldb_2023/20251119_033000
```

**출력**:
```
Total papers WITH abstracts analyzed: 50
Total papers WITHOUT abstracts (title-only): 101
Highly relevant: 2
Moderately relevant: 9
Title-only matches: 5

================================================================================
HIGHLY RELEVANT PAPERS:
================================================================================

1. VBASE: Unifying Online Vector Similarity Search and Relational Queries
   Authors: Qianxi Zhang, Shuotao Xu, ...
   Matched categories: vector db
   Matched terms: vector (title), similarity search (title)

2. Detecting Transactional Bugs via Graph-Based Oracle Construction
   Authors: Zu-Ming Jiang, Si Liu, ...
   Matched categories: graph index
   Matched terms: graph (title)

================================================================================
TITLE-ONLY MATCHES (papers without abstracts):
================================================================================

1. Temporal Graph Generative Models: An empirical study.
   Authors: Houssem Eddine Souid, Lucas Ody, ...
   Matched categories: graph index
   Matched terms: graph (title)
   Note: No abstract available - matched based on title only

...
```

## 워크플로우

### Claude를 통한 자동 워크플로우

1. **논문 수집**:
   - USENIX 학회 → USENIX 웹사이트에서 직접 수집 (100% 초록)
   - 기타 학회 → DBLP에서 수집 후 여러 소스에서 초록 수집

2. **필터링**:
   - Python 스크립트로 빠른 1차 필터링
   - Claude가 필터링된 논문을 상세 분석

3. **리포트 생성**:
   - 영문 리포트 작성 (`report.md`)
   - 한글 번역본 생성 (`report_ko.md`)

### 수동 사용 (스크립트)

```bash
# 1. 논문 수집
python3 fetch_papers.py osdi 2023 --save-files --threads 8

# 2. 필터링
python3 filter_papers.py osdi 2023 "vector db" "graph index" fpga

# 3. 결과 확인
cat osdi_2023/20251120_143907/filtered_results.json

# 4. 개별 논문 확인
ls osdi_2023/20251120_143907/filtered_papers/
```

## 초록 수집 방법

### USENIX 학회 (OSDI, FAST, NSDI, ATC)
- USENIX 웹사이트에서 직접 파싱
- 일반적으로 **98-100% 초록 커버리지**
- DBLP 사용하지 않음

### 기타 학회 (SIGMOD, VLDB, SC 등)
1. **Semantic Scholar API** (우선)
2. **arXiv API** (대안)
3. **Crossref API** (DOI 있는 경우)

일반적으로 70-90% 초록 커버리지 달성

## 예시 리포트

생성된 리포트 (`report.md`, `report_ko.md`)에는 다음 내용이 포함됩니다:

```markdown
# Papers from OSDI 2023

**Keywords**: vector db, graph index, vector quantization, fpga
**Total papers analyzed**: 55
**Highly relevant papers**: 2
**Moderately relevant papers**: 19

---

## Highly Relevant Papers

### 1. [VBASE: Unifying Online Vector Similarity Search and Relational Queries](...)

**Authors**: Qianxi Zhang, Shuotao Xu, ...

**Matched Keywords**: vector db

**Why Relevant**:
- Directly addresses vector similarity search integration with relational databases
- Introduces "relaxed monotonicity" concept for high-dimensional vector indices
- Achieves up to 3 orders of magnitude performance improvement

**Summary**:
VBASE efficiently supports complex queries combining approximate similarity
search and relational operators. [상세 요약...]

**Impact**: This paper addresses one of the most important challenges in
vector database systems...

---
```

## 고급 기능

### 초록이 없는 논문 처리

필터링 스크립트는 초록이 없는 논문도 자동으로 분석합니다:

- `papers/` - 초록이 있는 논문 → 제목 + 초록으로 분석
- `papers_wo_abstract/` - 초록이 없는 논문 → **제목만으로 분석**

**제목 기반 분석의 장점**:
- 초록 커버리지가 낮은 학회에서도 높은 탐지율
- 워크샵 논문, 에디토리얼 등 초록이 없는 논문도 누락하지 않음
- EuroSys 2024 예시: 33% 초록 커버리지 → 제목 분석으로 5개 추가 논문 발견

**제목 매칭의 신뢰도**:
- 제목에 명확한 키워드가 있는 경우 (예: "Graph Neural Networks") → 높은 신뢰도
- 제목이 모호한 경우 → 낮은 신뢰도, 수동 확인 권장
- 초록이 있는 논문보다 우선순위가 낮게 분류됨

### 세션 기반 구조

각 실행마다 타임스탬프 기반 세션 디렉토리 생성:
```
vldb_2023/
├── papers.json                    # 재사용 가능한 전체 리스트
├── 20251119_033000/              # 첫 번째 세션
│   ├── papers/
│   ├── filtered_papers/
│   └── report.md
└── 20251119_153000/              # 두 번째 세션 (다른 키워드)
    ├── papers/
    ├── filtered_papers/
    └── report.md
```

### 병렬 초록 수집

```bash
# 16개 스레드로 빠른 수집 (500개 논문 기준 3-5분)
python3 fetch_papers.py vldb 2023 --save-files --threads 16
```

## 문제 해결

### DBLP에서 논문을 찾을 수 없는 경우

일부 최신 학회는 DBLP에 아직 등록되지 않을 수 있습니다:
- USENIX 학회는 USENIX 웹사이트에서 직접 가져옵니다
- 다른 학회는 DBLP 업데이트를 기다려야 합니다

### 초록 커버리지가 낮은 경우

- USENIX 학회 사용 시 98-100% 커버리지
- 워크샵 논문은 초록이 없는 경우가 많습니다 (93%)
- 저널 논문도 초록이 없을 수 있습니다 (63%)

### 속도 개선

```bash
# 스레드 수 증가
python3 fetch_papers.py vldb 2023 --save-files --threads 32

# 또는 필터링만 사용 (Claude 분석 생략)
python3 filter_papers.py vldb 2023 "keyword"
```

## 기여하기

이슈나 PR을 환영합니다!

- 새로운 학회 지원 추가
- 초록 수집 소스 추가
- 필터링 알고리즘 개선
- 리포트 템플릿 개선

## 라이선스

MIT License

## 개발자

Developed as a Claude Code skill for academic paper research.

## 변경 이력

### v1.2 (2024-11-20)
- **제목 기반 분석**: 초록이 없는 논문도 제목만으로 분석하여 누락 최소화
- 필터링 결과에 title-only matches 카테고리 추가
- 낮은 초록 커버리지 학회에서도 높은 탐지율 달성

### v1.1 (2024-11-20)
- USENIX 학회 직접 수집 기능 추가
- 초록 커버리지 대폭 개선 (USENIX: 98-100%)
- 한글 리포트 자동 생성
- 세션 기반 디렉토리 구조

### v1.0 (초기 버전)
- DBLP 기반 논문 수집
- 기본 필터링 기능
- 영문 리포트 생성
