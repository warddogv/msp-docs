import type { Message as Msg, Source } from "../lib/api";

export default function Message({
  message,
  onOpenSource,
}: {
  message: Msg;
  onOpenSource: (s: Source) => void;
}) {
  const isUser = message.role === "user";
  return (
    <div className={`fade-in flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[80%] rounded-xl border px-4 py-3 ${
          isUser
            ? "border-line bg-surface"
            : "border-line bg-[#F9F9F8]"
        }`}
      >
        <p className="whitespace-pre-wrap text-sm text-ink">{message.content}</p>

        {!isUser && message.sources.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2 border-t border-line pt-3">
            {message.sources.map((s, i) => (
              <button
                key={i}
                onClick={() => onOpenSource(s)}
                className="rounded-full bg-[#FBF3DB] px-3 py-1 text-xs uppercase tracking-wider text-[#956400] transition hover:brightness-95"
                title={s.snippet}
              >
                {(s.document_title || "Doc") + " · pág. " + s.page_number}
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
