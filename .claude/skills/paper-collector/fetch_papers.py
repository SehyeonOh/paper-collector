#!/usr/bin/env python3
"""
Fetch papers from DBLP for a given conference and year
Usage: python fetch_papers.py <conference> <year>
Example: python fetch_papers.py sigmod 2024
"""

import sys
import json
import requests
import xml.etree.ElementTree as ET
from typing import List, Dict, Optional
import time
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock

# Import USENIX-specific fetcher
try:
    from fetch_usenix_abstracts import match_and_add_usenix_abstracts
    USENIX_SUPPORT = True
except ImportError:
    USENIX_SUPPORT = False
    print("Warning: USENIX abstract fetching not available (fetch_usenix_abstracts.py not found)", file=sys.stderr)


def fetch_abstract_from_semantic_scholar(title: str, authors: List[str]) -> tuple:
    """
    Fetch abstract from Semantic Scholar API
    Returns: (abstract, source) where source is 'semantic_scholar' or None
    """
    API_BASE = "https://api.semanticscholar.org/graph/v1/paper/search"

    # Clean title for search
    clean_title = title.replace(':', ' ').replace('-', ' ')

    params = {
        'query': clean_title,
        'fields': 'abstract,title',
        'limit': 5
    }

    try:
        response = requests.get(API_BASE, params=params, timeout=10)
        if response.status_code != 200:
            return (None, None)

        data = response.json()

        if 'data' not in data or not data['data']:
            return (None, None)

        # Find best match by title similarity
        for paper in data['data']:
            if paper.get('title') and paper.get('abstract'):
                # Simple similarity check
                if title.lower()[:50] in paper['title'].lower() or paper['title'].lower()[:50] in title.lower():
                    return (paper['abstract'], 'semantic_scholar')

        return (None, None)

    except Exception as e:
        return (None, None)


def fetch_abstract_from_arxiv(title: str) -> tuple:
    """
    Fetch abstract from arXiv API
    Returns: (abstract, source) where source is 'arxiv' or None
    """
    API_BASE = "http://export.arxiv.org/api/query"

    # Clean title for search
    clean_title = title.replace(':', ' ').replace('-', ' ')

    params = {
        'search_query': f'ti:{clean_title}',
        'start': 0,
        'max_results': 5
    }

    try:
        response = requests.get(API_BASE, params=params, timeout=10)
        if response.status_code != 200:
            return (None, None)

        # Parse Atom XML
        root = ET.fromstring(response.content)

        # Namespace
        ns = {'atom': 'http://www.w3.org/2005/Atom'}

        entries = root.findall('atom:entry', ns)

        for entry in entries:
            entry_title = entry.find('atom:title', ns)
            entry_summary = entry.find('atom:summary', ns)

            if entry_title is not None and entry_summary is not None:
                # Check title similarity
                if title.lower()[:50] in entry_title.text.lower() or entry_title.text.lower()[:50] in title.lower():
                    # Clean up the abstract
                    abstract = entry_summary.text.strip()
                    abstract = re.sub(r'\s+', ' ', abstract)
                    return (abstract, 'arxiv')

        return (None, None)

    except Exception as e:
        return (None, None)


def fetch_abstract_from_crossref(doi: str) -> tuple:
    """
    Fetch abstract from Crossref API using DOI
    Returns: (abstract, source) where source is 'crossref' or None
    """
    if not doi:
        return (None, None)

    API_BASE = f"https://api.crossref.org/works/{doi}"

    try:
        headers = {
            'User-Agent': 'PaperCollector/1.0 (mailto:research@example.com)'
        }
        response = requests.get(API_BASE, headers=headers, timeout=10)

        if response.status_code != 200:
            return (None, None)

        data = response.json()

        if 'message' in data and 'abstract' in data['message']:
            abstract = data['message']['abstract']
            # Remove XML tags if present
            abstract = re.sub(r'<[^>]+>', '', abstract)
            return (abstract.strip(), 'crossref')

        return (None, None)

    except Exception as e:
        return (None, None)


def fetch_abstract(title: str, authors: List[str], doi: Optional[str]) -> tuple:
    """
    Try to fetch abstract from multiple sources
    Priority: Semantic Scholar -> arXiv -> Crossref
    Returns: (abstract, source)
    """
    # Try Semantic Scholar first
    abstract, source = fetch_abstract_from_semantic_scholar(title, authors)
    if abstract:
        return (abstract, source)

    time.sleep(0.3)  # Rate limiting

    # Try arXiv
    abstract, source = fetch_abstract_from_arxiv(title)
    if abstract:
        return (abstract, source)

    time.sleep(0.3)  # Rate limiting

    # Try Crossref if DOI is available
    if doi:
        abstract, source = fetch_abstract_from_crossref(doi)
        if abstract:
            return (abstract, source)

    return (None, None)


def fetch_abstract_for_paper(paper: Dict, index: int) -> tuple:
    """
    Fetch abstract for a single paper (used for parallel execution)
    Returns: (index, abstract, source)
    """
    abstract, source = fetch_abstract(paper['title'], paper['authors'], paper['doi'])
    return (index, abstract, source)


def fetch_abstracts_parallel(papers: List[Dict], num_threads: int = 8) -> List[Dict]:
    """
    Fetch abstracts for papers in parallel using ThreadPoolExecutor
    """
    print(f"Fetching abstracts with {num_threads} threads...", file=sys.stderr)

    # Progress tracking
    progress_lock = Lock()
    completed = [0]
    total = len(papers)

    def update_progress():
        with progress_lock:
            completed[0] += 1
            if completed[0] % 10 == 0 or completed[0] == total:
                print(f"  Progress: {completed[0]}/{total}", file=sys.stderr)

    # Use ThreadPoolExecutor for parallel fetching
    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        # Submit all tasks
        future_to_index = {
            executor.submit(fetch_abstract_for_paper, paper, i): i
            for i, paper in enumerate(papers)
        }

        # Collect results as they complete
        for future in as_completed(future_to_index):
            index, abstract, source = future.result()
            papers[index]['abstract'] = abstract
            papers[index]['abstract_source'] = source
            update_progress()

    # Count how many abstracts we got
    abstracts_found = sum(1 for p in papers if p['abstract'])
    print(f"Abstracts found: {abstracts_found}/{len(papers)} ({abstracts_found*100//len(papers) if papers else 0}%)", file=sys.stderr)

    return papers


def fetch_papers_from_dblp(conference: str, year: int) -> List[Dict]:
    """
    Fetch papers from DBLP API

    Args:
        conference: Conference name (e.g., 'sigmod', 'vldb', 'sc')
        year: Year (e.g., 2024)

    Returns:
        List of paper dictionaries
    """
    DBLP_API_BASE = "https://dblp.org/search/publ/api"

    # Search query
    query = f"{conference} {year}"

    params = {
        'q': query,
        'format': 'xml',
        'h': 1000,  # max results
        'f': 0      # starting index
    }

    print(f"Fetching papers from DBLP: {conference.upper()} {year}...", file=sys.stderr)

    try:
        response = requests.get(DBLP_API_BASE, params=params, timeout=30)
        response.raise_for_status()

        # Parse XML
        root = ET.fromstring(response.content)
        hits = root.findall('.//hit')

        papers = []

        for hit in hits:
            info = hit.find('info')
            if info is None:
                continue

            # Extract fields
            title_elem = info.find('title')
            year_elem = info.find('year')
            venue_elem = info.find('venue')
            url_elem = info.find('url')
            doi_elem = info.find('doi')

            if title_elem is None or year_elem is None:
                continue

            # Filter by year
            paper_year = int(year_elem.text)
            if paper_year != year:
                continue

            # Filter by venue (partial match)
            venue_text = venue_elem.text if venue_elem is not None else ""
            if conference.lower() not in venue_text.lower():
                continue

            # Extract authors
            authors = []
            for author in info.findall('authors/author'):
                if author.text:
                    authors.append(author.text)

            paper = {
                'title': title_elem.text,
                'authors': authors,
                'year': paper_year,
                'venue': venue_text,
                'url': url_elem.text if url_elem is not None else None,
                'doi': doi_elem.text if doi_elem is not None else None,
                'abstract': None,  # Will be filled later
                'abstract_source': None  # Will be filled later
            }

            papers.append(paper)

        print(f"Found {len(papers)} papers", file=sys.stderr)
        return papers

    except Exception as e:
        print(f"Error fetching from DBLP: {e}", file=sys.stderr)
        return []


def normalize_title_for_matching(title: str) -> str:
    """
    Normalize title for comparison/matching
    """
    # Remove special characters and extra whitespace
    normalized = re.sub(r'[^\w\s]', '', title.lower())
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    return normalized


def sanitize_filename(title: str, max_length: int = 100) -> str:
    """
    Convert title to safe filename
    """
    # Remove special characters
    filename = re.sub(r'[^\w\s-]', '', title)
    # Replace spaces with underscores
    filename = re.sub(r'\s+', '_', filename)
    # Truncate if too long
    if len(filename) > max_length:
        filename = filename[:max_length]
    return filename.lower()


def save_papers_to_files(papers: List[Dict], conference: str, year: int, base_dir: str = "."):
    """
    Save each paper to individual JSON file with timestamp-based directory structure
    Separates papers with and without abstracts into different directories
    """
    import os
    from datetime import datetime

    # Create directory structure: conference_year/timestamp/papers/
    conf_root = os.path.join(base_dir, f"{conference}_{year}")
    os.makedirs(conf_root, exist_ok=True)

    # Create timestamp directory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    session_dir = os.path.join(conf_root, timestamp)
    papers_dir = os.path.join(session_dir, "papers")
    papers_wo_abstract_dir = os.path.join(session_dir, "papers_wo_abstract")
    os.makedirs(papers_dir, exist_ok=True)
    os.makedirs(papers_wo_abstract_dir, exist_ok=True)

    print(f"\nSaving papers...", file=sys.stderr)

    # Counters
    with_abstract = 0
    without_abstract = 0

    # Save individual paper files
    for i, paper in enumerate(papers, 1):
        safe_title = sanitize_filename(paper['title'])
        filename = f"{i:03d}_{safe_title}.json"

        # Separate based on abstract availability
        if paper.get('abstract'):
            filepath = os.path.join(papers_dir, filename)
            with_abstract += 1
        else:
            filepath = os.path.join(papers_wo_abstract_dir, filename)
            without_abstract += 1

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(paper, f, indent=2, ensure_ascii=False)

    # Also save complete papers list at conference root for reuse
    papers_list_path = os.path.join(conf_root, "papers.json")
    with open(papers_list_path, 'w', encoding='utf-8') as f:
        json.dump(papers, f, indent=2, ensure_ascii=False)

    print(f"✓ Saved {with_abstract} papers WITH abstracts to {papers_dir}/", file=sys.stderr)
    print(f"✓ Saved {without_abstract} papers WITHOUT abstracts to {papers_wo_abstract_dir}/", file=sys.stderr)
    print(f"✓ Saved complete list to {papers_list_path}", file=sys.stderr)

    return session_dir, papers_dir


def main():
    if len(sys.argv) < 3:
        print("Usage: python fetch_papers.py <conference> <year> [--save-files] [--threads N]", file=sys.stderr)
        print("Example: python fetch_papers.py sigmod 2024", file=sys.stderr)
        print("         python fetch_papers.py sigmod 2024 --save-files", file=sys.stderr)
        print("         python fetch_papers.py sigmod 2024 --save-files --threads 16", file=sys.stderr)
        sys.exit(1)

    conference = sys.argv[1].lower()
    year = int(sys.argv[2])
    save_files = '--save-files' in sys.argv

    # Parse threads option
    num_threads = 8  # default
    if '--threads' in sys.argv:
        threads_idx = sys.argv.index('--threads')
        if threads_idx + 1 < len(sys.argv):
            try:
                num_threads = int(sys.argv[threads_idx + 1])
            except ValueError:
                print("Error: --threads must be followed by a number", file=sys.stderr)
                sys.exit(1)

    # Check if this is a USENIX conference
    # SOSP is ACM, not USENIX
    USENIX_CONFERENCES = ['osdi', 'fast', 'nsdi', 'atc']
    is_usenix = conference.lower() in USENIX_CONFERENCES

    # For USENIX conferences, fetch directly from USENIX website
    if is_usenix and USENIX_SUPPORT:
        print(f"{conference.upper()} is a USENIX conference - fetching papers from USENIX website...", file=sys.stderr)
        from fetch_usenix_abstracts import fetch_usenix_technical_sessions

        usenix_papers = fetch_usenix_technical_sessions(conference, year)

        if not usenix_papers:
            print("No papers found from USENIX website", file=sys.stderr)
            return

        # Convert USENIX format to standard format
        papers = []
        for up in usenix_papers:
            # Parse authors string into list
            authors_list = []
            if up.get('authors'):
                # Split by common separators
                authors_str = up['authors']
                # Try to split by commas or semicolons
                if ',' in authors_str or ';' in authors_str:
                    authors_list = [a.strip() for a in re.split(r'[,;]', authors_str)]
                else:
                    # If no separators, try "and"
                    authors_list = [a.strip() for a in re.split(r'\s+and\s+', authors_str)]

            paper = {
                'title': up['title'],
                'authors': authors_list,
                'year': year,
                'venue': conference.upper(),
                'url': up.get('url'),
                'doi': None,
                'abstract': up.get('abstract'),
                'abstract_source': 'usenix_website' if up.get('abstract') else None
            }
            papers.append(paper)

        print(f"Fetched {len(papers)} papers from USENIX website", file=sys.stderr)
        abstracts_found = sum(1 for p in papers if p.get('abstract'))
        print(f"USENIX website: {abstracts_found}/{len(papers)} abstracts found", file=sys.stderr)

    else:
        # For non-USENIX conferences, use DBLP
        papers = fetch_papers_from_dblp(conference, year)

        if not papers:
            print("No papers found from DBLP", file=sys.stderr)
            return

        # For papers still missing abstracts, try generic APIs
        papers_without_abstracts = [p for p in papers if not p.get('abstract')]
        if papers_without_abstracts:
            print(f"\nFetching remaining {len(papers_without_abstracts)} abstracts from generic APIs...", file=sys.stderr)
            papers_without_abstracts = fetch_abstracts_parallel(papers_without_abstracts, num_threads)

            # Merge back
            abstract_map = {normalize_title_for_matching(p['title']): (p['abstract'], p.get('abstract_source'))
                           for p in papers_without_abstracts if p.get('abstract')}
            for paper in papers:
                if not paper.get('abstract'):
                    norm_title = normalize_title_for_matching(paper['title'])
                    if norm_title in abstract_map:
                        paper['abstract'], paper['abstract_source'] = abstract_map[norm_title]

    # Final statistics
    final_abstracts = sum(1 for p in papers if p.get('abstract'))
    print(f"\nFinal: {final_abstracts}/{len(papers)} papers with abstracts ({final_abstracts*100//len(papers) if papers else 0}%)", file=sys.stderr)

    if save_files:
        # Save to individual files
        session_dir, papers_dir = save_papers_to_files(papers, conference, year)
        print(f"\n✓ Session directory: {session_dir}", file=sys.stderr)
        print(f"✓ Papers directory: {papers_dir}", file=sys.stderr)
    else:
        # Output JSON to stdout (for Claude to read)
        print(json.dumps(papers, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
