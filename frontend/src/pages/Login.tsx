import { useState } from "react";
import { Navigate } from "react-router-dom";
import { supabase } from "../lib/supabase";
import { useAuth } from "../auth/AuthContext";

export default function Login() {
  const { session } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (session) return <Navigate to="/" replace />;

  async function withGoogle() {
    setError(null);
    try {
      const { error } = await supabase.auth.signInWithOAuth({
        provider: "google",
        options: { redirectTo: window.location.origin },
      });
      if (error) setError(error.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo iniciar sesión con Google.");
    }
  }

  async function withPassword(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const fn =
        mode === "signin"
          ? supabase.auth.signInWithPassword({ email, password })
          : supabase.auth.signUp({ email, password });
      const { error } = await fn;
      if (error) setError(error.message);
      else if (mode === "signup")
        setError("Revisa tu correo para confirmar la cuenta.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo completar la operación.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-6">
      <div className="fade-in w-full max-w-md rounded-xl border border-line bg-surface p-10">
        <h1 className="font-serif text-3xl tracking-tight text-ink">
          Asistente de documentos
        </h1>
        <p className="mt-2 text-sm text-muted">
          Accede para consultar los manuales.
        </p>

        <button
          onClick={withGoogle}
          className="mt-8 w-full rounded-md border border-line bg-surface py-2.5 text-sm font-medium text-ink transition hover:bg-canvas active:scale-[0.98]"
        >
          Continuar con Google
        </button>

        <div className="my-6 flex items-center gap-3 text-xs uppercase tracking-wider text-muted">
          <span className="h-px flex-1 bg-line" />o<span className="h-px flex-1 bg-line" />
        </div>

        <form onSubmit={withPassword} className="space-y-3">
          <input
            type="email"
            required
            placeholder="correo@ejemplo.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-md border border-line bg-surface px-3 py-2.5 text-sm outline-none focus:border-ink"
          />
          <input
            type="password"
            required
            placeholder="Contraseña"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-md border border-line bg-surface px-3 py-2.5 text-sm outline-none focus:border-ink"
          />
          <button
            type="submit"
            disabled={busy}
            className="w-full rounded-md bg-accent py-2.5 text-sm font-medium text-white transition hover:bg-[#333] active:scale-[0.98] disabled:opacity-60"
          >
            {mode === "signin" ? "Entrar" : "Crear cuenta"}
          </button>
        </form>

        {error && <p className="mt-4 text-sm text-[#9F2F2D]">{error}</p>}

        <button
          onClick={() => setMode(mode === "signin" ? "signup" : "signin")}
          className="mt-6 text-sm text-muted underline-offset-4 hover:underline"
        >
          {mode === "signin"
            ? "¿No tienes cuenta? Regístrate"
            : "¿Ya tienes cuenta? Entra"}
        </button>
      </div>
    </div>
  );
}
