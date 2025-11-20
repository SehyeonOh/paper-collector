---
name: paper-collector
description: Collect papers from academic conferences by year and filter them using keywords. Use when the user wants to find papers from specific conferences (SIGMOD, VLDB, ICDE, OSDI, FAST, ASPLOS, SC, MICRO, etc.) that match certain keywords or topics.
allowed-tools:
  - Bash
  - Read
  - Write
  - WebFetch
---

# Paper Collector Skill

This skill helps collect academic papers from database, systems, and HPC conferences and filter them based on user-provided keywords.

## When to Use This Skill

Use this skill when the user:
- Wants to find papers from a specific conference and year
- Needs to filter papers by keywords or research topics
- Wants a summary of relevant papers
- Asks for paper recommendations from conferences like:
  - **Database**: SIGMOD, VLDB, ICDE
  - **Storage & Systems (USENIX)**: OSDI, FAST, NSDI, ATC
  - **HPC/Supercomputing**: SC, ISC
  - **Systems**: SOSP, EuroSys, ASPLOS
  - **Architecture**: MICRO
  - **Journals**: TOS, TPDS

## Workflow

### Step 1: Understand User Requirements
Ask the user for:
1. **Conference name** (e.g., "SIGMOD", "VLDB", "SC")
2. **Year** (e.g., 2024)
3. **Keywords** to filter (e.g., ["transaction", "NVRAM", "persistent memory"])

### Step 2: Fetch Papers and Abstracts
Run the fetch script with `--save-files` to download papers and save them as individual files:

```bash
python3 .claude/skills/paper-collector/fetch_papers.py <conference> <year> --save-files [--threads 8]
```

**USENIX Conferences (OSDI, FAST, NSDI, ATC)**:
- Fetched directly from USENIX website (not DBLP)
- **98-100% abstract coverage** (much higher than other conferences)
- Full text available for most papers

**Other Conferences**:
- Fetched from DBLP
- Abstracts retrieved from Semantic Scholar, arXiv, Crossref
- Typically 11-45% abstract coverage

**Directory Structure Created**:
```
<conference>_<year>/
├── papers.json                          # Complete papers list (for reuse)
└── YYYYMMDD_HHMMSS/                     # Timestamp-based session
    ├── papers/                          # Papers WITH abstracts
    │   ├── 004_paper_title.json
    │   ├── 010_paper_title.json
    │   └── ...
    └── papers_wo_abstract/              # Papers WITHOUT abstracts
        ├── 001_workshop_paper.json
        ├── 002_editorial.json
        └── ...
```

This will:
- Fetch all papers from DBLP
- **Fetch abstracts** from multiple sources (Semantic Scholar → arXiv → Crossref)
- Save each paper as a separate JSON file
- **Separate papers by abstract availability** (papers/ vs papers_wo_abstract/)
- Create timestamp-based session directory for organization
- Save complete papers list at conference root for reuse

Each paper file contains:
- title
- authors
- year
- venue
- url
- doi
- **abstract** (if available)

**Note**: With 8 threads, takes ~3-5 minutes for ~500 papers.

### Step 3: Find Session Directory
The fetch script outputs the session directory path. Use it for filtering:

```bash
# Output from Step 2:
# ✓ Session directory: vldb_2023/20251119_033000
# ✓ Papers directory: vldb_2023/20251119_033000/papers
```

Or list session directories:
```bash
ls <conference>_<year>/
```

### Step 4: Analyze Papers (Choose Your Approach)

**Ask the user** which approach they prefer:

#### **Method 1: Claude Direct Analysis** (Accurate, Slower)
Claude reads and analyzes each paper file individually:
1. **Read each JSON file** using the Read tool
2. **Analyze title AND abstract** for keyword relevance:
   - Check for direct keyword matches
   - Consider semantic similarity (e.g., "NVM" relates to "persistent memory")
   - Look for related concepts (e.g., "embedding" relates to "vector")
3. **Assign relevance score**: High / Medium / Low
   - **High**: Multiple keywords matched, or strong match in title, or clear relevance in abstract
   - **Medium**: Single keyword match or related concepts
   - **Low**: Weak or tangential relation

**Pros**: Most accurate, semantic understanding, context-aware
**Cons**: Takes longer for 500+ papers
**Best for**: Small sets (<100 papers) or when precision is critical

#### **Method 2: Script Filter + Claude Review** (Fast, Efficient)
Two-stage approach for large paper sets:

**Stage 1 - Quick Filtering** (Python script):
```bash
python3 .claude/skills/paper-collector/filter_papers.py <conference> <year> <keyword1> [keyword2] ... [--session DIR]
```
Example:
```bash
# Uses most recent session automatically
python3 .claude/skills/paper-collector/filter_papers.py vldb 2023 "vector db" "graph index" "vector quantization" fpga

# Or specify session directory explicitly
python3 .claude/skills/paper-collector/filter_papers.py vldb 2023 "vector db" --session vldb_2023/20251119_033000
```

**What it does**:
- Filters papers by keyword matching in title/abstract
- Outputs ~100-150 potentially relevant papers
- Takes ~10 seconds
- **Creates `filtered_papers/` directory** with copies of relevant papers
- Saves results to `<session_dir>/filtered_results.json`

**Directory structure after filtering**:
```
<conference>_<year>/
└── YYYYMMDD_HHMMSS/
    ├── papers/                          # Papers with abstracts
    ├── papers_wo_abstract/              # Papers without abstracts
    ├── filtered_papers/                 # Relevant papers only ✨
    │   ├── 004_similarity_search.json
    │   ├── 005_elpis.json
    │   └── ...
    └── filtered_results.json            # Summary
```

**Stage 2 - Claude Analysis** (Manual review):
- Claude reads ONLY the filtered papers
- Provides detailed analysis with abstracts
- Explains why each paper is relevant
- Much faster than analyzing all 500+ papers

**Pros**: Very fast, handles large datasets well
**Cons**: May miss papers with subtle relevance
**Best for**: Large sets (500+ papers) or when speed matters

### Step 5: Generate Summaries
For relevant papers (High or Medium relevance):
1. **Explain why it matches** each keyword (from title or abstract)
2. **Summarize the paper** based on the abstract
3. **Note the authors** (especially well-known researchers)
4. **Include abstract excerpt** showing the matched keywords in context

### Step 6: Create Report
Generate a Markdown report with:

**IMPORTANT**: The final report must be in **Korean**. Generate the English version first, then translate it to Korean.

```markdown
# Papers from <CONFERENCE> <YEAR>

**Keywords**: [keyword1, keyword2, ...]
**Total papers found**: X
**Relevant papers**: Y

---

## Highly Relevant Papers

### 1. [Paper Title](url)
**Authors**: Author1, Author2, et al.
**Matched Keywords**: keyword1, keyword3

**Why Relevant**:
- [Explanation of how it relates to keyword1]
- [Explanation of how it relates to keyword3]

**Summary**:
[Brief summary of what the paper likely contributes based on title and authors]

---

### 2. [Another Paper](url)
...

## Moderately Relevant Papers

[Similar format for medium-relevance papers]

---

## Statistics
- Total papers analyzed: X
- Highly relevant: Y
- Moderately relevant: Z
```

Save reports to the session directory:
- English: `<session_dir>/report.md`
- Korean: `<session_dir>/report_ko.md`

**Final directory structure**:
```
<conference>_<year>/
├── papers.json                          # Complete papers list (reusable)
└── YYYYMMDD_HHMMSS/                     # Session directory
    ├── papers/                          # Papers WITH abstracts
    │   ├── 004_paper.json
    │   └── ...
    ├── papers_wo_abstract/              # Papers WITHOUT abstracts
    │   ├── 001_workshop.json
    │   └── ...
    ├── filtered_papers/                 # Relevant papers only
    │   ├── 004_similarity.json
    │   └── ...
    ├── filtered_results.json            # Filtering summary
    ├── report.md                        # Final report (English) ✨
    └── report_ko.md                     # Final report (Korean) ✨
```

### Step 7: Translate Report to Korean

After generating the English report, **translate it to Korean**:

1. Read the English report
2. Translate all content to Korean while:
   - Keeping paper titles in English
   - Keeping author names in English
   - Keeping URLs and DOIs as-is
   - Translating all descriptions, summaries, and analysis to Korean
3. Save the Korean version to: `<session_dir>/report_ko.md`

**Translation Guidelines**:
- Use professional academic Korean
- Maintain technical terminology accuracy
- Keep markdown formatting intact
- Preserve all links and references

## Example Usage

**User**: "SIGMOD 2024에서 transaction과 NVRAM 관련 논문들을 찾아줘"

**Your Response**:
1. Run: `python3 .claude/skills/paper-collector/fetch_papers.py sigmod 2024 --save-files --threads 8`
2. Wait for papers to be fetched (shows progress, outputs session directory)
3. Note the session directory: `sigmod_2024/20251119_153000`
4. Run filter: `python3 .claude/skills/paper-collector/filter_papers.py sigmod 2024 "transaction" "nvram"`
5. Analyze filtered papers from `sigmod_2024/20251119_153000/filtered_papers/`
6. Generate reports:
   - English: `sigmod_2024/20251119_153000/report.md`
   - Korean: `sigmod_2024/20251119_153000/report_ko.md`
7. Show summary to user

## Tips

- **Use abstracts**: Abstracts provide much more context than titles alone. Many relevant papers may not have keywords in the title but clearly discuss them in the abstract.
- **Semantic matching**: "persistent memory", "NVM", "NVRAM", "PM" are related concepts
- **Broaden search**: Include variations and related terms (e.g., "vector database", "embedding", "similarity search")
- **Author expertise**: Recognize well-known researchers in the field
- **Abstract availability**: ~25% of papers may lack abstracts. Common reasons:
  - **Workshop papers** (93% missing) - typically don't have abstracts
  - **PhD workshop papers** (100% missing) - student papers often lack abstracts
  - **Journal papers** (63% missing from VLDB J.) - publishers may not provide abstracts to APIs
  - **Editorial/Front Matter** - non-research content
  - **Correction papers** - typically brief and don't need abstracts
  - These papers are automatically separated into `papers_wo_abstract/` directory
- **Focus on conference proceedings**: Conference papers (e.g., "Proc. VLDB Endow.") have excellent abstract coverage (~97%)
- **Be thorough**: Don't skip papers that might be relevant - read the abstract carefully

## Supported Conferences

### Database
| Conference | Full Name | Abstract Coverage |
|------------|-----------|-------------------|
| SIGMOD | ACM SIGMOD Conference | ~30-40% |
| VLDB | Very Large Data Bases | ~30-40% |
| ICDE | IEEE International Conference on Data Engineering | ~11-20% |

### Storage & Systems (USENIX)
| Conference | Full Name | Abstract Coverage |
|------------|-----------|-------------------|
| OSDI | Operating Systems Design & Implementation | **98-100%** ✅ |
| FAST | File and Storage Technologies | **98-100%** ✅ |
| NSDI | Networked Systems Design & Implementation | **98-100%** ✅ |
| ATC | USENIX Annual Technical Conference | **98-100%** ✅ |

### HPC & Supercomputing
| Conference | Full Name | Abstract Coverage |
|------------|-----------|-------------------|
| SC | Supercomputing Conference | ~27% |
| ISC | International Supercomputing Conference | ~20-30% |

### Systems & Architecture
| Conference | Full Name | Abstract Coverage |
|------------|-----------|-------------------|
| SOSP | Symposium on Operating Systems Principles (ACM) | ~30-40% |
| EuroSys | European Conference on Computer Systems | ~33% |
| ASPLOS | Architectural Support for Programming Languages and OS | ~45% |
| MICRO | IEEE/ACM International Symposium on Microarchitecture | ~30-40% |

### Journals
| Journal | Full Name | Abstract Coverage |
|---------|-----------|-------------------|
| TOS | ACM Transactions on Storage | ~20-30% |
| TPDS | IEEE Transactions on Parallel and Distributed Systems | ~20-30% |

**Note**: USENIX conferences (OSDI, FAST, NSDI, ATC) have exceptional abstract coverage because papers are fetched directly from USENIX website, not DBLP.

You can also support other conferences by using their DBLP venue names.
