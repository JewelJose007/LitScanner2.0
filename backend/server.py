from fastapi import FastAPI, APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime
import asyncio
import json
import aiohttp
import xml.etree.ElementTree as ET
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
import nltk
import re
from emergentintegrations.llm.chat import LlmChat, UserMessage

# Download required NLTK data
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Initialize models
embedding_model = SentenceTransformer('all-mpnet-base-v2')
vectorizer = TfidfVectorizer(max_features=5000, stop_words='english')

# Create the main app
app = FastAPI(title="Research Literature Review Assistant", description="Built for Researchers with Love ❤️")
api_router = APIRouter(prefix="/api")

# Models
class ResearchQuery(BaseModel):
    title: str
    max_papers: int = Field(default=100, le=7000)
    year_range: Optional[tuple[int, int]] = None
    sources: List[str] = Field(default=["pubmed", "crossref", "semantic_scholar", "openalex"])

class Paper(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    authors: List[str]
    abstract: str
    year: int
    journal: str
    doi: Optional[str] = None
    url: Optional[str] = None
    citations: Optional[int] = None
    source: str
    embedding: Optional[List[float]] = None

class LiteratureReview(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    query_title: str
    papers_count: int
    review_content: str
    references: List[Dict[str, Any]]
    created_at: datetime = Field(default_factory=datetime.utcnow)

class ReviewRequest(BaseModel):
    query_title: str
    papers: List[Paper]

# Academic API integrations
class AcademicAPIClient:
    def __init__(self):
        self.session = None
    
    async def get_session(self):
        if not self.session:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close_session(self):
        if self.session:
            await self.session.close()
    
    def expand_queries(self, title: str) -> List[str]:
        """
        Decompose complex titles into multiple strategic queries for comprehensive search
        """
        import re
        from itertools import combinations
        
        # Clean and normalize the title
        title = title.strip()
        
        # Split by common delimiters and logical breaks
        delimiters = [': ', ' and ', ' & ', ' - ', ': An ', ': A ', ' on ', ' in ', ' of ']
        components = [title]
        
        for delimiter in delimiters:
            new_components = []
            for comp in components:
                if delimiter.lower() in comp.lower():
                    split_parts = [part.strip() for part in re.split(re.escape(delimiter), comp, flags=re.IGNORECASE)]
                    new_components.extend([part for part in split_parts if len(part.strip()) > 3])
                else:
                    new_components.append(comp)
            components = new_components
        
        # Remove duplicates and filter meaningful components
        meaningful_components = []
        for comp in components:
            comp_clean = re.sub(r'^(an?|the)\s+', '', comp.strip(), flags=re.IGNORECASE)
            if len(comp_clean) > 10 and comp_clean not in meaningful_components:
                meaningful_components.append(comp_clean)
        
        # Limit to most important components (avoid query explosion)
        meaningful_components = meaningful_components[:4]
        
        queries = []
        
        # 1. Original full title
        queries.append(title)
        
        # 2. Individual components
        for component in meaningful_components:
            queries.append(component)
        
        # 3. Pairwise combinations
        for pair in combinations(meaningful_components, 2):
            queries.append(f"{pair[0]} AND {pair[1]}")
        
        # 4. Academic query patterns for key components
        academic_patterns = [
            'systematic review',
            'meta-analysis', 
            'literature review',
            'clinical trial',
            'policy analysis',
            'economic analysis',
            'epidemiological study'
        ]
        
        # Add academic patterns to top 2 components
        for component in meaningful_components[:2]:
            for pattern in academic_patterns[:3]:  # Limit patterns to avoid explosion
                if pattern.lower() not in component.lower():
                    queries.append(f'"{component}" {pattern}')
        
        # 5. Remove duplicates and return unique queries
        unique_queries = []
        seen = set()
        for query in queries:
            query_norm = query.lower().strip()
            if query_norm not in seen and len(query.strip()) > 5:
                unique_queries.append(query)
                seen.add(query_norm)
        
        # Limit total queries to prevent API overload
        return unique_queries[:15]

    async def search_pubmed(self, query: str, max_results: int = 100) -> List[Paper]:
        """Search PubMed using E-utilities API with query expansion"""
        papers = []
        session = await self.get_session()
        
        # Expand queries for comprehensive search
        expanded_queries = self.expand_queries(query)
        logging.info(f"Expanded '{query}' into {len(expanded_queries)} queries")
        
        collected_pmids = set()
        
        try:
            # Search each expanded query
            for search_query in expanded_queries[:8]:  # Limit to prevent API overload
                try:
                    # Step 1: Search for PMIDs
                    search_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
                    search_params = {
                        "db": "pubmed",
                        "term": search_query,
                        "retmax": min(max_results // len(expanded_queries[:8]), 50),
                        "retmode": "json"
                    }
                    
                    async with session.get(search_url, params=search_params) as response:
                        if response.status == 200:
                            search_data = await response.json()
                            pmids = search_data.get("esearchresult", {}).get("idlist", [])
                            collected_pmids.update(pmids)
                            
                            # Rate limiting
                            await asyncio.sleep(0.1)
                            
                except Exception as e:
                    logging.error(f"Error in PubMed query '{search_query}': {e}")
                    continue
            
            # Step 2: Fetch detailed info for all collected PMIDs
            if collected_pmids:
                pmid_list = list(collected_pmids)[:max_results]
                fetch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
                fetch_params = {
                    "db": "pubmed",
                    "id": ",".join(pmid_list),
                    "retmode": "xml"
                }
                
                async with session.get(fetch_url, params=fetch_params) as fetch_response:
                    if fetch_response.status == 200:
                        xml_content = await fetch_response.text()
                        papers.extend(self._parse_pubmed_xml(xml_content))
                        
        except Exception as e:
            logging.error(f"Error searching PubMed: {e}")
        
        return papers

    def _parse_pubmed_xml(self, xml_content: str) -> List[Paper]:
        """Parse PubMed XML response"""
        papers = []
        try:
            root = ET.fromstring(xml_content)
            
            for article in root.findall('.//PubmedArticle'):
                try:
                    # Extract title
                    title_elem = article.find('.//ArticleTitle')
                    title = title_elem.text if title_elem is not None else "No title"
                    
                    # Extract authors
                    authors = []
                    author_list = article.find('.//AuthorList')
                    if author_list is not None:
                        for author in author_list.findall('.//Author'):
                            lastname = author.find('.//LastName')
                            forename = author.find('.//ForeName')
                            if lastname is not None:
                                name = lastname.text
                                if forename is not None:
                                    name = f"{lastname.text}, {forename.text}"
                                authors.append(name)
                    
                    # Extract abstract
                    abstract_elem = article.find('.//Abstract/AbstractText')
                    abstract = abstract_elem.text if abstract_elem is not None else "No abstract available"
                    
                    # Extract year
                    year_elem = article.find('.//PubDate/Year')
                    year = int(year_elem.text) if year_elem is not None else 2024
                    
                    # Extract journal
                    journal_elem = article.find('.//Journal/Title')
                    journal = journal_elem.text if journal_elem is not None else "Unknown Journal"
                    
                    # Extract DOI
                    doi = None
                    doi_elem = article.find('.//ELocationID[@EIdType="doi"]')
                    if doi_elem is not None:
                        doi = doi_elem.text
                    
                    paper = Paper(
                        title=title,
                        authors=authors,
                        abstract=abstract,
                        year=year,
                        journal=journal,
                        doi=doi,
                        source="pubmed"
                    )
                    papers.append(paper)
                    
                except Exception as e:
                    logging.error(f"Error parsing individual PubMed article: {e}")
                    continue
                    
        except Exception as e:
            logging.error(f"Error parsing PubMed XML: {e}")
        
        return papers

    async def search_semantic_scholar(self, query: str, max_results: int = 100) -> List[Paper]:
        """Search Semantic Scholar API with query expansion"""
        papers = []
        session = await self.get_session()
        
        # Expand queries for comprehensive search
        expanded_queries = self.expand_queries(query)
        
        try:
            # Search each expanded query
            for search_query in expanded_queries[:6]:  # Limit for API rate limits
                try:
                    url = "https://api.semanticscholar.org/graph/v1/paper/search"
                    params = {
                        "query": search_query,
                        "limit": min(max_results // len(expanded_queries[:6]), 30),
                        "fields": "title,authors,abstract,year,journal,citationCount,openAccessPdf,externalIds"
                    }
                    
                    async with session.get(url, params=params) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            for item in data.get("data", []):
                                try:
                                    authors = [author.get("name", "") for author in item.get("authors", [])]
                                    abstract = item.get("abstract") or "No abstract available"
                                    
                                    # Get DOI from external IDs
                                    doi = None
                                    external_ids = item.get("externalIds", {})
                                    if external_ids and "DOI" in external_ids:
                                        doi = external_ids["DOI"]
                                    
                                    # Get PDF URL
                                    url_link = None
                                    open_access = item.get("openAccessPdf")
                                    if open_access and open_access.get("url"):
                                        url_link = open_access["url"]
                                    
                                    paper = Paper(
                                        title=item.get("title", "No title"),
                                        authors=authors,
                                        abstract=abstract,
                                        year=item.get("year", 2024),
                                        journal=item.get("journal", {}).get("name", "Unknown Journal"),
                                        doi=doi,
                                        url=url_link,
                                        citations=item.get("citationCount"),
                                        source="semantic_scholar"
                                    )
                                    papers.append(paper)
                                    
                                except Exception as e:
                                    logging.error(f"Error parsing Semantic Scholar paper: {e}")
                                    continue
                        
                        # Rate limiting
                        await asyncio.sleep(0.2)
                        
                except Exception as e:
                    logging.error(f"Error in Semantic Scholar query '{search_query}': {e}")
                    continue
                            
        except Exception as e:
            logging.error(f"Error searching Semantic Scholar: {e}")
        
        return papers

    async def search_openalex(self, query: str, max_results: int = 100) -> List[Paper]:
        """Search OpenAlex API with query expansion"""
        papers = []
        session = await self.get_session()
        
        # Expand queries for comprehensive search
        expanded_queries = self.expand_queries(query)
        
        try:
            # Search each expanded query
            for search_query in expanded_queries[:6]:  # Limit for API performance
                try:
                    url = "https://api.openalex.org/works"
                    params = {
                        "search": search_query,
                        "per-page": min(max_results // len(expanded_queries[:6]), 50),
                        "filter": "type:article"
                    }
                    
                    async with session.get(url, params=params) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            for item in data.get("results", []):
                                try:
                                    authors = []
                                    for authorship in item.get("authorships", []):
                                        author = authorship.get("author", {})
                                        if author.get("display_name"):
                                            authors.append(author["display_name"])
                                    
                                    # Extract abstract
                                    inverted_abstract = item.get("abstract_inverted_index", {})
                                    abstract = self._reconstruct_abstract(inverted_abstract) if inverted_abstract else "No abstract available"
                                    
                                    paper = Paper(
                                        title=item.get("title", "No title"),
                                        authors=authors,
                                        abstract=abstract,
                                        year=item.get("publication_year", 2024),
                                        journal=item.get("host_venue", {}).get("display_name", "Unknown Journal"),
                                        doi=item.get("doi"),
                                        url=item.get("open_access", {}).get("oa_url"),
                                        citations=item.get("cited_by_count"),
                                        source="openalex"
                                    )
                                    papers.append(paper)
                                    
                                except Exception as e:
                                    logging.error(f"Error parsing OpenAlex paper: {e}")
                                    continue
                        
                        # Rate limiting
                        await asyncio.sleep(0.1)
                        
                except Exception as e:
                    logging.error(f"Error in OpenAlex query '{search_query}': {e}")
                    continue
                            
        except Exception as e:
            logging.error(f"Error searching OpenAlex: {e}")
        
        return papers

    def _reconstruct_abstract(self, inverted_index: Dict[str, List[int]]) -> str:
        """Reconstruct abstract from inverted index"""
        try:
            words = [""] * (max([max(positions) for positions in inverted_index.values()]) + 1)
            for word, positions in inverted_index.items():
                for pos in positions:
                    words[pos] = word
            return " ".join(words).strip()
        except:
            return "Abstract reconstruction failed"

# Initialize API client
api_client = AcademicAPIClient()

# Literature review generation
class LiteratureReviewGenerator:
    def __init__(self):
        self.llm_chat = LlmChat(
            api_key=os.environ.get('EMERGENT_LLM_KEY'),
            session_id="lit_review_session",
            system_message="You are an expert academic researcher specializing in writing comprehensive literature reviews with proper APA citations."
        ).with_model("openai", "gpt-4o")

    async def generate_review(self, query_title: str, papers: List[Paper]) -> LiteratureReview:
        """Generate comprehensive literature review"""
        try:
            # Step 1: Create embeddings and clusters
            texts = [f"{paper.title} {paper.abstract}" for paper in papers]
            embeddings = embedding_model.encode(texts)
            
            # Step 2: Cluster papers by themes
            n_clusters = min(8, len(papers) // 10 + 1)
            kmeans = KMeans(n_clusters=n_clusters, random_state=42)
            clusters = kmeans.fit_predict(embeddings)
            
            # Step 3: Generate theme-based summaries
            theme_summaries = []
            for cluster_id in range(n_clusters):
                cluster_papers = [papers[i] for i in range(len(papers)) if clusters[i] == cluster_id]
                if cluster_papers:
                    theme_summary = await self._summarize_theme(cluster_papers, cluster_id + 1)
                    theme_summaries.append(theme_summary)
            
            # Step 4: Generate final comprehensive review
            review_content = await self._generate_final_review(query_title, theme_summaries, papers)
            
            # Step 5: Format references
            references = self._format_references(papers)
            
            literature_review = LiteratureReview(
                query_title=query_title,
                papers_count=len(papers),
                review_content=review_content,
                references=references
            )
            
            # Save to database
            await db.literature_reviews.insert_one(literature_review.dict())
            
            return literature_review
            
        except Exception as e:
            logging.error(f"Error generating literature review: {e}")
            raise HTTPException(status_code=500, detail=f"Error generating review: {str(e)}")

    async def _summarize_theme(self, papers: List[Paper], theme_number: int) -> str:
        """Summarize papers within a theme"""
        paper_summaries = []
        for paper in papers[:15]:  # Limit to avoid token limits
            citation_key = f"({paper.authors[0].split(',')[0] if paper.authors else 'Unknown'}, {paper.year})"
            paper_summaries.append(f"- {paper.title} {citation_key}: {paper.abstract[:300]}...")
        
        prompt = f"""
        Summarize the following research papers that belong to Theme {theme_number}. 
        Write a coherent paragraph that synthesizes the key findings and themes.
        Include in-text citations in APA format (Author, Year).
        
        Papers:
        {chr(10).join(paper_summaries)}
        
        Write a synthesis paragraph (200-300 words):
        """
        
        user_message = UserMessage(text=prompt)
        response = await self.llm_chat.send_message(user_message)
        return response

    async def _generate_final_review(self, query_title: str, theme_summaries: List[str], papers: List[Paper]) -> str:
        """Generate final comprehensive literature review"""
        themes_text = "\n\n".join([f"### Theme {i+1}\n{summary}" for i, summary in enumerate(theme_summaries)])
        
        prompt = f"""
        Write a comprehensive 3-page literature review on the topic: "{query_title}"
        
        Based on the analysis of {len(papers)} research papers, synthesize the following thematic summaries into a coherent literature review with proper academic structure:

        {themes_text}

        Structure your review as follows:
        1. **Introduction** (1 paragraph): Overview of the research area and significance
        2. **Current State of Knowledge** (3-4 paragraphs): Synthesize the main themes and findings
        3. **Gaps and Future Directions** (1-2 paragraphs): Identify research gaps and opportunities
        4. **Conclusion** (1 paragraph): Summarize key insights

        Requirements:
        - Use APA in-text citations (Author, Year)
        - Write in academic tone with clear transitions
        - Approximately 800-1000 words
        - Focus on synthesis rather than just listing studies
        - Identify patterns, controversies, and gaps in the literature
        """
        
        user_message = UserMessage(text=prompt)
        response = await self.llm_chat.send_message(user_message)
        return response

    def _format_references(self, papers: List[Paper]) -> List[Dict[str, Any]]:
        """Format references in APA style"""
        references = []
        for paper in papers:
            # Format authors for APA
            if paper.authors:
                if len(paper.authors) == 1:
                    author_str = paper.authors[0]
                elif len(paper.authors) <= 7:
                    author_str = ", ".join(paper.authors[:-1]) + f", & {paper.authors[-1]}"
                else:
                    author_str = ", ".join(paper.authors[:6]) + f", ... {paper.authors[-1]}"
            else:
                author_str = "Unknown Author"
            
            # Format title (sentence case)
            title = paper.title
            if not title.endswith('.'):
                title += '.'
            
            # Format journal (italics placeholder)
            journal = f"*{paper.journal}*" if paper.journal != "Unknown Journal" else ""
            
            # Build reference
            reference = {
                "authors": author_str,
                "year": paper.year,
                "title": title,
                "journal": journal,
                "doi": paper.doi,
                "url": paper.url,
                "formatted": f"{author_str} ({paper.year}). {title} {journal}. {f'https://doi.org/{paper.doi}' if paper.doi else paper.url or ''}"
            }
            references.append(reference)
        
        return sorted(references, key=lambda x: x['authors'])

# Initialize review generator
review_generator = LiteratureReviewGenerator()

# API Routes
@api_router.post("/search-papers")
async def search_papers(query: ResearchQuery):
    """Search for research papers across multiple academic databases"""
    
    # Input validation
    if not query.title or len(query.title.strip()) < 5:
        raise HTTPException(
            status_code=422, 
            detail="Research topic must be at least 5 characters long"
        )
    
    # Clean up query
    query.title = query.title.strip()
    
    all_papers = []
    
    try:
        tasks = []
        per_source_limit = query.max_papers // len(query.sources)
        
        if "pubmed" in query.sources:
            tasks.append(api_client.search_pubmed(query.title, per_source_limit))
        if "semantic_scholar" in query.sources:
            tasks.append(api_client.search_semantic_scholar(query.title, per_source_limit))
        if "openalex" in query.sources:
            tasks.append(api_client.search_openalex(query.title, per_source_limit))
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, list):
                all_papers.extend(result)
            else:
                logging.error(f"Search task failed: {result}")
        
        # Filter by year if specified
        if query.year_range:
            all_papers = [p for p in all_papers if query.year_range[0] <= p.year <= query.year_range[1]]
        
        # Remove duplicates by title similarity and DOI
        unique_papers = []
        seen_titles = set()
        seen_dois = set()
        
        for paper in all_papers:
            # Check DOI first (most reliable)
            if paper.doi and paper.doi in seen_dois:
                continue
            if paper.doi:
                seen_dois.add(paper.doi)
            
            # Check title similarity
            title_normalized = re.sub(r'[^\w\s]', '', paper.title.lower()).strip()
            title_words = set(title_normalized.split())
            
            # Skip if very similar title already exists
            is_duplicate = False
            for seen_title in seen_titles:
                seen_words = set(seen_title.split())
                if len(title_words.intersection(seen_words)) / max(len(title_words), len(seen_words)) > 0.8:
                    is_duplicate = True
                    break
            
            if not is_duplicate and len(title_normalized) > 10:
                seen_titles.add(title_normalized)
                unique_papers.append(paper)
        
        # Sort by citation count (descending) then by year (descending)
        unique_papers.sort(key=lambda x: (x.citations or 0, x.year), reverse=True)
        
        # Limit to max_papers
        final_papers = unique_papers[:query.max_papers]
        
        # Store papers in database
        for paper in final_papers:
            await db.papers.replace_one(
                {"title": paper.title, "source": paper.source},
                paper.dict(),
                upsert=True
            )
        
        # Log expanded queries for debugging
        if final_papers:
            sample_queries = api_client.expand_queries(query.title)
            logging.info(f"Query '{query.title}' expanded to: {sample_queries[:5]}...")
        
        return {
            "query": query.title,
            "total_found": len(final_papers),
            "papers": final_papers,
            "sources_searched": query.sources,
            "search_strategy": "multi-query expansion with deduplication"
        }
        
    except Exception as e:
        logging.error(f"Error in search_papers: {e}")
        raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")

@api_router.post("/generate-review")
async def generate_literature_review(request: ReviewRequest):
    """Generate comprehensive literature review from papers"""
    
    # Input validation
    if not request.query_title or len(request.query_title.strip()) < 5:
        raise HTTPException(
            status_code=422,
            detail="Query title must be at least 5 characters long"
        )
    
    if not request.papers or len(request.papers) < 3:
        raise HTTPException(
            status_code=422,
            detail="At least 3 papers are required to generate a meaningful literature review"
        )
    
    try:
        review = await review_generator.generate_review(request.query_title, request.papers)
        return review
    except Exception as e:
        logging.error(f"Error generating literature review: {e}")
        raise HTTPException(status_code=500, detail=f"Review generation failed: {str(e)}")

@api_router.get("/reviews")
async def get_reviews():
    """Get all generated literature reviews"""
    reviews = await db.literature_reviews.find().sort("created_at", -1).to_list(100)
    return [LiteratureReview(**review) for review in reviews]

@api_router.get("/reviews/{review_id}")
async def get_review(review_id: str):
    """Get specific literature review"""
    review = await db.literature_reviews.find_one({"id": review_id})
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return LiteratureReview(**review)

@api_router.get("/")
async def root():
    return {"message": "Research Literature Review Assistant API - Built for Researchers with Love ❤️"}

# Include router
app.include_router(api_router)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_event():
    await api_client.close_session()
    client.close()