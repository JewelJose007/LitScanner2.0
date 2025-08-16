import requests
import sys
import json
import time
import concurrent.futures
from datetime import datetime

class ResearchAssistantAPITester:
    def __init__(self, base_url="https://7abf3c4a-34a5-4355-aab4-64dbe782e36f.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details=""):
        """Log test results"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED")
        else:
            print(f"❌ {name} - FAILED: {details}")
        
        self.test_results.append({
            "name": name,
            "success": success,
            "details": details,
            "timestamp": datetime.now().isoformat()
        })

    def test_root_endpoint(self):
        """Test GET /api/ endpoint"""
        try:
            response = requests.get(f"{self.api_url}/", timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                if "message" in data and "Research Literature Review Assistant" in data["message"]:
                    self.log_test("Root Endpoint", True)
                    return True
                else:
                    self.log_test("Root Endpoint", False, f"Unexpected response: {data}")
                    return False
            else:
                self.log_test("Root Endpoint", False, f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Root Endpoint", False, f"Exception: {str(e)}")
            return False

    def test_search_papers(self, query="machine learning in healthcare", max_papers=20):
        """Test POST /api/search-papers endpoint"""
        try:
            payload = {
                "title": query,
                "max_papers": max_papers,
                "sources": ["pubmed", "semantic_scholar", "openalex"]
            }
            
            print(f"🔍 Searching for papers with query: '{query}'...")
            response = requests.post(
                f"{self.api_url}/search-papers", 
                json=payload, 
                timeout=90  # Academic APIs can be slow
            )
            
            if response.status_code == 200:
                data = response.json()
                
                # Validate response structure
                required_fields = ["query", "total_found", "papers", "sources_searched"]
                missing_fields = [field for field in required_fields if field not in data]
                
                if missing_fields:
                    self.log_test("Search Papers - Structure", False, f"Missing fields: {missing_fields}")
                    return False, None
                
                papers = data.get("papers", [])
                total_found = data.get("total_found", 0)
                
                if total_found > 0 and len(papers) > 0:
                    # Validate paper structure
                    first_paper = papers[0]
                    paper_fields = ["id", "title", "authors", "abstract", "year", "journal", "source"]
                    missing_paper_fields = [field for field in paper_fields if field not in first_paper]
                    
                    if missing_paper_fields:
                        self.log_test("Search Papers - Paper Structure", False, f"Missing paper fields: {missing_paper_fields}")
                        return False, None
                    
                    self.log_test("Search Papers", True, f"Found {total_found} papers, returned {len(papers)}")
                    return True, data
                else:
                    self.log_test("Search Papers", False, "No papers found")
                    return False, None
            else:
                self.log_test("Search Papers", False, f"Status code: {response.status_code}, Response: {response.text}")
                return False, None
                
        except Exception as e:
            self.log_test("Search Papers", False, f"Exception: {str(e)}")
            return False, None

    def test_generate_review(self, query_title, papers):
        """Test POST /api/generate-review endpoint"""
        if not papers:
            self.log_test("Generate Review", False, "No papers provided")
            return False, None
            
        try:
            # Use only first 5 papers to avoid token limits
            limited_papers = papers[:5]
            
            payload = {
                "query_title": query_title,
                "papers": limited_papers
            }
            
            print(f"📝 Generating literature review for {len(limited_papers)} papers...")
            response = requests.post(
                f"{self.api_url}/generate-review", 
                json=payload, 
                timeout=120  # LLM generation can take time
            )
            
            if response.status_code == 200:
                data = response.json()
                
                # Validate review structure
                required_fields = ["id", "query_title", "papers_count", "review_content", "references", "created_at"]
                missing_fields = [field for field in required_fields if field not in data]
                
                if missing_fields:
                    self.log_test("Generate Review - Structure", False, f"Missing fields: {missing_fields}")
                    return False, None
                
                review_content = data.get("review_content", "")
                references = data.get("references", [])
                
                if len(review_content) > 100 and len(references) > 0:
                    self.log_test("Generate Review", True, f"Generated review with {len(review_content)} characters and {len(references)} references")
                    return True, data
                else:
                    self.log_test("Generate Review", False, f"Review too short ({len(review_content)} chars) or no references ({len(references)})")
                    return False, None
            else:
                self.log_test("Generate Review", False, f"Status code: {response.status_code}, Response: {response.text}")
                return False, None
                
        except Exception as e:
            self.log_test("Generate Review", False, f"Exception: {str(e)}")
            return False, None

    def test_get_reviews(self):
        """Test GET /api/reviews endpoint"""
        try:
            response = requests.get(f"{self.api_url}/reviews", timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                
                if isinstance(data, list):
                    self.log_test("Get Reviews", True, f"Retrieved {len(data)} reviews")
                    return True, data
                else:
                    self.log_test("Get Reviews", False, f"Expected list, got: {type(data)}")
                    return False, None
            else:
                self.log_test("Get Reviews", False, f"Status code: {response.status_code}")
                return False, None
                
        except Exception as e:
            self.log_test("Get Reviews", False, f"Exception: {str(e)}")
            return False, None

    def test_get_specific_review(self, review_id):
        """Test GET /api/reviews/{review_id} endpoint"""
        if not review_id:
            self.log_test("Get Specific Review", False, "No review ID provided")
            return False
            
        try:
            response = requests.get(f"{self.api_url}/reviews/{review_id}", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                if "id" in data and data["id"] == review_id:
                    self.log_test("Get Specific Review", True)
                    return True
                else:
                    self.log_test("Get Specific Review", False, f"ID mismatch or missing")
                    return False
            elif response.status_code == 404:
                self.log_test("Get Specific Review", True, "Correctly returned 404 for non-existent review")
                return True
            else:
                self.log_test("Get Specific Review", False, f"Status code: {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Get Specific Review", False, f"Exception: {str(e)}")
            return False

    def test_query_expansion_functionality(self):
        """Test the enhanced query expansion with complex titles"""
        complex_queries = [
            "Out of Pocket Expenditure and Retail Market Price: An extensive analysis on Indian Pharmaceutical Markets",
            "Machine Learning Applications in Medical Diagnosis: A Systematic Review",
            "Climate Change Impact on Biodiversity: Policy Analysis and Future Directions",
            "COVID-19 Vaccine Efficacy and Safety: Meta-analysis of Clinical Trials"
        ]
        
        for query in complex_queries:
            try:
                payload = {
                    "title": query,
                    "max_papers": 50,
                    "sources": ["pubmed", "semantic_scholar"]
                }
                
                print(f"🔍 Testing query expansion for: '{query[:50]}...'")
                response = requests.post(
                    f"{self.api_url}/search-papers", 
                    json=payload, 
                    timeout=60
                )
                
                if response.status_code == 200:
                    data = response.json()
                    
                    # Check if search strategy indicates expansion
                    search_strategy = data.get("search_strategy", "")
                    if "expansion" in search_strategy.lower():
                        self.log_test(f"Query Expansion - {query[:30]}...", True, f"Strategy: {search_strategy}")
                    else:
                        self.log_test(f"Query Expansion - {query[:30]}...", False, f"No expansion detected: {search_strategy}")
                else:
                    self.log_test(f"Query Expansion - {query[:30]}...", False, f"Status: {response.status_code}")
                    
            except Exception as e:
                self.log_test(f"Query Expansion - {query[:30]}...", False, f"Exception: {str(e)}")

    def test_deduplication_functionality(self):
        """Test deduplication by DOI and title similarity"""
        try:
            # Use a query likely to return duplicates
            payload = {
                "title": "COVID-19 vaccine effectiveness",
                "max_papers": 100,
                "sources": ["pubmed", "semantic_scholar", "openalex"]
            }
            
            print("🔍 Testing deduplication functionality...")
            response = requests.post(
                f"{self.api_url}/search-papers", 
                json=payload, 
                timeout=90
            )
            
            if response.status_code == 200:
                data = response.json()
                papers = data.get("papers", [])
                
                # Check for duplicate DOIs
                dois = [p.get("doi") for p in papers if p.get("doi")]
                unique_dois = set(dois)
                
                # Check for similar titles
                titles = [p.get("title", "").lower() for p in papers]
                
                if len(dois) == len(unique_dois):
                    self.log_test("Deduplication - DOI", True, f"No duplicate DOIs found in {len(papers)} papers")
                else:
                    self.log_test("Deduplication - DOI", False, f"Found {len(dois) - len(unique_dois)} duplicate DOIs")
                
                # Basic title similarity check
                similar_count = 0
                for i, title1 in enumerate(titles):
                    for j, title2 in enumerate(titles[i+1:], i+1):
                        if len(title1) > 10 and len(title2) > 10:
                            words1 = set(title1.split())
                            words2 = set(title2.split())
                            similarity = len(words1.intersection(words2)) / max(len(words1), len(words2))
                            if similarity > 0.8:
                                similar_count += 1
                
                if similar_count == 0:
                    self.log_test("Deduplication - Title Similarity", True, "No highly similar titles found")
                else:
                    self.log_test("Deduplication - Title Similarity", False, f"Found {similar_count} similar title pairs")
                    
            else:
                self.log_test("Deduplication Test", False, f"Status: {response.status_code}")
                
        except Exception as e:
            self.log_test("Deduplication Test", False, f"Exception: {str(e)}")

    def test_input_validation(self):
        """Test comprehensive input validation"""
        
        # Test 1: Empty query
        try:
            response = requests.post(f"{self.api_url}/search-papers", json={"title": ""}, timeout=10)
            if response.status_code == 422:
                self.log_test("Input Validation - Empty Query", True)
            else:
                self.log_test("Input Validation - Empty Query", False, f"Expected 422, got {response.status_code}")
        except Exception as e:
            self.log_test("Input Validation - Empty Query", False, f"Exception: {str(e)}")
        
        # Test 2: Short query (less than 5 chars)
        try:
            response = requests.post(f"{self.api_url}/search-papers", json={"title": "AI"}, timeout=10)
            if response.status_code == 422:
                self.log_test("Input Validation - Short Query", True)
            else:
                self.log_test("Input Validation - Short Query", False, f"Expected 422, got {response.status_code}")
        except Exception as e:
            self.log_test("Input Validation - Short Query", False, f"Exception: {str(e)}")
        
        # Test 3: Review generation with insufficient papers
        try:
            response = requests.post(f"{self.api_url}/generate-review", 
                                   json={"query_title": "test query", "papers": []}, timeout=10)
            if response.status_code == 422:
                self.log_test("Input Validation - No Papers", True)
            else:
                self.log_test("Input Validation - No Papers", False, f"Expected 422, got {response.status_code}")
        except Exception as e:
            self.log_test("Input Validation - No Papers", False, f"Exception: {str(e)}")
        
        # Test 4: Review generation with insufficient papers (less than 3)
        try:
            mock_papers = [
                {"id": "1", "title": "Test Paper 1", "authors": ["Author 1"], "abstract": "Test abstract", 
                 "year": 2023, "journal": "Test Journal", "source": "test"},
                {"id": "2", "title": "Test Paper 2", "authors": ["Author 2"], "abstract": "Test abstract", 
                 "year": 2023, "journal": "Test Journal", "source": "test"}
            ]
            response = requests.post(f"{self.api_url}/generate-review", 
                                   json={"query_title": "test query", "papers": mock_papers}, timeout=10)
            if response.status_code == 422:
                self.log_test("Input Validation - Insufficient Papers", True)
            else:
                self.log_test("Input Validation - Insufficient Papers", False, f"Expected 422, got {response.status_code}")
        except Exception as e:
            self.log_test("Input Validation - Insufficient Papers", False, f"Exception: {str(e)}")

    def test_concurrent_requests(self):
        """Test performance with multiple concurrent requests"""
        def make_search_request(query_suffix):
            try:
                payload = {
                    "title": f"machine learning {query_suffix}",
                    "max_papers": 20,
                    "sources": ["semantic_scholar"]
                }
                response = requests.post(f"{self.api_url}/search-papers", json=payload, timeout=30)
                return response.status_code == 200
            except:
                return False
        
        try:
            print("🔄 Testing concurrent requests...")
            with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
                futures = [executor.submit(make_search_request, f"test{i}") for i in range(3)]
                results = [future.result() for future in concurrent.futures.as_completed(futures)]
            
            success_count = sum(results)
            if success_count >= 2:  # Allow for some failures due to rate limiting
                self.log_test("Concurrent Requests", True, f"{success_count}/3 requests succeeded")
            else:
                self.log_test("Concurrent Requests", False, f"Only {success_count}/3 requests succeeded")
                
        except Exception as e:
            self.log_test("Concurrent Requests", False, f"Exception: {str(e)}")

    def test_api_integrations(self):
        """Test individual API integrations"""
        apis_to_test = ["pubmed", "semantic_scholar", "openalex"]
        
        for api_source in apis_to_test:
            try:
                payload = {
                    "title": "machine learning healthcare",
                    "max_papers": 10,
                    "sources": [api_source]
                }
                
                print(f"🔗 Testing {api_source} API integration...")
                response = requests.post(f"{self.api_url}/search-papers", json=payload, timeout=45)
                
                if response.status_code == 200:
                    data = response.json()
                    papers = data.get("papers", [])
                    
                    # Check if papers are from the correct source
                    source_papers = [p for p in papers if p.get("source") == api_source]
                    
                    if len(source_papers) > 0:
                        self.log_test(f"API Integration - {api_source}", True, f"Retrieved {len(source_papers)} papers")
                    else:
                        self.log_test(f"API Integration - {api_source}", False, "No papers from this source")
                else:
                    self.log_test(f"API Integration - {api_source}", False, f"Status: {response.status_code}")
                    
            except Exception as e:
                self.log_test(f"API Integration - {api_source}", False, f"Exception: {str(e)}")

    def test_apa_formatting(self):
        """Test APA formatting in generated reviews"""
        try:
            # First get some papers
            search_payload = {
                "title": "artificial intelligence ethics",
                "max_papers": 5,
                "sources": ["semantic_scholar"]
            }
            
            search_response = requests.post(f"{self.api_url}/search-papers", json=search_payload, timeout=30)
            
            if search_response.status_code == 200:
                search_data = search_response.json()
                papers = search_data.get("papers", [])
                
                if len(papers) >= 3:
                    # Generate review
                    review_payload = {
                        "query_title": "artificial intelligence ethics",
                        "papers": papers[:5]
                    }
                    
                    print("📝 Testing APA formatting in review generation...")
                    review_response = requests.post(f"{self.api_url}/generate-review", 
                                                  json=review_payload, timeout=60)
                    
                    if review_response.status_code == 200:
                        review_data = review_response.json()
                        references = review_data.get("references", [])
                        
                        # Check APA formatting patterns
                        apa_patterns_found = 0
                        for ref in references:
                            formatted_ref = ref.get("formatted", "")
                            # Look for basic APA patterns: Author (Year). Title.
                            if "(" in formatted_ref and ")" in formatted_ref and "." in formatted_ref:
                                apa_patterns_found += 1
                        
                        if apa_patterns_found > 0:
                            self.log_test("APA Formatting", True, f"{apa_patterns_found}/{len(references)} references properly formatted")
                        else:
                            self.log_test("APA Formatting", False, "No proper APA formatting detected")
                    else:
                        self.log_test("APA Formatting", False, f"Review generation failed: {review_response.status_code}")
                else:
                    self.log_test("APA Formatting", False, "Insufficient papers for review generation")
            else:
                self.log_test("APA Formatting", False, f"Search failed: {search_response.status_code}")
                
        except Exception as e:
            self.log_test("APA Formatting", False, f"Exception: {str(e)}")

    def test_error_handling(self):
        """Test comprehensive error handling"""
        
        # Test empty search query
        try:
            response = requests.post(f"{self.api_url}/search-papers", json={"title": ""}, timeout=10)
            if response.status_code in [400, 422]:
                self.log_test("Error Handling - Empty Query", True)
            else:
                self.log_test("Error Handling - Empty Query", False, f"Expected 400/422, got {response.status_code}")
        except Exception as e:
            self.log_test("Error Handling - Empty Query", False, f"Exception: {str(e)}")
        
        # Test invalid review generation
        try:
            response = requests.post(f"{self.api_url}/generate-review", json={"query_title": "test", "papers": []}, timeout=10)
            if response.status_code in [400, 422, 500]:
                self.log_test("Error Handling - Empty Papers", True)
            else:
                self.log_test("Error Handling - Empty Papers", False, f"Expected error status, got {response.status_code}")
        except Exception as e:
            self.log_test("Error Handling - Empty Papers", False, f"Exception: {str(e)}")
        
        # Test malformed request
        try:
            response = requests.post(f"{self.api_url}/search-papers", json={"invalid_field": "test"}, timeout=10)
            if response.status_code in [400, 422]:
                self.log_test("Error Handling - Malformed Request", True)
            else:
                self.log_test("Error Handling - Malformed Request", False, f"Expected 400/422, got {response.status_code}")
        except Exception as e:
            self.log_test("Error Handling - Malformed Request", False, f"Exception: {str(e)}")

    def run_comprehensive_test(self):
        """Run all tests in sequence"""
        print("🚀 Starting Research Literature Review Assistant API Tests")
        print(f"📍 Testing against: {self.base_url}")
        print("=" * 80)
        
        # Test 1: Root endpoint
        if not self.test_root_endpoint():
            print("❌ Root endpoint failed - stopping tests")
            return self.generate_report()
        
        # Test 2: Input validation (run early to catch basic issues)
        self.test_input_validation()
        
        # Test 3: Enhanced query expansion functionality
        self.test_query_expansion_functionality()
        
        # Test 4: API integrations
        self.test_api_integrations()
        
        # Test 5: Search papers with deduplication
        search_success, search_data = self.test_search_papers()
        if search_success:
            papers = search_data.get("papers", [])
            # Test deduplication
            self.test_deduplication_functionality()
        else:
            print("❌ Search papers failed - continuing with other tests")
            papers = []
        
        # Test 6: Generate review (if we have papers)
        review_success, review_data = False, None
        if papers:
            review_success, review_data = self.test_generate_review("machine learning in healthcare", papers)
        
        # Test 7: APA formatting
        self.test_apa_formatting()
        
        # Test 8: Get all reviews
        reviews_success, reviews_data = self.test_get_reviews()
        
        # Test 9: Get specific review (if we have a review)
        if review_success and review_data:
            self.test_get_specific_review(review_data.get("id"))
        elif reviews_success and reviews_data and len(reviews_data) > 0:
            self.test_get_specific_review(reviews_data[0].get("id"))
        else:
            # Test with non-existent ID
            self.test_get_specific_review("non-existent-id")
        
        # Test 10: Concurrent requests (performance test)
        self.test_concurrent_requests()
        
        # Test 11: Error handling
        self.test_error_handling()
        
        return self.generate_report()

    def generate_report(self):
        """Generate final test report"""
        print("\n" + "=" * 60)
        print("📊 TEST SUMMARY")
        print("=" * 60)
        print(f"Total Tests: {self.tests_run}")
        print(f"Passed: {self.tests_passed}")
        print(f"Failed: {self.tests_run - self.tests_passed}")
        print(f"Success Rate: {(self.tests_passed/self.tests_run*100):.1f}%" if self.tests_run > 0 else "0%")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return 0
        else:
            print("⚠️  Some tests failed. Check the details above.")
            return 1

def main():
    tester = ResearchAssistantAPITester()
    return tester.run_comprehensive_test()

if __name__ == "__main__":
    sys.exit(main())