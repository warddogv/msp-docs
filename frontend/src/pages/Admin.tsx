import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, type DocumentItem } from "../lib/api";

const STATUS_STYLES: Record<string, string> = {
  ready: "bg-[#EDF3EC] text-[#346538]",
  processing: "bg-[#FBF3DB] text-[#956400]",
  error: "bg-[#FDEBEC] text-[#9F2F2D]",
};

export default function Admin() {
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  async function refresh() {
    try {
      setDocs(await api.listDocuments());
    } catch (e) {
      setError(String(e));
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  // Polling mientras haya documentos en procesamiento.
  const hasProcessing = docs.some((d) => d.status === "processing");
  useEffect(() => {
    if (!hasProcessing) return;
    const t = setInterval(refresh, 3000);
    return () => clearInterval(t);
  }, [hasProcessing]);

  async function onUpload(file: File) {
    setError(null);
    setUploading(true);
    try {
      await api.uploadDocument(file);
      await refresh();
    } catch (e) {
      setError(String(e));
    } finally {
      setUploading(false);
    }
  }

  async function onDelete(id: string) {
    if (!confirm("¿Eliminar este documento y sus datos asociados?")) return;
    setError(null);
    try {
      await api.deleteDocument(id);
    } catch (e) {
      setError(String(e));
    } finally {
      refresh();
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-6 py-12">
      <div className="mb-8 flex items-center justify-between">
        <div>
          <h1 className="font-serif text-3xl tracking-tight">Administrar documentos</h1>
          <p className="mt-1 text-sm text-muted">
            Sube PDFs para indexarlos. Los clientes podrán consultarlos.
          </p>
        </div>
        <Link to="/" className="text-sm text-muted underline-offset-4 hover:underline">
          Volver al chat
        </Link>
      </div>

      {/* Subida */}
      <div
        className="fade-in mb-8 rounded-xl border border-dashed border-line bg-surface p-10 text-center"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          const f = e.dataTransfer.files?.[0];
          if (f) onUpload(f);
        }}
      >
        <p className="text-sm text-muted">
          Arrastra un PDF aquí o
          <button
            onClick={() => fileRef.current?.click()}
            className="ml-1 font-medium text-ink underline-offset-4 hover:underline"
          >
            selecciónalo
          </button>
        </p>
        <input
          ref={fileRef}
          type="file"
          accept="application/pdf"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) onUpload(f);
            e.target.value = "";
          }}
        />
        {uploading && <p className="mt-3 text-sm text-muted">Subiendo...</p>}
      </div>

      {error && <p className="mb-4 text-sm text-[#9F2F2D]">{error}</p>}

      {/* Lista */}
      <div className="overflow-hidden rounded-xl border border-line bg-surface">
        {docs.length === 0 && (
          <p className="px-6 py-10 text-center text-sm text-muted">
            Aún no hay documentos.
          </p>
        )}
        {docs.map((d) => (
          <div
            key={d.id}
            className="flex items-center justify-between border-b border-line px-6 py-4 last:border-b-0"
          >
            <div className="min-w-0">
              <p className="truncate text-sm font-medium text-ink">{d.title}</p>
              <p className="truncate text-xs text-muted">
                {d.filename}
                {d.page_count ? ` · ${d.page_count} págs.` : ""}
                {d.error ? ` · ${d.error}` : ""}
              </p>
            </div>
            <div className="flex items-center gap-4">
              <span
                className={`rounded-full px-3 py-1 text-xs uppercase tracking-wider ${
                  STATUS_STYLES[d.status] || "bg-canvas text-muted"
                }`}
              >
                {d.status}
              </span>
              <button
                onClick={() => onDelete(d.id)}
                className="font-mono text-xs text-muted hover:text-[#9F2F2D]"
              >
                eliminar
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
