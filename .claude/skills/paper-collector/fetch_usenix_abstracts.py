#!/usr/bin/env python3
"""
Fetch abstracts from USENIX conference websites
"""

import requests
from bs4 import BeautifulSoup
from typing import Optional, Dict, List
import re
import time


def normalize_title(title: str) -> str:
    """
    Normalize title for comparison
    """
    # Remove special characters and extra whitespace
    normalized = re.sub(r'[^\w\s]', '', title.lower())
    normalized = re.sub(r'\s+', ' ', normalized).strip()
    return normalized


def titles_match(title1: str, title2: str, threshold: float = 0.85) -> bool:
    """
    Check if two titles match using simple string comparison
    """
    norm1 = normalize_title(title1)
    norm2 = normalize_title(title2)

    # Exact match
    if norm1 == norm2:
        return True

    # Check if one is substring of the other (for truncated titles)
    if norm1 in norm2 or norm2 in norm1:
        return True

    # Simple word overlap check
    words1 = set(norm1.split())
    words2 = set(norm2.split())

    if not words1 or not words2:
        return False

    overlap = len(words1 & words2)
    similarity = overlap / max(len(words1), len(words2))

    return similarity >= threshold


def get_usenix_conference_url(conference: str, year: int) -> Optional[str]:
    """
    Get USENIX conference technical sessions URL

    Args:
        conference: Conference short name (osdi, fast, atc, nsdi, sosp)
        year: Conference year

    Returns:
        URL to technical sessions page or None
    """
    conference = conference.lower()

    # USENIX conference URL patterns
    # Format: https://www.usenix.org/conference/{conf}{yy}/technical-sessions
    # where yy is 2-digit year

    yy = str(year)[-2:]  # Get last 2 digits of year

    # SOSP is biennial and has different URL pattern
    if conference == 'sosp':
        # SOSP URLs: sosp2023, sosp2021, etc.
        url = f"https://www.usenix.org/conference/sosp{year}/technical-sessions"
    else:
        # Other USENIX conferences: osdi23, fast23, atc23, nsdi23
        url = f"https://www.usenix.org/conference/{conference}{yy}/technical-sessions"

    return url


def fetch_usenix_technical_sessions(conference: str, year: int) -> Optional[List[Dict]]:
    """
    Fetch all papers with abstracts from USENIX technical sessions page

    Args:
        conference: Conference short name
        year: Conference year

    Returns:
        List of dictionaries with title, authors, abstract, and url
    """
    url = get_usenix_conference_url(conference, year)

    if not url:
        return None

    try:
        response = requests.get(url, timeout=30)
        if response.status_code != 200:
            print(f"Failed to fetch {url}: HTTP {response.status_code}")
            return None

        soup = BeautifulSoup(response.content, 'html.parser')

        papers = []

        # Find all paper article elements
        # Papers are in <article> tags with class "node-paper"
        articles = soup.find_all('article', class_='node-paper')
        print(f"Found {len(articles)} paper articles")

        for article in articles:
            # Extract title from h2
            h2 = article.find('h2')
            if not h2:
                continue

            title_link = h2.find('a')
            if not title_link:
                continue

            title = title_link.get_text(strip=True)
            paper_url = title_link.get('href')
            if not paper_url.startswith('http'):
                paper_url = 'https://www.usenix.org' + paper_url


            # Extract authors from field-paper-people-text
            authors = None
            authors_field = article.find('div', class_=lambda x: x and 'field-paper-people-text' in x)
            if authors_field:
                authors_p = authors_field.find('p')
                if authors_p:
                    authors = authors_p.get_text(strip=True)

            # Extract abstract from field-paper-description-long
            # The class attribute may have multiple classes, so use a more flexible search
            abstract = None
            abstract_field = article.find('div', class_=lambda x: x and 'field-paper-description-long' in x)
            if abstract_field:
                # Get all paragraphs in the abstract field and join them
                paragraphs = abstract_field.find_all('p')
                if paragraphs:
                    abstract_parts = [p.get_text(strip=True) for p in paragraphs]
                    abstract = ' '.join(abstract_parts)

            if title and abstract:
                papers.append({
                    'title': title,
                    'authors': authors,
                    'abstract': abstract,
                    'url': paper_url
                })

        return papers

    except Exception as e:
        print(f"Error fetching from {url}: {e}")
        return None


def fetch_usenix_paper_abstract(paper_url: str) -> Optional[str]:
    """
    Fetch abstract from a USENIX paper presentation page

    Args:
        paper_url: URL to the paper's presentation page

    Returns:
        Abstract text or None
    """
    try:
        response = requests.get(paper_url, timeout=15)
        if response.status_code != 200:
            return None

        soup = BeautifulSoup(response.content, 'html.parser')

        # Look for abstract section
        # Typically marked with a specific class or as a paragraph after author info

        # Method 1: Look for element with 'abstract' in class or id
        abstract_elem = soup.find(['div', 'p', 'section'], class_=re.compile(r'abstract', re.I))
        if abstract_elem:
            return abstract_elem.get_text(strip=True)

        # Method 2: Look for heading that says "Abstract" and get the next paragraph
        abstract_heading = soup.find(['h2', 'h3', 'h4', 'strong'], string=re.compile(r'Abstract', re.I))
        if abstract_heading:
            # Get next sibling paragraph
            next_elem = abstract_heading.find_next(['p', 'div'])
            if next_elem:
                return next_elem.get_text(strip=True)

        # Method 3: Look for paragraphs and find the one that looks like an abstract
        # (usually the first substantial paragraph after author/publication info)
        paragraphs = soup.find_all('p')
        for p in paragraphs:
            text = p.get_text(strip=True)
            # Abstracts are typically 100+ characters and contain research-related keywords
            if len(text) > 100:
                # Check if it's not metadata (authors, publication info, etc.)
                if not any(word in text.lower() for word in ['published', 'isbn', 'presented at']):
                    return text

        return None

    except Exception as e:
        print(f"Error fetching abstract from {paper_url}: {e}")
        return None


def match_and_add_usenix_abstracts(papers: List[Dict], conference: str, year: int) -> List[Dict]:
    """
    Match papers from DBLP with USENIX website data and add abstracts

    Args:
        papers: List of papers from DBLP (without abstracts)
        conference: Conference short name
        year: Conference year

    Returns:
        Papers list with added abstracts where available
    """
    # Fetch all papers from USENIX technical sessions
    usenix_papers = fetch_usenix_technical_sessions(conference, year)

    if not usenix_papers:
        print(f"Could not fetch papers from USENIX website for {conference} {year}")
        return papers

    print(f"Fetched {len(usenix_papers)} papers from USENIX website")

    # Create a mapping of normalized titles to abstracts
    usenix_map = {}
    for up in usenix_papers:
        norm_title = normalize_title(up['title'])
        usenix_map[norm_title] = up

    # Match DBLP papers with USENIX papers
    matched = 0
    for paper in papers:
        if paper.get('abstract'):  # Skip if already has abstract
            continue

        # Try exact match first
        norm_title = normalize_title(paper['title'])
        if norm_title in usenix_map:
            paper['abstract'] = usenix_map[norm_title]['abstract']
            matched += 1
            continue

        # Try fuzzy match
        for usenix_title, usenix_data in usenix_map.items():
            if titles_match(paper['title'], usenix_data['title']):
                paper['abstract'] = usenix_data['abstract']
                matched += 1
                break

    print(f"Matched {matched} papers with USENIX abstracts")

    return papers


if __name__ == '__main__':
    # Test
    import sys
    if len(sys.argv) < 3:
        print("Usage: python fetch_usenix_abstracts.py <conference> <year>")
        sys.exit(1)

    conference = sys.argv[1]
    year = int(sys.argv[2])

    papers = fetch_usenix_technical_sessions(conference, year)
    if papers:
        print(f"Found {len(papers)} papers")
        for i, paper in enumerate(papers[:3], 1):
            print(f"\n{i}. {paper['title']}")
            print(f"   Authors: {paper.get('authors', 'N/A')}")
            print(f"   Abstract: {paper['abstract'][:100]}...")
            print(f"   URL: {paper['url']}")
