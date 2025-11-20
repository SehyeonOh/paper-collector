#!/usr/bin/env python3
"""
Filter papers by keywords from individual paper files
Usage: python filter_papers.py <conference> <year> <keyword1> <keyword2> ...
Example: python filter_papers.py vldb 2023 "vector db" "graph index" fpga
"""

import json
import re
import os
import sys
from pathlib import Path
from typing import List, Dict


def calculate_relevance(title: str, abstract: str, keywords_list: Dict) -> List:
    """Calculate relevance score for a paper based on title and abstract"""
    title_lower = title.lower()
    abstract_lower = abstract.lower() if abstract else ""
    matched_keywords = []

    for keyword_cat, related_terms in keywords_list.items():
        for term in related_terms:
            # Check in title (higher priority)
            if term.lower() in title_lower:
                matched_keywords.append((keyword_cat, term, 'title'))
            # Check in abstract
            elif term.lower() in abstract_lower:
                matched_keywords.append((keyword_cat, term, 'abstract'))

    return matched_keywords


def filter_papers(conference: str, year: int, keywords: Dict, session_dir: str = None):
    """Filter papers by keywords"""
    from datetime import datetime
    import shutil

    # Determine session directory
    conf_root = Path(f"{conference}_{year}")

    if session_dir:
        # Use specified session directory
        session_path = Path(session_dir)
    else:
        # Find most recent session directory
        session_dirs = sorted(conf_root.glob("2*"))  # Directories starting with 2 (year)
        if not session_dirs:
            print(f"Error: No session directories found in {conf_root}", file=sys.stderr)
            print(f"Run: python fetch_papers.py {conference} {year} --save-files", file=sys.stderr)
            sys.exit(1)
        session_path = session_dirs[-1]  # Most recent
        print(f"Using most recent session: {session_path}", file=sys.stderr)

    # Use papers/ directory (only papers WITH abstracts)
    papers_dir = session_path / "papers"
    papers_wo_abstract_dir = session_path / "papers_wo_abstract"

    if not papers_dir.exists():
        print(f"Error: {papers_dir} does not exist", file=sys.stderr)
        sys.exit(1)

    # Load papers from individual files (with abstracts)
    papers = []
    paper_files = {}  # Store file paths for later copying
    for paper_file in sorted(papers_dir.glob('*.json')):
        with open(paper_file, 'r') as f:
            paper = json.load(f)
            papers.append(paper)
            paper_files[paper['title']] = paper_file

    print(f"Loaded {len(papers)} papers WITH abstracts from {papers_dir}/", file=sys.stderr)

    # Load papers without abstracts (title-only analysis)
    papers_title_only = []
    if papers_wo_abstract_dir.exists():
        for paper_file in sorted(papers_wo_abstract_dir.glob('*.json')):
            with open(paper_file, 'r') as f:
                paper = json.load(f)
                papers_title_only.append(paper)
                paper_files[paper['title']] = paper_file

        print(f"Loaded {len(papers_title_only)} papers WITHOUT abstracts (title-only analysis) from {papers_wo_abstract_dir}/", file=sys.stderr)

    # Categorize papers
    highly_relevant = []
    moderately_relevant = []
    title_only_matches = []

    # Process papers with abstracts
    for paper in papers:
        title = paper.get('title', '')
        abstract = paper.get('abstract', '')
        matched = calculate_relevance(title, abstract, keywords)

        if matched:
            # Get unique keyword categories matched
            categories_matched = list(set([cat for cat, _, _ in matched]))

            paper_info = {
                'title': title,
                'authors': paper.get('authors', []),
                'url': paper.get('url', ''),
                'doi': paper.get('doi', ''),
                'abstract': abstract,
                'matched_keywords': categories_matched,
                'matched_terms': matched
            }

            # Check where matches came from
            title_matches = [m for m in matched if m[2] == 'title']
            abstract_matches = [m for m in matched if m[2] == 'abstract']

            # High relevance criteria:
            # 1. Multiple categories matched (2+)
            # 2. Match in title with strong keywords
            # 3. Multiple matches in title
            search_text = (title + ' ' + (abstract or '')).lower()
            has_strong_match = any(term in search_text for term in ['vector database', 'vector search', 'fpga', 'graph index'])

            if len(categories_matched) >= 2 or len(title_matches) >= 2 or has_strong_match:
                highly_relevant.append(paper_info)
            else:
                moderately_relevant.append(paper_info)

    # Process papers without abstracts (title-only)
    for paper in papers_title_only:
        title = paper.get('title', '')
        matched = calculate_relevance(title, '', keywords)  # Empty abstract

        if matched:
            # Get unique keyword categories matched
            categories_matched = list(set([cat for cat, _, _ in matched]))

            paper_info = {
                'title': title,
                'authors': paper.get('authors', []),
                'url': paper.get('url', ''),
                'doi': paper.get('doi', ''),
                'abstract': None,
                'matched_keywords': categories_matched,
                'matched_terms': matched
            }

            # All title-only matches go to a separate category
            title_only_matches.append(paper_info)

    # Print results
    print(f"Total papers WITH abstracts analyzed: {len(papers)}")
    print(f"Total papers WITHOUT abstracts (title-only): {len(papers_title_only)}")
    print(f"Highly relevant: {len(highly_relevant)}")
    print(f"Moderately relevant: {len(moderately_relevant)}")
    print(f"Title-only matches: {len(title_only_matches)}")
    print("\n" + "="*80 + "\n")

    print("HIGHLY RELEVANT PAPERS:")
    print("="*80)
    for i, paper in enumerate(highly_relevant, 1):
        print(f"\n{i}. {paper['title']}")
        print(f"   Authors: {', '.join(paper['authors'][:5])}{' et al.' if len(paper['authors']) > 5 else ''}")
        print(f"   URL: {paper['url']}")
        print(f"   Matched categories: {', '.join(paper['matched_keywords'])}")

        # Show matched terms with location
        title_terms = [f"{term} (title)" for _, term, loc in paper['matched_terms'] if loc == 'title']
        abstract_terms = [f"{term} (abstract)" for _, term, loc in paper['matched_terms'] if loc == 'abstract']
        all_terms = title_terms + abstract_terms
        print(f"   Matched terms: {', '.join(all_terms)}")

        if paper.get('abstract'):
            abstract_preview = paper['abstract'][:200] + "..." if len(paper['abstract']) > 200 else paper['abstract']
            print(f"   Abstract: {abstract_preview}")

    print("\n" + "="*80 + "\n")
    print("MODERATELY RELEVANT PAPERS:")
    print("="*80)
    for i, paper in enumerate(moderately_relevant, 1):
        print(f"\n{i}. {paper['title']}")
        print(f"   Authors: {', '.join(paper['authors'][:5])}{' et al.' if len(paper['authors']) > 5 else ''}")
        print(f"   URL: {paper['url']}")
        print(f"   Matched categories: {', '.join(paper['matched_keywords'])}")

        # Show matched terms with location
        title_terms = [f"{term} (title)" for _, term, loc in paper['matched_terms'] if loc == 'title']
        abstract_terms = [f"{term} (abstract)" for _, term, loc in paper['matched_terms'] if loc == 'abstract']
        all_terms = title_terms + abstract_terms
        print(f"   Matched terms: {', '.join(all_terms)}")

    print("\n" + "="*80 + "\n")
    print("TITLE-ONLY MATCHES (papers without abstracts):")
    print("="*80)
    for i, paper in enumerate(title_only_matches, 1):
        print(f"\n{i}. {paper['title']}")
        print(f"   Authors: {', '.join(paper['authors'][:5])}{' et al.' if len(paper['authors']) > 5 else ''}")
        print(f"   URL: {paper['url']}")
        print(f"   Matched categories: {', '.join(paper['matched_keywords'])}")

        # Show matched terms (title only)
        title_terms = [f"{term} (title)" for _, term, loc in paper['matched_terms'] if loc == 'title']
        print(f"   Matched terms: {', '.join(title_terms)}")
        print(f"   Note: No abstract available - matched based on title only")

    # Create filtered_papers directory and copy relevant papers
    filtered_dir = session_path / "filtered_papers"
    filtered_dir.mkdir(exist_ok=True)

    print(f"\nCopying filtered papers to {filtered_dir}/", file=sys.stderr)

    # Copy highly relevant papers
    for paper in highly_relevant:
        if paper['title'] in paper_files:
            src = paper_files[paper['title']]
            dst = filtered_dir / src.name
            shutil.copy2(src, dst)

    # Copy moderately relevant papers
    for paper in moderately_relevant:
        if paper['title'] in paper_files:
            src = paper_files[paper['title']]
            dst = filtered_dir / src.name
            shutil.copy2(src, dst)

    # Copy title-only matches
    for paper in title_only_matches:
        if paper['title'] in paper_files:
            src = paper_files[paper['title']]
            dst = filtered_dir / src.name
            shutil.copy2(src, dst)

    print(f"Copied {len(highly_relevant) + len(moderately_relevant) + len(title_only_matches)} papers to {filtered_dir}/", file=sys.stderr)

    # Save filtered results
    filtered_results = {
        'conference': f'{conference.upper()} {year}',
        'keywords_searched': list(keywords.keys()),
        'total_papers_with_abstracts': len(papers),
        'total_papers_without_abstracts': len(papers_title_only),
        'highly_relevant': highly_relevant,
        'moderately_relevant': moderately_relevant,
        'title_only_matches': title_only_matches
    }

    # Save to session directory
    output_file = session_path / "filtered_results.json"
    with open(output_file, 'w') as f:
        json.dump(filtered_results, f, indent=2, ensure_ascii=False)

    print(f"\n✓ Filtered results saved to {output_file}")
    print(f"✓ Session directory: {session_path}")

    return filtered_results, session_path


def main():
    if len(sys.argv) < 4:
        print("Usage: python filter_papers.py <conference> <year> <keyword1> [keyword2] ... [--session DIR]", file=sys.stderr)
        print("Example: python filter_papers.py vldb 2023 \"vector db\" \"graph index\" fpga", file=sys.stderr)
        print("         python filter_papers.py vldb 2023 \"vector db\" --session vldb_2023/20251119_033000", file=sys.stderr)
        print("\nNote: Keywords should match categories defined in the script.", file=sys.stderr)
        sys.exit(1)

    conference = sys.argv[1].lower()
    year = int(sys.argv[2])

    # Parse session directory if provided
    session_dir = None
    if '--session' in sys.argv:
        session_idx = sys.argv.index('--session')
        if session_idx + 1 < len(sys.argv):
            session_dir = sys.argv[session_idx + 1]
            # Remove --session and its argument from argv
            user_keywords = sys.argv[3:session_idx]
        else:
            print("Error: --session requires a directory argument", file=sys.stderr)
            sys.exit(1)
    else:
        user_keywords = sys.argv[3:]

    # Define keyword mappings with related terms
    all_keywords = {
        'vector db': ['vector', 'embedding', 'similarity search', 'ann', 'approximate nearest neighbor', 'knn'],
        'graph index': ['graph', 'index', 'traversal', 'reachability', 'shortest path', 'graph query'],
        'vector quantization': ['quantization', 'compression', 'product quantization', 'pq', 'quantize'],
        'fpga': ['fpga', 'field programmable', 'hardware acceleration', 'reconfigurable'],
        'gpu': ['gpu', 'cuda', 'graphics processing'],
        'machine learning': ['machine learning', 'deep learning', 'neural network', 'ml', 'dl'],
        'transaction': ['transaction', 'acid', 'concurrency control', 'serializability'],
        'nvram': ['nvram', 'persistent memory', 'nvm', 'pm', 'non-volatile']
    }

    # Select only user-specified keywords
    keywords = {}
    for kw in user_keywords:
        kw_lower = kw.lower()
        if kw_lower in all_keywords:
            keywords[kw_lower] = all_keywords[kw_lower]
        else:
            print(f"Warning: Unknown keyword '{kw}', using as-is", file=sys.stderr)
            keywords[kw_lower] = [kw_lower]

    print(f"Filtering papers for: {', '.join(keywords.keys())}", file=sys.stderr)
    filter_papers(conference, year, keywords, session_dir)


if __name__ == '__main__':
    main()
