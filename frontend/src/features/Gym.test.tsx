import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { Inventory, Profile } from "./Gym";
import { api, today } from "@/lib/api";

vi.mock("@/lib/api", async (importOriginal) => ({
  ...await importOriginal<typeof import("@/lib/api")>(),
  api: vi.fn().mockResolvedValue({}),
  useApi: (path:string) => ({reload:vi.fn(), data:path.includes("inventar")
    ? {items:[],history:[],totals:{DISPONIBIL:2,DEFECT:1,MENTENANTA:0}}
    : path.includes("inghetari") ? {requests:[]} : {
      member:{ani:2,luni:3,data_inscriere:"2024-01-01"}, paid_days:30,
      contracts:[{id_abonament:7,curent:true,denumire:"Lunar",data_start:"2026-01-01",data_sfarsit:"2027-01-01",zile_ramase:5}]}}),
}));
it("îngheață direct abonamentul pentru azi, o zi",async()=>{
  render(<Profile/>);
  await userEvent.click(screen.getByRole("button",{name:"Îngheață abonamentul"}));
  const [path,form] = vi.mocked(api).mock.calls[0];
  expect(path).toBe("/inghetari/7/solicita");
  expect(form?.get("inceput")).toBe(today());
  expect(form?.get("zile")).toBe("1");
  expect(await screen.findByText(/Expirarea a fost prelungită/)).toBeTruthy();
});
it("antrenorul consultă stocul fără controale de editare",()=>{
  render(<Inventory admin={false}/>);
  expect(screen.getByText(/Disponibile: 2/)).toBeTruthy();
  expect(screen.queryByText("Adaugă lot")).toBeNull();
});
