#!/usr/bin/env python3
"""
RAG Query Tool
Search the indexed knowledge base
"""

import argparse
import json
from pathlib import Path
import pickle
import yaml

try:
    import faiss
    import numpy as np
    from sentence_transformers import SentenceTransformer
    DEPENDENCIES_AVAILABLE = True
except ImportError:
    DEPENDENCIES_AVAILABLE = False

class RAGQuery:
    """Query vector index for relevant documents"""
    
    def __init__(self, index_dir: Path, config_path=None):
        """Load index and initialize query engine"""
        if not DEPENDENCIES_AVAILABLE:
            raise ImportError("Required packages not installed")
        
        index_dir = Path(index_dir)
        
        # Load FAISS index
        index_file = index_dir / "faiss.index"
        if not index_file.exists():
            raise FileNotFoundError(f"Index not found at {index_file}")
        
        self.index = faiss.read_index(str(index_file))
        
        # Load documents and metadata
        data_file = index_dir / "documents.pkl"
        with open(data_file, 'rb') as f:
            data = pickle.load(f)
        
        self.documents = data["documents"]
        self.metadata = data["metadata"]
        self.embedding_model_name = data["embedding_model"]
        
        # Load embedding model
        print(f"Loading embedding model: {self.embedding_model_name}")
        self.model = SentenceTransformer(self.embedding_model_name)
        
        # Load config for top_k default
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config" / "fpga_ai_config.yaml"
        
        if config_path.exists():
            with open(config_path) as f:
                config = yaml.safe_load(f)
                self.default_top_k = config.get('rag', {}).get('top_k', 5)
        else:
            self.default_top_k = 5
    
    def query(self, query_text: str, top_k: int = None, filter_type: str = None):
        """
        Search for relevant documents
        
        Args:
            query_text: Search query
            top_k: Number of results to return
            filter_type: Filter by document type (hdl, report, documentation)
            
        Returns:
            List of results with text and metadata
        """
        if top_k is None:
            top_k = self.default_top_k
        
        # Generate query embedding
        query_embedding = self.model.encode([query_text])[0]
        
        # Search index
        distances, indices = self.index.search(
            query_embedding.reshape(1, -1).astype('float32'),
            top_k * 3 if filter_type else top_k  # Get more if filtering
        )
        
        # Collect results
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx < len(self.documents):
                doc = self.documents[idx]
                meta = self.metadata[idx]
                
                # Apply filter
                if filter_type and meta.get("type") != filter_type:
                    continue
                
                results.append({
                    "text": doc,
                    "metadata": meta,
                    "score": float(dist)
                })
                
                if len(results) >= top_k:
                    break
        
        return results
    
    def format_results(self, results, verbose=False):
        """Format results for display"""
        output = []
        
        for i, result in enumerate(results, 1):
            output.append(f"\n--- Result {i} (score: {result['score']:.4f}) ---")
            
            meta = result['metadata']
            output.append(f"Type: {meta.get('type', 'unknown')}")
            output.append(f"File: {meta.get('filename', 'unknown')}")
            
            if meta.get('type') == 'report':
                output.append(f"Report Type: {meta.get('report_type', 'unknown')}")
            elif meta.get('type') == 'hdl':
                output.append(f"Language: {meta.get('language', 'unknown')}")
            
            output.append("\nContent:")
            text = result['text']
            if verbose:
                output.append(text)
            else:
                # Show first 300 chars
                output.append(text[:300] + "..." if len(text) > 300 else text)
        
        return '\n'.join(output)

def main():
    """CLI interface"""
    parser = argparse.ArgumentParser(description="Query RAG knowledge base")
    parser.add_argument("query", help="Search query")
    parser.add_argument("--index-dir", default="rag_index", help="Index directory")
    parser.add_argument("--top-k", type=int, default=5, help="Number of results")
    parser.add_argument("--filter", choices=['hdl', 'report', 'documentation'], help="Filter by type")
    parser.add_argument("--verbose", action='store_true', help="Show full content")
    parser.add_argument("--json", action='store_true', help="Output as JSON")
    
    args = parser.parse_args()
    
    if not DEPENDENCIES_AVAILABLE:
        print("ERROR: Required packages not installed")
        return 1
    
    try:
        rag = RAGQuery(Path(args.index_dir))
        results = rag.query(args.query, top_k=args.top_k, filter_type=args.filter)
        
        if args.json:
            print(json.dumps(results, indent=2))
        else:
            print(f"\nQuery: {args.query}")
            print(f"Found {len(results)} results")
            print(rag.format_results(results, verbose=args.verbose))
        
        return 0
        
    except Exception as e:
        print(f"ERROR: {e}")
        return 1

if __name__ == "__main__":
    import sys
    sys.exit(main())





