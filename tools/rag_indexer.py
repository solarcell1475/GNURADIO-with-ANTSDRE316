#!/usr/bin/env python3
"""
RAG Indexer for FPGA/GPR Knowledge Base
Indexes HDL code, Vivado reports, and documentation
"""

import argparse
import json
from pathlib import Path
from typing import List, Dict
import yaml
import pickle

try:
    import faiss
    import numpy as np
    from sentence_transformers import SentenceTransformer
    DEPENDENCIES_AVAILABLE = True
except ImportError:
    DEPENDENCIES_AVAILABLE = False
    print("Warning: Required packages not installed. Run setup_fpga_ai.sh first.")

class RAGIndexer:
    """Build and manage vector index for RAG"""
    
    def __init__(self, config_path=None):
        """Initialize indexer with configuration"""
        if not DEPENDENCIES_AVAILABLE:
            raise ImportError("Required packages (faiss, sentence-transformers) not installed")
        
        # Load config
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config" / "fpga_ai_config.yaml"
        
        with open(config_path) as f:
            config = yaml.safe_load(f)
        
        self.rag_config = config.get('rag', {})
        self.embedding_model_name = self.rag_config.get('embedding_model', 'sentence-transformers/all-MiniLM-L6-v2')
        self.chunk_size = self.rag_config.get('chunk_size', 512)
        self.chunk_overlap = self.rag_config.get('chunk_overlap', 50)
        
        # Load embedding model
        print(f"Loading embedding model: {self.embedding_model_name}")
        self.model = SentenceTransformer(self.embedding_model_name)
        self.embedding_dim = self.model.get_sentence_embedding_dimension()
        
        # Initialize empty index
        self.index = faiss.IndexFlatL2(self.embedding_dim)
        self.documents = []
        self.metadata = []
    
    def chunk_text(self, text: str, metadata: dict) -> List[Dict]:
        """Split text into overlapping chunks"""
        words = text.split()
        chunks = []
        
        for i in range(0, len(words), self.chunk_size - self.chunk_overlap):
            chunk_words = words[i:i + self.chunk_size]
            chunk_text = ' '.join(chunk_words)
            
            if len(chunk_text.strip()) > 0:
                chunks.append({
                    "text": chunk_text,
                    "metadata": {**metadata, "chunk_index": len(chunks)}
                })
        
        return chunks
    
    def index_hdl_file(self, file_path: Path):
        """Index HDL source file"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            metadata = {
                "type": "hdl",
                "filename": file_path.name,
                "path": str(file_path),
                "language": "verilog" if file_path.suffix in ['.v', '.sv'] else "vhdl"
            }
            
            # For HDL, chunk by module/entity
            chunks = self._chunk_hdl(content, metadata)
            return chunks
            
        except Exception as e:
            print(f"Error indexing HDL file {file_path}: {e}")
            return []
    
    def _chunk_hdl(self, content: str, metadata: dict) -> List[Dict]:
        """Chunk HDL code by module/entity boundaries"""
        chunks = []
        
        # Simple chunking - split by module keywords
        # In production, use proper HDL parser
        lines = content.split('\n')
        current_chunk = []
        in_module = False
        
        for line in lines:
            if 'module' in line.lower() or 'entity' in line.lower():
                if current_chunk:
                    chunk_text = '\n'.join(current_chunk)
                    if len(chunk_text.strip()) > 20:
                        chunks.append({
                            "text": chunk_text,
                            "metadata": {**metadata, "chunk_index": len(chunks)}
                        })
                current_chunk = [line]
                in_module = True
            elif 'endmodule' in line.lower() or 'end entity' in line.lower():
                current_chunk.append(line)
                chunk_text = '\n'.join(current_chunk)
                chunks.append({
                    "text": chunk_text,
                    "metadata": {**metadata, "chunk_index": len(chunks)}
                })
                current_chunk = []
                in_module = False
            else:
                current_chunk.append(line)
        
        # Handle remaining content
        if current_chunk:
            chunk_text = '\n'.join(current_chunk)
            if len(chunk_text.strip()) > 20:
                chunks.append({
                    "text": chunk_text,
                    "metadata": {**metadata, "chunk_index": len(chunks)}
                })
        
        return chunks
    
    def index_report_file(self, file_path: Path):
        """Index Vivado report file"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            metadata = {
                "type": "report",
                "filename": file_path.name,
                "path": str(file_path),
                "report_type": self._detect_report_type(file_path.name)
            }
            
            chunks = self.chunk_text(content, metadata)
            return chunks
            
        except Exception as e:
            print(f"Error indexing report {file_path}: {e}")
            return []
    
    def _detect_report_type(self, filename: str) -> str:
        """Detect type of Vivado report"""
        filename_lower = filename.lower()
        if 'timing' in filename_lower:
            return 'timing'
        elif 'utilization' in filename_lower or 'util' in filename_lower:
            return 'utilization'
        elif 'drc' in filename_lower:
            return 'drc'
        elif 'power' in filename_lower:
            return 'power'
        else:
            return 'unknown'
    
    def index_doc_file(self, file_path: Path):
        """Index documentation file (txt, md)"""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            metadata = {
                "type": "documentation",
                "filename": file_path.name,
                "path": str(file_path),
                "format": file_path.suffix
            }
            
            chunks = self.chunk_text(content, metadata)
            return chunks
            
        except Exception as e:
            print(f"Error indexing doc {file_path}: {e}")
            return []
    
    def build_index(self, corpus_dir: Path):
        """Build index from corpus directory"""
        corpus_dir = Path(corpus_dir)
        
        all_chunks = []
        
        # Index HDL files
        hdl_dir = corpus_dir / "hdl"
        if hdl_dir.exists():
            print(f"Indexing HDL files from {hdl_dir}...")
            for pattern in ['**/*.v', '**/*.sv', '**/*.vhd', '**/*.vhdl']:
                for file_path in hdl_dir.glob(pattern):
                    chunks = self.index_hdl_file(file_path)
                    all_chunks.extend(chunks)
                    print(f"  Indexed {file_path.name}: {len(chunks)} chunks")
        
        # Index reports
        logs_dir = corpus_dir / "logs"
        if logs_dir.exists():
            print(f"Indexing reports from {logs_dir}...")
            for pattern in ['**/*.rpt', '**/*.log', '**/*.txt']:
                for file_path in logs_dir.glob(pattern):
                    chunks = self.index_report_file(file_path)
                    all_chunks.extend(chunks)
                    print(f"  Indexed {file_path.name}: {len(chunks)} chunks")
        
        # Index documentation
        docs_dir = corpus_dir / "docs"
        if docs_dir.exists():
            print(f"Indexing docs from {docs_dir}...")
            for pattern in ['**/*.md', '**/*.txt']:
                for file_path in docs_dir.glob(pattern):
                    chunks = self.index_doc_file(file_path)
                    all_chunks.extend(chunks)
                    print(f"  Indexed {file_path.name}: {len(chunks)} chunks")
        
        if not all_chunks:
            print("Warning: No documents found to index")
            return
        
        # Generate embeddings
        print(f"\nGenerating embeddings for {len(all_chunks)} chunks...")
        texts = [chunk["text"] for chunk in all_chunks]
        embeddings = self.model.encode(texts, show_progress_bar=True)
        
        # Add to FAISS index
        print("Building FAISS index...")
        self.index.add(embeddings.astype('float32'))
        
        # Store documents and metadata
        self.documents = texts
        self.metadata = [chunk["metadata"] for chunk in all_chunks]
        
        print(f"\nIndex built successfully!")
        print(f"  Total chunks: {len(all_chunks)}")
        print(f"  Embedding dimension: {self.embedding_dim}")
        print(f"  Index size: {self.index.ntotal}")
    
    def save_index(self, output_dir: Path):
        """Save index and metadata to disk"""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Save FAISS index
        index_file = output_dir / "faiss.index"
        faiss.write_index(self.index, str(index_file))
        
        # Save documents and metadata
        data_file = output_dir / "documents.pkl"
        with open(data_file, 'wb') as f:
            pickle.dump({
                "documents": self.documents,
                "metadata": self.metadata,
                "embedding_model": self.embedding_model_name
            }, f)
        
        print(f"\nIndex saved to {output_dir}")
        print(f"  FAISS index: {index_file}")
        print(f"  Documents: {data_file}")

def main():
    """CLI interface"""
    parser = argparse.ArgumentParser(description="Build RAG index for FPGA knowledge base")
    parser.add_argument("--corpus", default="rag_corpus", help="Corpus directory")
    parser.add_argument("--output", default="rag_index", help="Output directory for index")
    parser.add_argument("--config", help="Config file path")
    
    args = parser.parse_args()
    
    if not DEPENDENCIES_AVAILABLE:
        print("ERROR: Required packages not installed. Run: ./setup_fpga_ai.sh")
        return 1
    
    indexer = RAGIndexer(args.config)
    indexer.build_index(Path(args.corpus))
    indexer.save_index(Path(args.output))
    
    return 0

if __name__ == "__main__":
    import sys
    sys.exit(main())





