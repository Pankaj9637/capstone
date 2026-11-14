"use client";

import { useEffect, useState, useRef } from "react";
import {
  FileText,
  UploadCloud,
  Layers,
  Table,
  CheckCircle2,
  AlertCircle,
  Search,
} from "lucide-react";
import { fetchApi } from "@/lib/api";
import HeaderBar from "@/components/HeaderBar";

interface DocumentItem {
  id: string;
  title: string;
  filename: string;
  file_format: string;
  source_type: string;
  status: string;
  version_number: number;
  chunk_count: number;
  table_count: number;
  created_at: string;
}

interface ChunkItem {
  id: string;
  chunk_index: number;
  content: string;
  page_number?: number;
  section_header?: string;
  is_table: boolean;
}

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<DocumentItem | null>(null);
  const [chunks, setChunks] = useState<ChunkItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");

  const fileInputRef = useRef<HTMLInputElement>(null);

  const loadDocuments = async () => {
    try {
      const data = await fetchApi<DocumentItem[]>("/api/v1/documents");
      setDocuments(data);
      if (data.length > 0 && !selectedDoc) {
        inspectDocument(data[0]);
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDocuments();
  }, []);

  const inspectDocument = async (doc: DocumentItem) => {
    setSelectedDoc(doc);
    try {
      const chunkData = await fetchApi<ChunkItem[]>(`/api/v1/documents/${doc.id}/chunks`);
      setChunks(chunkData);
    } catch (err: any) {
      console.warn("Could not load chunks:", err);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setError(null);
    setSuccess(null);

    const formData = new FormData();
    formData.append("file", file);
    formData.append("title", file.name.replace(/\.[^/.]+$/, ""));

    try {
      await fetchApi("/api/v1/documents/upload", {
        method: "POST",
        body: formData,
      });

      setSuccess(`Document "${file.name}" successfully parsed with IBM Docling 2.x and indexed.`);
      await loadDocuments();
    } catch (err: any) {
      setError(err.message || "Upload and parsing failed.");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const filteredDocs = documents.filter((d) =>
    (d.title || "").toLowerCase().includes(searchQuery.toLowerCase()) ||
    (d.filename || "").toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <HeaderBar
        breadcrumbs={["Console", "Document Knowledge Base"]}
        docCount={documents.length}
        sessionCount={chunks.length}
        badgeText="IBM Docling 2.x"
      />

      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 tracking-tight">
            Document Knowledge Base
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Official RT-MSSU documents parsed with IBM Docling 2.x and table preservation.
          </p>
        </div>

        <div>
          <input
            type="file"
            ref={fileInputRef}
            onChange={handleFileUpload}
            accept=".pdf,.docx,.txt,.md"
            className="hidden"
          />
          <button
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-xs font-semibold transition disabled:opacity-50 shadow-xs"
          >
            <UploadCloud className="w-4 h-4" />
            <span>{uploading ? "Parsing Document..." : "Upload Document"}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-xs rounded-md flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs rounded-md flex items-center gap-2 font-medium">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{success}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 h-[680px]">
        {/* Left Column: Document List */}
        <div className="lg:col-span-4 bg-white rounded-lg border border-slate-200 flex flex-col overflow-hidden shadow-xs">
          <div className="p-3 border-b border-slate-200 bg-slate-50">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2.5" />
              <input
                type="text"
                placeholder="Search documents..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full pl-8 pr-3 py-1.5 text-xs bg-white border border-slate-300 rounded-md text-slate-900 focus:outline-none focus:ring-1 focus:ring-blue-500"
              />
            </div>
          </div>

          <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
            {loading ? (
              <div className="p-8 text-center text-xs text-slate-400">Loading documents...</div>
            ) : filteredDocs.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-400">
                No documents found.
              </div>
            ) : (
              filteredDocs.map((doc) => {
                const isSelected = selectedDoc?.id === doc.id;
                return (
                  <button
                    key={doc.id}
                    onClick={() => inspectDocument(doc)}
                    className={`w-full text-left p-3.5 transition-colors flex flex-col gap-1.5 ${
                      isSelected
                        ? "bg-blue-50/80 border-l-4 border-blue-600"
                        : "hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-xs text-slate-900 truncate max-w-[200px]" title={doc.title}>
                        {doc.title}
                      </span>
                      <span
                        className={`text-[10px] px-1.5 py-0.5 rounded font-medium ${
                          doc.status === "active"
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-slate-100 text-slate-700"
                        }`}
                      >
                        v{doc.version_number} • {doc.status}
                      </span>
                    </div>

                    <div className="flex items-center gap-2 text-[11px] text-slate-500">
                      <span className="uppercase font-mono font-medium text-slate-600">
                        {doc.file_format}
                      </span>
                      <span>•</span>
                      <span>{doc.chunk_count} chunks</span>
                      <span>•</span>
                      <span>{doc.table_count} tables</span>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </div>

        {/* Right Column: Chunk Inspector */}
        <div className="lg:col-span-8 bg-white rounded-lg border border-slate-200 flex flex-col overflow-hidden shadow-xs">
          <div className="p-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between text-xs">
            <div className="flex items-center gap-2">
              <Layers className="w-4 h-4 text-blue-600" />
              <h2 className="font-semibold text-slate-800">
                Chunk Inspector {selectedDoc ? `— ${selectedDoc.title}` : ""}
              </h2>
            </div>
            {selectedDoc && (
              <span className="text-[11px] text-slate-500">
                {chunks.length} chunks generated
              </span>
            )}
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-slate-50/40">
            {!selectedDoc ? (
              <div className="text-center text-xs text-slate-400 py-20">
                Select a document to inspect its parsed chunks and tables.
              </div>
            ) : chunks.length === 0 ? (
              <div className="text-center text-xs text-slate-400 py-20">
                No chunks available for this document.
              </div>
            ) : (
              chunks.map((chk) => (
                <div
                  key={chk.id}
                  className="bg-white p-3.5 rounded-md border border-slate-200 space-y-2 shadow-2xs"
                >
                  <div className="flex items-center justify-between text-xs text-slate-500 pb-1.5 border-b border-slate-100">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-800 text-[11px]">
                        Chunk #{chk.chunk_index + 1}
                      </span>
                      {chk.page_number && (
                        <span className="px-1.5 py-0.5 bg-slate-100 rounded text-slate-600 text-[10px] font-medium">
                          Page {chk.page_number}
                        </span>
                      )}
                      {chk.is_table && (
                        <span className="px-1.5 py-0.5 bg-purple-100 text-purple-800 rounded font-medium text-[10px] flex items-center gap-1">
                          <Table className="w-3 h-3" /> Table Preserved
                        </span>
                      )}
                    </div>
                    {chk.section_header && (
                      <span className="text-slate-400 italic truncate max-w-xs text-[10px]">
                        {chk.section_header}
                      </span>
                    )}
                  </div>

                  <div className="text-xs text-slate-800 font-mono whitespace-pre-wrap leading-relaxed bg-slate-50 p-2.5 rounded border border-slate-100">
                    {chk.content}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
