import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  Activity,
  ArrowRight,
  Bell,
  CalendarDays,
  CreditCard,
  Dumbbell,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Menu,
  Moon,
  ShieldCheck,
  Sun,
  Users,
  Wallet,
  BarChart3,
} from "lucide-react";
import { motion, MotionConfig, useReducedMotion } from "motion/react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Sheet } from "@/components/ui/sheet";
import { Feedback } from "@/components/dashboard/shared";
import { api, session, type User } from "@/lib/api";
import { Dashboard, NotificationPage, Reports } from "@/features/Dashboard";
import { EmailAccess, isEmailRoute } from "@/features/EmailAccess";
import { Inventory, Profile } from "@/features/Gym";
import { EntityForm } from "@/features/Forms";
import { ExistingWorkoutPlan, WorkoutEditor, WorkoutPlans } from "@/features/Workouts";
import {
  Accounts,
  Appointments,
  Calendar,
  Classes,
  MemberHistory,
  Members,
  Participants,
  Payments,
  Subscriptions,
  Trainers,
} from "@/features/Modules";

const roles = {
  ADMIN: "Administrator",
  ANTRENOR: "Antrenor",
  MEMBRU: "Membru",
};
const navigation = [
  { path: "/inventar", label: "Inventar", icon: Dumbbell, roles: ["ADMIN","ANTRENOR"] },
  { path: "/profil", label: "Profilul meu", icon: Users, roles: ["MEMBRU"] },
  {
    path: "/dashboard",
    label: "Privire de ansamblu",
    icon: LayoutDashboard,
    roles: ["ADMIN", "ANTRENOR", "MEMBRU"],
  },
  { path: "/membri", label: "Membri", icon: Users, roles: ["ADMIN"] },
  { path: "/antrenori", label: "Antrenori", icon: Dumbbell, roles: ["ADMIN"] },
  {
    path: "/abonamente",
    label: "Abonamente",
    icon: CreditCard,
    roles: ["ADMIN", "MEMBRU"],
  },
  { path: "/plati", label: "Plăți", icon: Wallet, roles: ["ADMIN", "MEMBRU"] },
  { path: "/planuri", label: "Planurile mele", icon: ListChecks, roles: ["MEMBRU"] },
  {
    path: "/calendar",
    label: "Calendar",
    icon: CalendarDays,
    roles: ["ADMIN", "ANTRENOR", "MEMBRU"],
  },
  {
    path: "/clase",
    label: "Clase fitness",
    icon: Activity,
    roles: ["ADMIN", "ANTRENOR", "MEMBRU"],
  },
  {
    path: "/programari",
    label: "Programări personale",
    icon: CalendarDays,
    roles: ["ADMIN", "ANTRENOR", "MEMBRU"],
  },
  { path: "/rapoarte", label: "Rapoarte", icon: BarChart3, roles: ["ADMIN"] },
  {
    path: "/notificari",
    label: "Notificări",
    icon: Bell,
    roles: ["ADMIN", "ANTRENOR", "MEMBRU"],
  },
  { path: "/conturi", label: "Conturi", icon: ShieldCheck, roles: ["ADMIN"] },
];
function Brand() {
  return (
    <div className="flex items-center gap-3 text-lg font-bold tracking-tight">
      <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[#d8ef93] text-[#102f29]">
        <Dumbbell size={23} />
      </span>
      <span>
        fitness<span className="font-normal opacity-70">manager</span>
        <span className="text-[#d8ef93]">.</span>
      </span>
    </div>
  );
}
function useTheme() {
  const [dark, setDark] = useState(() => {
    try {
      const saved = localStorage.getItem("fm-theme");
      return saved
        ? saved === "dark"
        : (window.matchMedia?.("(prefers-color-scheme: dark)").matches ??
            false);
    } catch {
      return false;
    }
  });
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    try {
      localStorage.setItem("fm-theme", dark ? "dark" : "light");
    } catch {
      /* Browserul poate interzice stocarea. */
    }
  }, [dark]);
  return { dark, toggle: () => setDark((value) => !value) };
}
const getRoute = () =>
  window.location.hash.startsWith("#/")
    ? window.location.hash.slice(1)
    : "/dashboard";
function Login({
  onLogin,
  themeButton,
}: {
  onLogin: (user: User) => void;
  themeButton: React.ReactNode;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [registering, setRegistering] = useState(window.location.hash === "#/inscriere");
  const [success, setSuccess] = useState("");
  async function registerAccount(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new URLSearchParams();
    new FormData(event.currentTarget).forEach((value, key) => {
      values.set(key, String(value));
    });
    setBusy(true);
    setError("");
    try {
      await session();
      const result = await api(
        "/inscriere",
        values,
      );
      setSuccess(result.messages.map((message) => message.text).join(" "));
      setRegistering(false);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const values = new FormData(event.currentTarget);
    try {
      // Reînnoiește tokenul și când o altă filă a schimbat sesiunea.
      await session();
      await api(
        "/login",
        new URLSearchParams({
          username: String(values.get("username")),
          password: String(values.get("password")),
        }),
      );
      const user = await session();
      if (user) onLogin(user);
      else setError("Autentificarea nu a reușit. Verifică datele contului.");
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.1fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-[#102f29] p-14 text-white lg:flex lg:flex-col lg:justify-between">
        <Brand />
        <div className="relative z-10 max-w-lg">
          <p className="mb-6 text-xs font-medium uppercase tracking-[.25em] text-[#d8ef93]">
            O comunitate în mișcare
          </p>
          <h1 className="text-6xl font-semibold leading-[1.08] tracking-tight">
            Mai multă energie.
            <br />
            <span className="text-[#d8ef93]">Mai multă claritate.</span>
          </h1>
          <p className="mt-7 max-w-sm text-base leading-7 text-white/65">
            Membri, antrenamente și progres. Toate își găsesc locul în
            FitnessManager.
          </p>
          <div className="mt-10 flex items-center gap-3 text-sm text-white/75">
            <ShieldCheck size={21} className="text-[#d8ef93]" />
            Un spațiu dedicat fiecărui rol.
          </div>
        </div>
        <div className="orbit" />
        <p className="text-xs text-white/40">
          FitnessManager · Administrarea sălii, simplificată.
        </p>
      </aside>
      <main className="flex flex-col p-6 sm:p-12">
        <div className="flex items-center justify-between">
          <div className="lg:hidden">
            <Brand />
          </div>
          <div className="ml-auto">{themeButton}</div>
        </div>
        <div className="m-auto w-full max-w-sm py-12">
          {registering ? (
            <>
              <h1 className="text-4xl font-semibold tracking-tight">Creează cont de membru</h1>
              <p className="my-5 text-sm leading-6 text-muted">
                Vei primi prin e-mail un link pentru confirmarea adresei. Dacă ai deja un profil la sală, contactează administratorul pentru acces.
              </p>
              <form onSubmit={registerAccount} className="space-y-4">
                {[
                  { name: "nume", label: "Nume", autoComplete: "family-name", max: 50 },
                  { name: "prenume", label: "Prenume", autoComplete: "given-name", max: 50 },
                  { name: "email", label: "Email", type: "email", autoComplete: "email", max: 100 },
                  { name: "username", label: "Nume de utilizator", autoComplete: "username", max: 50 },
                  { name: "password", label: "Parolă (minimum 12 caractere)", type: "password", autoComplete: "new-password", min: 12, max: 256 },
                  { name: "password_confirm", label: "Confirmă parola", type: "password", autoComplete: "new-password", min: 12, max: 256 },
                ].map((field) => (
                  <div key={field.name}>
                    <label htmlFor={`register-${field.name}`} className="mb-2 block text-sm font-medium">{field.label}</label>
                    <Input id={`register-${field.name}`} name={field.name} type={field.type}
                      autoComplete={field.autoComplete} minLength={field.min} maxLength={field.max} required />
                  </div>
                ))}
                {error && <p role="alert" className="rounded-xl border border-red-400/40 p-4 text-sm">{error}</p>}
                <Button type="submit" disabled={busy} className="w-full">
                  {busy ? "Se trimite…" : "Trimite cererea"}
                </Button>
              </form>
              <Button variant="outline" className="mt-4 w-full" disabled={busy} onClick={() => {
                setError("");
                setRegistering(false);
              }}>Înapoi la autentificare</Button>
            </>
          ) : (
            <>
              <p className="eyebrow">Bine ai revenit</p>
              <h1 className="mt-4 text-4xl font-semibold tracking-tight">
                Conectează-te.
              </h1>
              <p className="mb-8 mt-4 text-sm leading-6 text-muted">
                Folosește contul tău de administrator, antrenor sau membru. Accesul
                este stabilit automat din cont.
              </p>
              {success && <p role="status" className="mb-5 rounded-xl border p-4 text-sm">{success}</p>}
              <form onSubmit={login} className="space-y-5">
                <div>
                  <label
                    htmlFor="username"
                    className="mb-2 block text-sm font-medium"
                  >
                    Nume de utilizator sau e-mail
                  </label>
                  <Input
                    id="username"
                    name="username"
                    autoComplete="username"
                    required
                    maxLength={100}
                  />
                </div>
                <div>
                  <label
                    htmlFor="password"
                    className="mb-2 block text-sm font-medium"
                  >
                    Parolă
                  </label>
                  <Input
                    id="password"
                    name="password"
                    type="password"
                    autoComplete="current-password"
                    required
                    maxLength={256}
                  />
                </div>
                {error && (
                  <p
                    role="alert"
                    className="rounded-xl border border-red-400/40 p-4 text-sm"
                  >
                    {error}
                  </p>
                )}
                <Button disabled={busy} className="w-full" type="submit">
                  {busy ? "Se verifică…" : "Conectează-te"}
                  <ArrowRight size={17} />
                </Button>
              </form>
              <div className="mt-4 grid gap-3">
                <Button variant="outline" disabled={busy} onClick={() => {
                  setError("");
                  setSuccess("");
                  setRegistering(true);
                }}>Creează cont de membru</Button>
                <a className="underline" href="#/resetare/solicita">Am uitat parola</a>
                <a className="underline" href="#/confirmare/solicita">Retrimite e-mailul de verificare</a>
              </div>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
function AppContent() {
  const theme = useTheme();
  const reduce = useReducedMotion();
  const [user, setUser] = useState<User | null>(null);
  const [starting, setStarting] = useState(true);
  const [startError, setStartError] = useState("");
  const [route, setRoute] = useState(getRoute);
  const [menuOpen, setMenuOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [logoutBusy, setLogoutBusy] = useState(false);
  const mainRef = useRef<HTMLElement>(null);
  const [path, query = ""] = route.split("?");
  async function restore() {
    setStarting(true);
    setStartError("");
    try {
      setUser(await session());
    } catch (reason) {
      setStartError((reason as Error).message);
    } finally {
      setStarting(false);
    }
  }
  useEffect(() => {
    restore();
  }, []);
  useEffect(() => {
    const routeChanged = () => {
      setRoute(getRoute());
      setMenuOpen(false);
      mainRef.current?.focus();
    };
    const expired = () => {
      setUser(null);
      setMessage("Sesiunea a expirat. Autentifică-te din nou.");
      session().catch(() => {});
    };
    window.addEventListener("hashchange", routeChanged);
    window.addEventListener("fm-session-expired", expired);
    return () => {
      window.removeEventListener("hashchange", routeChanged);
      window.removeEventListener("fm-session-expired", expired);
    };
  }, []);
  function go(next: string) {
    window.location.hash = next;
    setMenuOpen(false);
  }
  const themeButton = (
    <Button
      variant="outline"
      size="icon"
      onClick={theme.toggle}
      aria-label={
        theme.dark ? "Activează tema deschisă" : "Activează tema întunecată"
      }
    >
      {theme.dark ? <Sun size={18} /> : <Moon size={18} />}
    </Button>
  );
  if (starting || startError)
    return (
      <main className="mx-auto max-w-xl p-8">
        <Feedback loading={starting} error={startError} retry={restore} />
      </main>
    );
  if (isEmailRoute(path)) return <EmailAccess key={route} path={path} query={query} />;
  if (!user)
    return (
      <Login
        themeButton={themeButton}
        onLogin={(next) => {
          setUser(next);
          setMessage("");
          go("/dashboard");
        }}
      />
    );
  const active = navigation.find(
    (item) => path === item.path || path.startsWith(`${item.path}/`),
  );
  const allowed =
    active?.roles.includes(user.rol) ||
    (user.rol === "ANTRENOR" &&
      path === `/antrenori/${user.id_antrenor}/specializari`);
  const props = { user, go, notify: setMessage };
  let content;
  if (!allowed)
    content = (
      <Card>
        <h2 className="text-xl font-semibold">Pagină indisponibilă</h2>
        <p className="my-4 text-muted">
          Pagina nu există sau contul tău nu are acces la ea.
        </p>
        <Button onClick={() => go("/dashboard")}>Înapoi la dashboard</Button>
      </Card>
    );
  else if (path === "/dashboard") content = <Dashboard user={user} />;
  else if (path === "/planuri") content = <WorkoutPlans {...props} />;
  else if (path === "/planuri/nou") content = <WorkoutEditor {...props} />;
  else if (/^\/planuri\/\d+$/.test(path)) content = <ExistingWorkoutPlan path={path} {...props} />;
  else if (path.endsWith("/istoric"))
    content = <MemberHistory path={path} go={go} />;
  else if (path.endsWith("/participanti"))
    content = <Participants path={path} go={go} />;
  else if (
    path.endsWith("/nou") ||
    path.endsWith("/editare") ||
    path.endsWith("/specializari") ||
    path.startsWith("/conturi/nou/")
  )
    content = <EntityForm path={path} {...props} go={(next) =>
      go(next === "/conturi" && path.startsWith("/conturi/") && query
        ? `/conturi?${query}` : next)
    } />;
  else if (path === "/membri") content = <Members {...props} query={query} />;
  else if (path === "/antrenori") content = <Trainers {...props} />;
  else if (path === "/profil") content = <Profile />;
  else if (path === "/inventar") content = <Inventory admin={user.rol === "ADMIN"} />;
  else if (path === "/abonamente") content = <Subscriptions {...props} />;
  else if (path === "/plati") content = <Payments {...props} />;
  else if (path === "/clase") content = <Classes {...props} />;
  else if (path === "/programari") content = <Appointments {...props} />;
  else if (path === "/calendar")
    content = <Calendar {...props} query={query} />;
  else if (path === "/conturi") content = <Accounts {...props} query={query} />;
  else if (path === "/rapoarte") content = <Reports />;
  else if (path === "/notificari") content = <NotificationPage user={user} />;
  else content = <p>Pagina nu există.</p>;
  async function logout() {
    setLogoutBusy(true);
    try {
      await api("/logout", new URLSearchParams());
      go("/dashboard");
      setUser(null);
      await session();
    } catch (reason) {
      setMessage((reason as Error).message);
    } finally {
      setLogoutBusy(false);
    }
  }
  const sidebar = () => (
    <div className="flex min-h-full flex-col p-5 pt-14 lg:pt-8">
      <Brand />
      <p className="mb-4 mt-10 px-3 text-[10px] uppercase tracking-[.2em] text-white/40">
        {roles[user.rol]}
      </p>
      <nav aria-label="Navigare principală" className="space-y-1">
        {navigation
          .filter((item) => item.roles.includes(user.rol))
          .map((item) => (
            <a
              key={item.path}
              href={`#${item.path}`}
              onClick={() => setMenuOpen(false)}
              aria-current={active?.path === item.path ? "page" : undefined}
              className={`flex min-h-11 items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-colors ${active?.path === item.path ? "bg-[#d8ef93] font-semibold text-[#102f29]" : "text-white/70 hover:bg-white/10 hover:text-white"}`}
            >
              <item.icon size={19} />
              {item.label}
            </a>
          ))}
        {user.rol === "ANTRENOR" && (
          <a
            className="flex min-h-11 items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-white/70 hover:bg-white/10"
            href={`#/antrenori/${user.id_antrenor}/specializari`}
          >
            <Dumbbell size={19} />
            Specializările mele
          </a>
        )}
      </nav>
      <div className="mt-10 border-t border-white/10 pt-5">
        <a className="text-xs text-white/60 hover:text-white" href="/">
          Deschide interfața clasică ↗
        </a>
        <p className="mt-3 text-xs text-white/35">
          FitnessManager · Sala ta, în echilibru.
        </p>
      </div>
    </div>
  );
  return (
    <div className="min-h-screen">
      <a
        href="#main-content"
        onClick={(event) => {
          event.preventDefault();
          mainRef.current?.focus();
        }}
        className="sr-only focus:not-sr-only focus:fixed focus:z-[60] focus:bg-card focus:p-4"
      >
        Sari la conținut
      </a>
      <aside className="fixed inset-y-0 left-0 hidden w-64 overflow-y-auto bg-[#102f29] text-white lg:block">
        {sidebar()}
      </aside>
      <div className="min-w-0 lg:ml-64">
        <header className="flex min-h-20 items-center justify-between gap-4 border-b border-border bg-card px-5 sm:px-9">
          <div className="flex items-center gap-3">
            <div className="lg:hidden">
              <Sheet
                open={menuOpen}
                onOpenChange={setMenuOpen}
                trigger={
                  <Button
                    variant="outline"
                    size="icon"
                    aria-label="Deschide meniul"
                  >
                    <Menu size={20} />
                  </Button>
                }
              >
                {sidebar()}
              </Sheet>
            </div>
            <span className="text-sm text-muted">
              {active?.label || "Profil"}
            </span>
          </div>
          <div className="flex items-center gap-2">
            {themeButton}
            <Button
              variant="ghost"
              size="icon"
              aria-label="Notificări"
              onClick={() => go("/notificari")}
            >
              <Bell size={19} />
            </Button>
            <div className="ml-2 hidden border-l border-border pl-4 sm:block">
              <p className="text-sm font-semibold">{user.username}</p>
              <p className="text-xs text-muted">{roles[user.rol]}</p>
            </div>
            <Button
              disabled={logoutBusy}
              variant="ghost"
              size="icon"
              aria-label="Deconectare"
              onClick={logout}
            >
              <LogOut size={18} />
            </Button>
          </div>
        </header>
        <main
          ref={mainRef}
          id="main-content"
          tabIndex={-1}
          className="mx-auto max-w-[1600px] p-5 outline-none sm:p-9"
        >
          <div className="mb-8">
            <p className="eyebrow">{roles[user.rol]} · FitnessManager</p>
            <h1 className="mt-3 text-3xl font-semibold tracking-tight sm:text-4xl">
              {path === "/dashboard"
                ? "O zi bună începe cu claritate."
                : active?.label || "Profil antrenor"}
            </h1>
            <p className="mt-3 text-sm text-muted">
              {path === "/dashboard"
                ? "Tot ce contează pentru activitatea ta, într-un singur loc."
                : "Informații actualizate din evidența sălii."}
            </p>
          </div>
          {message && (
            <div
              role="status"
              className="mb-6 flex items-start justify-between gap-4 rounded-xl border border-border bg-accent p-4 text-sm"
            >
              <p>{message}</p>
              <button
                className="min-h-11 shrink-0 px-2"
                aria-label="Închide mesajul"
                onClick={() => setMessage("")}
              >
                ✕
              </button>
            </div>
          )}
          <motion.div
            key={`${user.id_utilizator}:${route}`}
            initial={reduce ? false : { opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ duration: 0.18 }}
          >
            {content}
          </motion.div>
        </main>
        <footer className="mx-5 border-t border-border py-6 text-xs text-muted sm:mx-9">
          FitnessManager · O comunitate în mișcare.
        </footer>
      </div>
    </div>
  );
}
export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <AppContent />
    </MotionConfig>
  );
}
