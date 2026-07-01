import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Conversation, type Message as Msg, type Source } from "../lib/api";
import { useAuth } from "../auth/AuthContext";
import MessageView from "../components/Message";
import SourceViewer from "../components/SourceViewer";

export default function Chat() {
  const { isAdmin, signOut, session } = useAuth();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [openSource, setOpenSource] = useState<Source | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api
      .listConversations()
      .then(setConversations)
      .catch(() => setLoadError("No se pudieron cargar las conversaciones."));
  }, []);

  useEffect(() => {
    if (!activeId) {
      setMessages([]);
      return;
    }
    // Guard para descartar respuestas obsoletas si el usuario cambia de
    // conversación antes de que resuelva esta petición.
    let cancelled = false;
    api
      .listMessages(activeId)
      .then((msgs) => {
        if (!cancelled) setMessages(msgs);
      })
      .catch(() => {
        if (!cancelled) setLoadError("No se pudieron cargar los mensajes de esta conversación.");
      });
    return () => {
      cancelled = true;
    };
  }, [activeId]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function newConversation() {
    const c = await api.createConversation();
    setConversations((prev) => [c, ...prev]);
    setActiveId(c.id);
  }

  async function send(e: React.FormEvent) {
    e.preventDefault();
    const question = input.trim();
    if (!question || sending) return;

    setSending(true);
    setInput("");
    try {
      let cid = activeId;
      if (!cid) {
        const c = await api.createConversation();
        setConversations((prev) => [c, ...prev]);
        cid = c.id;
        setActiveId(c.id);
      }

      // Optimista: pinta el mensaje del usuario.
      setMessages((prev) => [
        ...prev,
        { id: `tmp-${Date.now()}`, role: "user", content: question, sources: [] },
      ]);
      const res = await api.ask(cid, question);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          content: res.answer,
          sources: res.sources,
        },
      ]);
      // Refrescar título de la conversación.
      api.listConversations().then(setConversations).catch(() => {});
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: "assistant",
          content: "Ha ocurrido un error al responder. Inténtalo de nuevo.",
          sources: [],
        },
      ]);
      console.error(err);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="flex h-screen">
      {/* Sidebar */}
      <aside className="flex w-72 flex-col border-r border-line bg-surface">
        <div className="border-b border-line px-5 py-4">
          <h1 className="font-serif text-xl tracking-tight">Documentos</h1>
          <p className="truncate text-xs text-muted">{session?.user.email}</p>
        </div>
        <div className="p-3">
          <button
            onClick={newConversation}
            className="w-full rounded-md bg-accent py-2 text-sm font-medium text-white transition hover:bg-[#333] active:scale-[0.98]"
          >
            Nueva conversación
          </button>
        </div>
        <nav className="flex-1 overflow-auto px-2">
          {conversations.map((c) => (
            <button
              key={c.id}
              onClick={() => setActiveId(c.id)}
              className={`mb-1 block w-full truncate rounded-md px-3 py-2 text-left text-sm transition ${
                activeId === c.id ? "bg-canvas text-ink" : "text-muted hover:bg-canvas"
              }`}
            >
              {c.title || "Sin título"}
            </button>
          ))}
        </nav>
        <div className="border-t border-line p-3 text-sm">
          {isAdmin && (
            <Link
              to="/admin"
              className="mb-1 block rounded-md px-3 py-2 text-muted hover:bg-canvas"
            >
              Administrar documentos
            </Link>
          )}
          <button
            onClick={signOut}
            className="block w-full rounded-md px-3 py-2 text-left text-muted hover:bg-canvas"
          >
            Cerrar sesión
          </button>
        </div>
      </aside>

      {/* Conversación */}
      <main className="flex flex-1 flex-col">
        {loadError && (
          <p className="border-b border-line bg-[#FDEBEC] px-6 py-2 text-sm text-[#9F2F2D]">
            {loadError}
          </p>
        )}
        <div className="flex-1 space-y-4 overflow-auto px-6 py-8">
          <div className="mx-auto max-w-3xl space-y-4">
            {messages.length === 0 && (
              <div className="mt-20 text-center text-muted">
                <p className="font-serif text-2xl text-ink">¿En qué puedo ayudarte?</p>
                <p className="mt-2 text-sm">
                  Pregunta cualquier cosa sobre los manuales.
                </p>
              </div>
            )}
            {messages.map((m) => (
              <MessageView key={m.id} message={m} onOpenSource={setOpenSource} />
            ))}
            {sending && <p className="text-sm text-muted">Pensando...</p>}
            <div ref={endRef} />
          </div>
        </div>

        <form onSubmit={send} className="border-t border-line bg-surface px-6 py-4">
          <div className="mx-auto flex max-w-3xl gap-3">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Escribe tu pregunta..."
              className="flex-1 rounded-md border border-line bg-surface px-4 py-2.5 text-sm outline-none focus:border-ink"
            />
            <button
              type="submit"
              disabled={sending}
              className="rounded-md bg-accent px-5 py-2.5 text-sm font-medium text-white transition hover:bg-[#333] active:scale-[0.98] disabled:opacity-60"
            >
              Enviar
            </button>
          </div>
        </form>
      </main>

      {openSource && (
        <SourceViewer source={openSource} onClose={() => setOpenSource(null)} />
      )}
    </div>
  );
}
