import type { Source } from "../lib/api";

/**
 * Muestra la imagen de la página del PDF con un recuadro resaltando la zona exacta
 * (bbox normalizado 0..1) de donde se extrajo el fragmento citado.
 */
export default function SourceViewer({
  source,
  onClose,
}: {
  source: Source;
  onClose: () => void;
}) {
  const [x0, y0, x1, y1] = source.bbox;
  const left = `${x0 * 100}%`;
  const top = `${y0 * 100}%`;
  const width = `${(x1 - x0) * 100}%`;
  const height = `${(y1 - y0) * 100}%`;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-6"
      onClick={onClose}
    >
      <div
        className="fade-in flex max-h-[90vh] w-full max-w-3xl flex-col overflow-hidden rounded-xl border border-line bg-surface"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-line px-5 py-3">
          <div className="text-sm">
            <span className="font-medium text-ink">
              {source.document_title || "Documento"}
            </span>
            <span className="ml-2 text-muted">página {source.page_number}</span>
          </div>
          <button
            onClick={onClose}
            className="rounded-md border border-line px-2 py-1 font-mono text-xs text-muted hover:bg-canvas"
          >
            cerrar
          </button>
        </div>

        <div className="overflow-auto bg-canvas p-4">
          {source.page_image_url ? (
            <div className="relative mx-auto w-fit">
              <img
                src={source.page_image_url}
                alt={`Página ${source.page_number}`}
                className="block max-w-full rounded border border-line"
              />
              {/* Recuadro resaltado sobre la zona exacta del fragmento */}
              <div
                className="pointer-events-none absolute rounded-sm"
                style={{
                  left,
                  top,
                  width,
                  height,
                  border: "2px solid #956400",
                  backgroundColor: "rgba(251, 243, 219, 0.35)",
                }}
              />
            </div>
          ) : (
            <p className="py-12 text-center text-sm text-muted">
              Imagen de la página no disponible.
            </p>
          )}
        </div>

        {source.snippet && (
          <div className="border-t border-line px-5 py-3 text-sm text-muted">
            {source.snippet}
          </div>
        )}
      </div>
    </div>
  );
}
