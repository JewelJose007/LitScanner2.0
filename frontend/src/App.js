import React, { useState, useEffect } from "react";
import "./App.css";
import axios from "axios";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./components/ui/card";
import { Button } from "./components/ui/button";
import { Input } from "./components/ui/input";
import { Label } from "./components/ui/label";
import { Textarea } from "./components/ui/textarea";
import { Badge } from "./components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./components/ui/tabs";
import { Progress } from "./components/ui/progress";
import { Separator } from "./components/ui/separator";
import { ScrollArea } from "./components/ui/scroll-area";
import { Alert, AlertDescription } from "./components/ui/alert";
import { 
  Search, 
  BookOpen, 
  FileText, 
  Download, 
  Heart, 
  Lightbulb,
  Users,
  Calendar,
  ExternalLink,
  Loader2,
  CheckCircle,
  AlertCircle
} from "lucide-react";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function App() {
  const [searchQuery, setSearchQuery] = useState("");
  const [papers, setPapers] = useState([]);
  const [isSearching, setIsSearching] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [searchProgress, setSearchProgress] = useState(0);
  const [currentReview, setCurrentReview] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [activeTab, setActiveTab] = useState("search");
  const [searchResults, setSearchResults] = useState(null);

  useEffect(() => {
    fetchReviews();
  }, []);

  const fetchReviews = async () => {
    try {
      const response = await axios.get(`${API}/reviews`);
      setReviews(response.data);
    } catch (error) {
      console.error("Error fetching reviews:", error);
    }
  };

  const searchPapers = async () => {
    if (!searchQuery.trim()) return;
    
    setIsSearching(true);
    setSearchProgress(0);
    setPapers([]);
    setSearchResults(null);

    try {
      // Simulate progress
      const progressInterval = setInterval(() => {
        setSearchProgress(prev => Math.min(prev + 10, 90));
      }, 500);

      const response = await axios.post(`${API}/search-papers`, {
        title: searchQuery,
        max_papers: 100,
        sources: ["pubmed", "semantic_scholar", "openalex"]
      });

      clearInterval(progressInterval);
      setSearchProgress(100);
      
      setPapers(response.data.papers);
      setSearchResults(response.data);
      setActiveTab("results");
      
    } catch (error) {
      console.error("Error searching papers:", error);
      setSearchResults({ error: "Failed to search papers. Please try again." });
    } finally {
      setIsSearching(false);
    }
  };

  const generateReview = async () => {
    if (!papers.length) return;
    
    setIsGenerating(true);
    
    try {
      const response = await axios.post(`${API}/generate-review`, {
        query_title: searchQuery,
        papers: papers
      });
      
      setCurrentReview(response.data);
      setActiveTab("review");
      await fetchReviews();
      
    } catch (error) {
      console.error("Error generating review:", error);
    } finally {
      setIsGenerating(false);
    }
  };

  const formatReviewContent = (content) => {
    // Simple formatting for paragraphs and headings
    return content
      .split('\n\n')
      .map((paragraph, index) => {
        if (paragraph.startsWith('### ') || paragraph.startsWith('## ')) {
          return <h3 key={index} className="text-xl font-semibold mt-6 mb-3 text-gray-800">{paragraph.replace(/#{2,3} /, '')}</h3>;
        } else if (paragraph.startsWith('**') && paragraph.endsWith('**')) {
          return <h4 key={index} className="text-lg font-medium mt-4 mb-2 text-gray-700">{paragraph.replace(/\*\*/g, '')}</h4>;
        }
        return <p key={index} className="mb-4 text-gray-600 leading-relaxed">{paragraph}</p>;
      });
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 via-indigo-50 to-purple-50">
      {/* Header */}
      <header className="bg-white shadow-sm border-b border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              <div className="p-2 bg-gradient-to-r from-blue-600 to-purple-600 rounded-lg">
                <BookOpen className="h-8 w-8 text-white" />
              </div>
              <div>
                <h1 className="text-2xl font-bold text-gray-900">
                  Research Literature Review Assistant
                </h1>
                <p className="text-sm text-gray-600 flex items-center gap-1">
                  Built for Researchers with Love <Heart className="h-4 w-4 text-red-500 fill-current" />
                </p>
              </div>
            </div>
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
          <TabsList className="grid w-full grid-cols-4 mb-8">
            <TabsTrigger value="search" className="flex items-center gap-2">
              <Search className="h-4 w-4" />
              Search
            </TabsTrigger>
            <TabsTrigger value="results" className="flex items-center gap-2">
              <FileText className="h-4 w-4" />
              Results ({papers.length})
            </TabsTrigger>
            <TabsTrigger value="review" className="flex items-center gap-2">
              <Lightbulb className="h-4 w-4" />
              Review
            </TabsTrigger>
            <TabsTrigger value="history" className="flex items-center gap-2">
              <BookOpen className="h-4 w-4" />
              History
            </TabsTrigger>
          </TabsList>

          {/* Search Tab */}
          <TabsContent value="search" className="space-y-6">
            <Card className="border-0 shadow-lg bg-white/70 backdrop-blur-sm">
              <CardHeader className="text-center pb-6">
                <CardTitle className="text-3xl font-bold bg-gradient-to-r from-blue-600 to-purple-600 bg-clip-text text-transparent">
                  Generate Comprehensive Literature Reviews
                </CardTitle>
                <CardDescription className="text-lg text-gray-600 max-w-2xl mx-auto">
                  Enter your research topic and we'll search thousands of academic papers to create a detailed literature review with proper citations
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="space-y-2">
                  <Label htmlFor="search-query" className="text-lg font-medium">Research Topic</Label>
                  <Textarea
                    id="search-query"
                    placeholder="e.g., 'Machine learning applications in medical diagnosis' or 'Climate change impact on biodiversity'"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    className="min-h-[100px] text-lg resize-none"
                    onKeyPress={(e) => {
                      if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        searchPapers();
                      }
                    }}
                  />
                </div>
                
                <div className="flex flex-col sm:flex-row gap-4 justify-center">
                  <Button 
                    onClick={searchPapers} 
                    disabled={isSearching || !searchQuery.trim()}
                    className="bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700 text-white px-8 py-6 text-lg font-medium"
                    size="lg"
                  >
                    {isSearching ? (
                      <>
                        <Loader2 className="mr-2 h-5 w-5 animate-spin" />
                        Searching Academic Databases...
                      </>
                    ) : (
                      <>
                        <Search className="mr-2 h-5 w-5" />
                        Search & Analyze Papers
                      </>
                    )}
                  </Button>
                </div>

                {isSearching && (
                  <div className="space-y-3">
                    <div className="flex justify-between text-sm text-gray-600">
                      <span>Searching PubMed, Semantic Scholar, OpenAlex...</span>
                      <span>{searchProgress}%</span>
                    </div>
                    <Progress value={searchProgress} className="h-2" />
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-6">
                  <Card className="border border-blue-200 bg-blue-50/50">
                    <CardContent className="p-4 text-center">
                      <div className="p-2 bg-blue-100 rounded-full inline-block mb-2">
                        <Search className="h-6 w-6 text-blue-600" />
                      </div>
                      <h3 className="font-semibold text-blue-900">Free Academic Search</h3>
                      <p className="text-sm text-blue-700">Access millions of papers from PubMed, Semantic Scholar & OpenAlex</p>
                    </CardContent>
                  </Card>
                  
                  <Card className="border border-purple-200 bg-purple-50/50">
                    <CardContent className="p-4 text-center">
                      <div className="p-2 bg-purple-100 rounded-full inline-block mb-2">
                        <Lightbulb className="h-6 w-6 text-purple-600" />
                      </div>
                      <h3 className="font-semibold text-purple-900">AI-Powered Analysis</h3>
                      <p className="text-sm text-purple-700">Advanced clustering and synthesis using state-of-the-art LLMs</p>
                    </CardContent>
                  </Card>
                  
                  <Card className="border border-green-200 bg-green-50/50">
                    <CardContent className="p-4 text-center">
                      <div className="p-2 bg-green-100 rounded-full inline-block mb-2">
                        <FileText className="h-6 w-6 text-green-600" />
                      </div>
                      <h3 className="font-semibold text-green-900">APA Format</h3>
                      <p className="text-sm text-green-700">Properly formatted citations and references following APA-7 guidelines</p>
                    </CardContent>
                  </Card>
                </div>
              </CardContent>
            </Card>
          </TabsContent>

          {/* Results Tab */}
          <TabsContent value="results" className="space-y-6">
            {searchResults && (
              <Card className="border-0 shadow-lg">
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div>
                      <CardTitle className="flex items-center gap-2">
                        <CheckCircle className="h-5 w-5 text-green-600" />
                        Search Results
                      </CardTitle>
                      <CardDescription>
                        Found {searchResults.total_found} papers for "{searchResults.query}"
                      </CardDescription>
                    </div>
                    <Button 
                      onClick={generateReview}
                      disabled={isGenerating || !papers.length}
                      className="bg-gradient-to-r from-green-600 to-blue-600 hover:from-green-700 hover:to-blue-700"
                    >
                      {isGenerating ? (
                        <>
                          <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                          Generating Review...
                        </>
                      ) : (
                        <>
                          <Lightbulb className="mr-2 h-4 w-4" />
                          Generate Literature Review
                        </>
                      )}
                    </Button>
                  </div>
                </CardHeader>
                <CardContent>
                  {searchResults.error ? (
                    <Alert>
                      <AlertCircle className="h-4 w-4" />
                      <AlertDescription>{searchResults.error}</AlertDescription>
                    </Alert>
                  ) : (
                    <ScrollArea className="h-[600px] pr-4">
                      <div className="space-y-4">
                        {papers.map((paper, index) => (
                          <Card key={index} className="border border-gray-200 hover:shadow-md transition-shadow">
                            <CardContent className="p-4">
                              <div className="space-y-3">
                                <div className="flex items-start justify-between">
                                  <h3 className="font-semibold text-gray-900 leading-tight pr-4">
                                    {paper.title}
                                  </h3>
                                  <Badge variant="outline" className="shrink-0">
                                    {paper.source}
                                  </Badge>
                                </div>
                                
                                <div className="flex items-center gap-4 text-sm text-gray-600">
                                  <div className="flex items-center gap-1">
                                    <Users className="h-4 w-4" />
                                    {paper.authors.slice(0, 3).join(", ")}
                                    {paper.authors.length > 3 && " et al."}
                                  </div>
                                  <div className="flex items-center gap-1">
                                    <Calendar className="h-4 w-4" />
                                    {paper.year}
                                  </div>
                                  {paper.citations && (
                                    <Badge variant="secondary">
                                      {paper.citations} citations
                                    </Badge>
                                  )}
                                </div>
                                
                                <p className="text-gray-700 text-sm leading-relaxed">
                                  {paper.abstract.length > 300 
                                    ? `${paper.abstract.substring(0, 300)}...`
                                    : paper.abstract
                                  }
                                </p>
                                
                                <div className="flex items-center justify-between">
                                  <p className="text-sm font-medium text-gray-600">
                                    {paper.journal}
                                  </p>
                                  {(paper.url || paper.doi) && (
                                    <Button variant="ghost" size="sm" className="text-blue-600 hover:text-blue-800">
                                      <ExternalLink className="h-4 w-4 mr-1" />
                                      View Paper
                                    </Button>
                                  )}
                                </div>
                              </div>
                            </CardContent>
                          </Card>
                        ))}
                      </div>
                    </ScrollArea>
                  )}
                </CardContent>
              </Card>
            )}
          </TabsContent>

          {/* Review Tab */}
          <TabsContent value="review" className="space-y-6">
            {currentReview ? (
              <Card className="border-0 shadow-lg">
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div>
                      <CardTitle className="text-2xl">Literature Review</CardTitle>
                      <CardDescription>
                        {currentReview.query_title} • {currentReview.papers_count} papers analyzed
                      </CardDescription>
                    </div>
                    <div className="flex gap-2">
                      <Button variant="outline">
                        <Download className="mr-2 h-4 w-4" />
                        Export PDF
                      </Button>
                    </div>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="prose max-w-none">
                    <div className="bg-gray-50 p-6 rounded-lg mb-6">
                      {formatReviewContent(currentReview.review_content)}
                    </div>
                    
                    <Separator className="my-6" />
                    
                    <div>
                      <h3 className="text-xl font-semibold mb-4">References</h3>
                      <div className="space-y-2">
                        {currentReview.references.map((ref, index) => (
                          <p key={index} className="text-sm text-gray-700 pl-4 -indent-4">
                            {ref.formatted}
                          </p>
                        ))}
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ) : (
              <Card className="border-0 shadow-lg">
                <CardContent className="text-center py-12">
                  <BookOpen className="h-12 w-12 text-gray-400 mx-auto mb-4" />
                  <h3 className="text-lg font-medium text-gray-900 mb-2">No Review Generated Yet</h3>
                  <p className="text-gray-600">Search for papers first, then generate your literature review</p>
                </CardContent>
              </Card>
            )}
          </TabsContent>

          {/* History Tab */}
          <TabsContent value="history" className="space-y-6">
            <Card className="border-0 shadow-lg">
              <CardHeader>
                <CardTitle>Previous Literature Reviews</CardTitle>
                <CardDescription>Access your previously generated reviews</CardDescription>
              </CardHeader>
              <CardContent>
                {reviews.length > 0 ? (
                  <div className="space-y-4">
                    {reviews.map((review) => (
                      <Card key={review.id} className="border border-gray-200 hover:shadow-md transition-shadow cursor-pointer" 
                            onClick={() => {setCurrentReview(review); setActiveTab("review");}}>
                        <CardContent className="p-4">
                          <div className="flex items-center justify-between">
                            <div>
                              <h3 className="font-semibold text-gray-900">{review.query_title}</h3>
                              <p className="text-sm text-gray-600">
                                {review.papers_count} papers • {new Date(review.created_at).toLocaleDateString()}
                              </p>
                            </div>
                            <Button variant="ghost" size="sm">
                              View Review
                            </Button>
                          </div>
                        </CardContent>
                      </Card>
                    ))}
                  </div>
                ) : (
                  <div className="text-center py-8">
                    <BookOpen className="h-12 w-12 text-gray-400 mx-auto mb-4" />
                    <p className="text-gray-600">No reviews generated yet</p>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>
    </div>
  );
}

export default App;