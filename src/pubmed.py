"""Minimal PubMed E-utilities client (requests only, no Biopython needed)."""
import re
import time
import xml.etree.ElementTree as ET
import requests

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"


def _request(method, endpoint, params, tries=5):
    last = None
    for attempt in range(tries):
        try:
            if method == "GET":
                r = requests.get(BASE + endpoint, params=params, timeout=60)
            else:
                r = requests.post(BASE + endpoint, data=params, timeout=120)
            if r.status_code in (429, 500, 502, 503, 504):
                raise RuntimeError(f"HTTP {r.status_code}")
            r.raise_for_status()
            return r
        except Exception as e:  # noqa
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"PubMed request failed after {tries} tries: {last}")


def _common(api_key, email):
    p = {"tool": "drugtox-pipeline"}
    if email:
        p["email"] = email
    if api_key:
        p["api_key"] = api_key
    return p


def esearch(term, retmax, api_key=None, email=None):
    p = _common(api_key, email)
    p.update({"db": "pubmed", "term": term, "retmax": retmax, "retmode": "json", "sort": "relevance"})
    return _request("GET", "esearch.fcgi", p).json()["esearchresult"]["idlist"]


def efetch_xml(pmids, api_key=None, email=None):
    p = _common(api_key, email)
    p.update({"db": "pubmed", "id": ",".join(pmids), "retmode": "xml"})
    return _request("POST", "efetch.fcgi", p).content


def parse_pubmed_xml(xml_bytes):
    root = ET.fromstring(xml_bytes)
    out = []
    for art in root.findall(".//PubmedArticle"):
        pmid = art.findtext("./MedlineCitation/PMID")
        t = art.find(".//ArticleTitle")
        title = "".join(t.itertext()).strip() if t is not None else ""
        parts = []
        for ab in art.findall(".//Abstract/AbstractText"):
            txt = "".join(ab.itertext()).strip()
            label = ab.get("Label")
            if txt:
                parts.append(f"{label}: {txt}" if label else txt)
        year = art.findtext(".//JournalIssue/PubDate/Year") or ""
        if not year:
            md = art.findtext(".//JournalIssue/PubDate/MedlineDate") or ""
            m = re.search(r"(19|20)\d{2}", md)
            year = m.group(0) if m else ""
        out.append({
            "pmid": pmid,
            "title": title,
            "abstract": " ".join(parts),
            "year": year,
            "journal": art.findtext(".//Journal/Title") or "",
            "pubtypes": [pt.text for pt in art.findall(".//PublicationType") if pt.text],
        })
    return out


def fetch_records(pmids, api_key=None, email=None, batch=200):
    """Yield parsed records for the PMIDs, polite to NCBI's rate limit."""
    delay = 0.11 if api_key else 0.4
    for i in range(0, len(pmids), batch):
        chunk = pmids[i:i + batch]
        for rec in parse_pubmed_xml(efetch_xml(chunk, api_key, email)):
            yield rec
        time.sleep(delay)
