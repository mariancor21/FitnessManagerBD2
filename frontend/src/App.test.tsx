import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";
import { type User } from "./lib/api";

const member: User = {
  id_utilizator: 1,
  username: "membru_test",
  rol: "MEMBRU",
  id_membru: 7,
  id_antrenor: null,
};
const admin: User = { ...member, rol: "ADMIN", id_membru: null };
const dashboard = {
  stats: { abonamente: 1, rezervari: 2, programari: 3 },
  active: [],
  recent: [],
  upcoming: [],
  notifications: { upcoming: [], expiring: [] },
};
let currentUser: User | null;
let rejectPayment: boolean;
const requests: { path: string; init?: RequestInit }[] = [];
function response(
  data: unknown,
  status = 200,
  messages: { category: string; text: string }[] = [],
) {
  return Promise.resolve(
    new Response(JSON.stringify({ data, messages }), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  );
}
beforeEach(() => {
  currentUser = null;
  rejectPayment = false;
  requests.length = 0;
  window.history.replaceState(null, "", "/");
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  vi.stubGlobal(
    "fetch",
    vi.fn((input: string, init?: RequestInit) => {
      const path = String(input);
      requests.push({ path, init });
      if (path.endsWith("/session"))
        return response({ user: currentUser, csrf_token: "token-test" });
      if (path.endsWith("/login")) {
        currentUser = member;
        return response({});
      }
      if (path.endsWith("/inscriere") || path.includes("/confirmare") || path.includes("/resetare"))
        return response({}, 202, [{ category: "success", text: "Cererea a fost trimisă." }]);
      if (path.endsWith("/logout")) {
        currentUser = null;
        return response({});
      }
      if (path.endsWith("/dashboard")) return response(dashboard);
      if (path.endsWith("/planuri"))
        return init?.method === "POST" ? response({ id_plan: 4 }, 201) : response({ plans: [] });
      if (path.includes("/conturi/9/editare"))
        return response({ values: { username: "antrenor_nou", email: "nou@example.com", activ: false } });
      if (path.endsWith("/conturi/9/activare"))
        return response({}, 200, [{ category: "success", text: "Contul a fost activat." }]);
      if (path.includes("/conturi"))
        return response({
          accounts: [{ id_utilizator: 9, username: "antrenor_nou", rol: "ANTRENOR", activ: false }],
          page: 1,
          has_next: false,
        });
      if (path.includes("/membri?"))
        return response({
          members: [
            {
              id_membru: 7,
              nume: "Exemplu",
              prenume: "Test",
              email: "test@example.com",
              abonament_activ: true,
            },
          ],
          page: 1,
          total: 1,
        });
      if (path.endsWith("/abonamente"))
        return response({ plans: [], members: [], subscriptions: [] });
      if (path.endsWith("/plati/nou") && init?.method === "POST")
        return rejectPayment
          ? response({}, 422, [
              {
                category: "danger",
                text: "Plata identică este deja înregistrată.",
              },
            ])
          : response({});
      if (path.endsWith("/plati/nou"))
        return response({
          subscriptions: [
            {
              id_abonament: 3,
              nume: "Test",
              prenume: "Membru",
              denumire: "Lunar",
            },
          ],
        });
      if (path.endsWith("/plati/simulare"))
        return response({ subscriptions: [{ id_abonament: 3, denumire: "Lunar", pret: "150.00" }] });
      if (path.endsWith("/plati"))
        return response({ payments: [{ id_plata: 9, denumire: "Lunar", status_plata: "IN_ASTEPTARE" }] });
      return response({});
    }),
  );
});

describe("Aplicația conectată la Flask", () => {
  it("salvează exercițiile planului în ordinea aleasă de membru", async () => {
    currentUser = member;
    window.history.replaceState(null, "", "/#/planuri");
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole("button", { name: "Plan nou" }));
    await user.type(await screen.findByLabelText("Nume plan"), "Picioare");
    await user.click(screen.getByRole("button", { name: "Adaugă exercițiu" }));
    await user.click(screen.getByRole("button", { name: "Adaugă exercițiu" }));
    const [first, second] = screen.getAllByLabelText("Nume exercițiu");
    await user.type(first, "Genuflexiuni");
    await user.type(second, "Fandări");
    await user.click(screen.getByRole("button", { name: "Mută exercițiul 2 mai sus" }));
    await user.click(screen.getByRole("button", { name: "Salvează planul" }));
    const request = requests.find(({ path, init }) =>
      path.endsWith("/planuri") && init?.method === "POST");
    const body = request?.init?.body as URLSearchParams;
    expect(body.get("nume")).toBe("Picioare");
    expect(JSON.parse(body.get("exercitii") || "[]").map(({ nume }: { nume: string }) => nume))
      .toEqual(["Fandări", "Genuflexiuni"]);
    await screen.findByText("Nu ai încă niciun plan de antrenament.");
  });

  it.each([
    ["membru", "/inscriere"],
  ])("trimite cererea de %s cu CSRF și revine la autentificare", async (role, endpoint) => {
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole("button", { name: `Creează cont de ${role}` }));
    expect(screen.queryByText("Creează cont de antrenor")).toBeNull();
    await user.type(screen.getByLabelText("Nume", { exact: true }), "Exemplu");
    await user.type(screen.getByLabelText("Prenume"), "Membru");
    await user.type(screen.getByLabelText("Email"), "nou@example.com");
    await user.type(screen.getByLabelText("Nume de utilizator"), "membru_nou");
    await user.type(screen.getByLabelText("Parolă (minimum 12 caractere)"), "test-password-123");
    await user.type(screen.getByLabelText("Confirmă parola"), "test-password-123");
    await user.click(screen.getByRole("button", { name: "Trimite cererea" }));
    expect((await screen.findByRole("status")).textContent).toBe("Cererea a fost trimisă.");
    const request = requests.find(({ path }) => path.endsWith(endpoint));
    expect(request?.init?.method).toBe("POST");
    expect(new Headers(request?.init?.headers).get("X-CSRFToken")).toBe("token-test");
    const form = request?.init?.body as URLSearchParams;
    expect(form.get("email")).toBe("nou@example.com");
    expect(form.has("role")).toBe(false);
  });

  it.each(["confirmare", "resetare"])("deschide linkul de %s fără a-l consuma la încărcare", async (purpose) => {
    window.history.replaceState(null, "", "/interfata/#/" + purpose + "?token=valoare-test");
    const user = userEvent.setup();
    render(<App />);
    const reset = purpose === "resetare";
    await user.type(await screen.findByLabelText(reset ? "Parolă nouă" : "Parola contului"), "parola-de-test-12");
    expect(window.location.hash).not.toContain("token");
    expect(requests.some(r => r.path.endsWith("/" + purpose))).toBe(false);
    if (reset) await user.type(screen.getByLabelText("Confirmă parola nouă"), "parola-de-test-12");
    await user.click(screen.getByRole("button", { name: reset ? "Salvează parola" : "Confirmă adresa" }));
    await screen.findByRole("status");
    const sent = requests.find(r => r.path.endsWith("/" + purpose))!;
    expect((sent.init?.body as URLSearchParams).get("token")).toBe("valoare-test");
    expect(new Headers(sent.init?.headers).get("X-CSRFToken")).toBe("token-test");
  });

  it.each([["Am uitat parola", "resetare"], ["Retrimite e-mailul de verificare", "confirmare"]])(
    "%s solicită un mesaj pentru adresa introdusă", async (label, purpose) => {
      const user = userEvent.setup();
      render(<App />);
      await user.click(await screen.findByRole("link", { name: label }));
      await user.type(await screen.findByLabelText("E-mail"), "coleg@example.test");
      await user.click(screen.getByRole("button", { name: "Trimite e-mailul" }));
      await screen.findByRole("status");
      const sent = requests.find(r => r.path.endsWith("/" + purpose + "/solicita"))!;
      expect((sent.init?.body as URLSearchParams).get("email")).toBe("coleg@example.test");
    });

  it("autentifică un cont real prin CSRF și folosește rolul primit de la server", async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole("button", { name: "Conectează-te" });
    expect(screen.queryByText("MOD DEMONSTRATIV")).toBeNull();
    await user.type(
      screen.getByRole("textbox", { name: "Nume de utilizator sau e-mail" }),
      "membru_test",
    );
    await user.type(screen.getByLabelText("Parolă"), "parola-doar-pentru-test");
    await user.click(screen.getByRole("button", { name: "Conectează-te" }));
    await screen.findByRole("heading", { name: "Abonamentele mele active" });
    expect(screen.queryByRole("link", { name: "Membri" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Rapoarte" })).toBeNull();
    const login = requests.find((request) => request.path.endsWith("/login"))!;
    expect(login.init?.headers).toMatchObject({ "X-CSRFToken": "token-test" });
    expect(String(login.init?.body)).toContain("username=membru_test");
    expect(localStorage.getItem("password")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Deconectare" }));
    await screen.findByRole("button", { name: "Conectează-te" });
  });
  it("restaurează sesiunea și permite navigarea membrului la abonamente", async () => {
    currentUser = member;
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole("heading", { name: "Abonamentele mele active" });
    await user.click(screen.getByRole("link", { name: "Abonamente" }));
    await screen.findByText("Catalogul de abonamente este gol.");
    expect(
      screen
        .getByRole("button", { name: "Activează abonamentul" })
        .hasAttribute("disabled"),
    ).toBe(true);
    expect(window.location.hash).toBe("#/abonamente");
  });
  it("trimite căutarea și filtrul membrilor către backend", async () => {
    currentUser = admin;
    window.history.replaceState(null, "", "/#/membri");
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Exemplu");
    await user.type(
      screen.getByRole("textbox", { name: "Caută după nume sau email" }),
      "Mara",
    );
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Abonament" }),
      "activ",
    );
    await user.click(screen.getByRole("button", { name: "Caută" }));
    await waitFor(() =>
      expect(
        requests.some((request) =>
          request.path.includes("/membri?q=Mara&status=activ"),
        ),
      ).toBe(true),
    );
  });
  it("păstrează filtrele conturilor când administratorul activează un cont", async () => {
    currentUser = admin;
    window.history.replaceState(null, "", "/#/conturi");
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("antrenor_nou");
    await user.selectOptions(screen.getByRole("combobox", { name: "Stare" }), "inactiv");
    await user.selectOptions(screen.getByRole("combobox", { name: "Rol" }), "ANTRENOR");
    await user.click(await screen.findByRole("button", { name: "Editează" }));
    await user.click(await screen.findByRole("checkbox", { name: "Cont activ" }));
    await user.click(screen.getByRole("button", { name: "Salvează" }));
    await waitFor(() => expect(window.location.hash).toBe("#/conturi?q=&rol=ANTRENOR&stare=inactiv&pagina=1"));
    const save = requests.find(({ path, init }) =>
      path.endsWith("/conturi/9/editare") && init?.method === "POST");
    expect(String(save?.init?.body)).toContain("activ=da");
  });
  it("caută după username și activează contul direct din listă", async () => {
    currentUser = admin;
    window.history.replaceState(null, "", "/#/conturi?stare=inactiv");
    const user = userEvent.setup();
    render(<App />);
    await user.type(await screen.findByRole("searchbox", { name: "Caută după username sau email" }), "antrenor_nou");
    await user.click(screen.getByRole("button", { name: "Caută" }));
    await waitFor(() => expect(window.location.hash).toContain("q=antrenor_nou"));
    await user.click(await screen.findByRole("button", { name: "Activează contul antrenor_nou" }));
    await waitFor(() =>
      expect(requests.some(({ path, init }) =>
        path.endsWith("/conturi/9/activare") && init?.method === "POST",
      )).toBe(true),
    );
    expect(window.location.hash).toContain("stare=inactiv");
  });
  it("membrul trimite plata simulată pentru abonamentul și suma afișate", async () => {
    currentUser = member;
    window.history.replaceState(null, "", "/#/plati");
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole("button", { name: "Simulează plata" }));
    const request = requests.find(({ path }) => path.endsWith("/plati/simulare/3"));
    expect(request?.init?.method).toBe("POST");
    expect(String(request?.init?.body)).toBe("pret_afisat=150.00");
    expect(screen.queryByRole("button", { name: "Confirmă plata" })).toBeNull();
  });

  it("administratorul confirmă plata în așteptare din listă", async () => {
    currentUser = admin;
    window.history.replaceState(null, "", "/#/plati");
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole("button", { name: "Confirmă plata" }));
    const request = requests.find(({ path }) => path.endsWith("/plati/9/confirmare"));
    expect(request?.init?.method).toBe("POST");
    expect(screen.queryByRole("button", { name: "Simulează plata" })).toBeNull();
  });

  it("păstrează formularul și explică refuzul unei plăți", async () => {
    currentUser = admin;
    rejectPayment = true;
    window.history.replaceState(null, "", "/#/plati/nou");
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole("combobox", { name: "Abonament *" });
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Abonament *" }),
      "3",
    );
    await user.type(screen.getByLabelText("Suma încasată RON *"), "100");
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Metodă de plată *" }),
      "CASH",
    );
    await user.selectOptions(
      screen.getByRole("combobox", { name: "Status *" }),
      "EFECTUATA",
    );
    await user.click(screen.getByRole("checkbox", { name: /Confirm că/ }));
    await user.click(screen.getByRole("button", { name: "Salvează" }));
    await screen.findByRole("alert");
    expect(screen.getByRole("alert").textContent).toContain("Plata identică");
    expect(
      (screen.getByLabelText("Suma încasată RON *") as HTMLInputElement).value,
    ).toBe("100");
  });
  it("revine la autentificare când backend-ul invalidează sesiunea", async () => {
    currentUser = member;
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole("heading", { name: "Abonamentele mele active" });
    vi.mocked(fetch).mockImplementation((input) =>
      String(input).endsWith("/session")
        ? response({ user: null, csrf_token: "fresh" })
        : response({}, 401, [
            { category: "danger", text: "Sesiune expirată." },
          ]),
    );
    await user.click(screen.getByRole("link", { name: "Abonamente" }));
    await screen.findByRole("button", { name: "Conectează-te" });
  });
  it("schimbă tema fără să salveze identitatea contului în localStorage", async () => {
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole("button", { name: "Conectează-te" });
    await user.click(
      screen.getByRole("button", { name: "Activează tema întunecată" }),
    );
    expect(localStorage.getItem("fm-theme")).toBe("dark");
    expect(localStorage.length).toBe(1);
  });
  it("afișează eroarea conexiunii și permite reîncercarea", async () => {
    vi.mocked(fetch).mockRejectedValue(new TypeError("offline"));
    const user = userEvent.setup();
    render(<App />);
    await screen.findByRole("alert");
    expect(screen.getByRole("alert").textContent).toContain(
      "Serverul nu răspunde",
    );
    vi.mocked(fetch).mockImplementation(() =>
      response({ user: null, csrf_token: "fresh" }),
    );
    await user.click(screen.getByRole("button", { name: "Încearcă din nou" }));
    await screen.findByRole("button", { name: "Conectează-te" });
  });
  it("ține meniul antrenorului separat și blochează navigarea directă spre membri", async () => {
    currentUser = { ...member, rol: "ANTRENOR", id_membru: null, id_antrenor: 8 };
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Clasele mele viitoare");
    expect(screen.queryByRole("link", { name: "Membri" })).toBeNull();
    expect(screen.queryByRole("link", { name: "Plăți" })).toBeNull();
    expect(screen.queryByText("Abonamente care expiră")).toBeNull();
    expect(screen.getByRole("link", { name: "Specializările mele" })).toBeTruthy();
    window.location.hash = "/membri";
    await screen.findByRole("heading", { name: "Pagină indisponibilă" });
    expect(requests.some(request => request.path.includes("/membri"))).toBe(false);
    await user.click(screen.getByRole("button", { name: "Înapoi la dashboard" }));
    await screen.findByText("Clasele mele viitoare");
  });

});
