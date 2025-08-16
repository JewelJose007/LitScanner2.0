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

    def test_error_handling(self):
        """Test error handling with invalid requests"""
        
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

    def run_comprehensive_test(self):
        """Run all tests in sequence"""
        print("🚀 Starting Research Literature Review Assistant API Tests")
        print(f"📍 Testing against: {self.base_url}")
        print("=" * 60)
        
        # Test 1: Root endpoint
        if not self.test_root_endpoint():
            print("❌ Root endpoint failed - stopping tests")
            return self.generate_report()
        
        # Test 2: Search papers
        search_success, search_data = self.test_search_papers()
        if not search_success:
            print("❌ Search papers failed - continuing with other tests")
            papers = []
        else:
            papers = search_data.get("papers", [])
        
        # Test 3: Generate review (if we have papers)
        review_success, review_data = False, None
        if papers:
            review_success, review_data = self.test_generate_review("machine learning in healthcare", papers)
        
        # Test 4: Get all reviews
        reviews_success, reviews_data = self.test_get_reviews()
        
        # Test 5: Get specific review (if we have a review)
        if review_success and review_data:
            self.test_get_specific_review(review_data.get("id"))
        elif reviews_success and reviews_data and len(reviews_data) > 0:
            self.test_get_specific_review(reviews_data[0].get("id"))
        else:
            # Test with non-existent ID
            self.test_get_specific_review("non-existent-id")
        
        # Test 6: Error handling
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